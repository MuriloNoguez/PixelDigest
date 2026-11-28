"""O motor: roda em segundo plano, liga os gatilhos às ações.

    gatilho (horário, novidade numa fonte, comando na tela)
        -> processamento (coletar, ordenar, resumir e-mails)
            -> saída (evento para a tela + Discord + celular + arquivo JSON)

Para não repetir requisições à toa:
- ao abrir, mostra na hora o último resumo salvo e faz UMA busca completa;
- depois, cada fonte tem o seu ritmo (INTERVALOS) e só baixa de novo quando tem
  novidade (o Gmail confere com uma chamada barata; o Slack só pega mensagens novas);
- trocar de tela, abrir as Configurações ou voltar para o resumo não busca nada;
- o botão Atualizar força uma busca completa.

A tela (ui/app.py) e o modo sem tela (--headless) recebem os mesmos eventos pela
fila `eventos`, como tuplas (tipo, dados).
"""
import json
import logging
import os
import queue
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from . import connectors, digest, net, resumo_email
from .alertas_email import AlertasEmail
from .central import Central
from .sistema import MonitorSistema, AlertasSistema
from .config import DATA, ConfigError
from .connectors import weather
from .notify import Notificador
from .scheduler import Agenda, Diario, Intervalo

log = logging.getLogger(__name__)

# De quanto em quanto tempo (segundos) cada tipo de fonte é conferido
INTERVALOS = {"gmail": 120, "slack": 600, "clickup": 900, "todoist": 300}


class Fonte:
    """Um conector + o que ele trouxe da última vez + quando conferir de novo."""

    def __init__(self, conector):
        self.conector = conector
        self.intervalo = INTERVALOS.get(conector.tipo, 900)
        self.proxima = time.time() + self.intervalo
        self.ultima_tentativa = None
        self.ultimo_sucesso = None
        self.itens = None          # None = ainda não buscou
        self.erro = None


class Motor(threading.Thread):
    def __init__(self, cfg):
        super().__init__(daemon=True, name="motor")
        self.cfg = cfg
        self.eventos = queue.Queue()      # motor -> tela
        self.comandos = queue.Queue()     # tela -> motor
        self.parar = threading.Event()
        self.nome = cfg["usuario"]["nome"]
        self.conectores, self.erros_config = connectors.montar(cfg)
        self.fontes = [Fonte(c) for c in self.conectores]
        self.cores = {e["nome"]: e.get("cor", "#5ab0ff") for e in cfg["empresas"]}
        self.notificador = Notificador(cfg)
        self.vistos = digest.Vistos(persistir=not cfg["demo"])
        self.limpos = set() if cfg["demo"] else self._ler_limpos()
        self.central = Central(cfg)
        self.central.recuperar_entregas()
        self.telegram=None
        if not cfg['demo'] and self.notificador.telegram_token and self.notificador.telegram_chat:
            from .telegram import ControleTelegram
            self.telegram=ControleTelegram(self.notificador.telegram_token,self.notificador.telegram_chat,self.central)
        self.sistema = MonitorSistema()
        self.alertas_sistema = AlertasSistema()
        self._entrega_lock = threading.Lock()
        self.alertas_email = AlertasEmail(persistir=not cfg["demo"])
        self.clima = None
        self.resumo = None
        self.resumos_email = {}               # conta -> resumo dos e-mails (IA)

        self.agenda = Agenda()
        h = cfg["horarios"]
        self.agenda.adicionar(Diario("bom_dia", h["inicio_dia"], self.bom_dia, persistir=not cfg["demo"]))
        self.agenda.adicionar(Diario("fim_do_dia", h["fim_dia"], self.fim_do_dia, persistir=not cfg["demo"]))
        self.agenda.adicionar(Intervalo("clima", 30 * 60, self.atualizar_clima))
        self.agenda.adicionar(Intervalo("fontes", 30, self.conferir_fontes))
        self.agenda.adicionar(Intervalo("avisos", 15, self.conferir_avisos))
        if not cfg["demo"]:
            self.agenda.adicionar(Intervalo("pendentes", 5 * 60, self.reenviar_pendentes))

    # ---------- itens tirados do resumo ----------
    @staticmethod
    def _ler_limpos():
        try:
            return set(json.loads((DATA / "limpos.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return set()

    def _salvar_limpos(self):
        if self.cfg["demo"]:
            return
        (DATA / "limpos.json").write_text(json.dumps(sorted(self.limpos)[-3000:]), encoding="utf-8")

    def limpar(self, chaves=None):
        """Tira itens do resumo (todos, ou só as chaves passadas). Novidades continuam chegando."""
        if not self.resumo:
            return
        chaves = set(chaves) if chaves else {i.chave() for i in self.resumo.itens}
        self.limpos |= chaves
        self._salvar_limpos()
        self.resumo.itens = [i for i in self.resumo.itens if i.chave() not in self.limpos]
        self.emitir("resumo", resumo=self.resumo, cores=self.cores)

    def emitir(self, tipo, **dados):
        self.eventos.put((tipo, dados))

    def avisar(self, titulo, texto, cor="#5ab0ff", **kw):
        """Registra primeiro; entrega respeita silêncio, adiamentos e canais ativos."""
        if self.cfg["demo"]:
            return
        somente_historico = kw.pop("somente_historico", False) or not self.notificador.ativo()
        id_ = self.central.registrar(titulo, texto, cor, somente_historico=somente_historico, **kw)
        if id_:
            self.entregar_avisos()

    def entregar_avisos(self):
        if self.cfg["demo"] or not self.notificador.ativo() or not self._entrega_lock.acquire(False):
            return
        def trabalho():
            try:
                self.central.entregar(self.notificador.enviar)
            finally:
                self._entrega_lock.release()
        threading.Thread(target=trabalho, daemon=True, name="entrega-avisos").start()

    def reenviar_pendentes(self):
        if not self.central.silencio(time.time()):
            self.notificador.reenviar_pendentes()

    def conferir_avisos(self):
        agora = datetime.now(ZoneInfo(self.cfg["usuario"]["fuso"]))
        antecedencia = self.cfg.get("lembretes", {}).get("antecedencia", 15)
        if antecedencia and self.resumo:
            for item in self.resumo.itens:
                if item.tipo == "evento" and item.quando:
                    inicio = item.quando if item.quando.tzinfo else item.quando.replace(tzinfo=agora.tzinfo)
                    falta = (inicio - agora).total_seconds()
                    if 0 < falta <= antecedencia * 60:
                        self.avisar("Compromisso em breve", f"{item.titulo} · em {max(1, int(falta / 60))} min",
                                    chave=f"agenda:{item.empresa}:{item.chave()}:{item.quando.isoformat()}", url=item.url, expira_em=inicio.timestamp())
        for tipo, titulo, texto in self.alertas_sistema.conferir(self.sistema.medidas, self.cfg.get("alertas_sistema", {}), time.time()):
            self.avisar(titulo, texto, chave=f"sistema:{tipo}:{int(time.time() // 21600)}")
        self.entregar_avisos()

    # ---------- fontes ----------
    def atualizar_fonte(self, fonte, forcar=False):
        """Busca uma fonte. Sem 'forcar', pergunta antes se há novidade. Devolve True se mudou algo."""
        c = fonte.conector
        fonte.ultima_tentativa = datetime.now().astimezone()
        try:
            if not forcar and fonte.itens is not None and hasattr(c, "tem_novidade") and not c.tem_novidade():
                recuperou = bool(fonte.erro)
                fonte.erro = None
                fonte.ultimo_sucesso = datetime.now().astimezone()
                return recuperou
            fonte.itens, fonte.erro = c.coletar(), None
            fonte.ultimo_sucesso = datetime.now().astimezone()
            if getattr(c, "avisos", None):
                fonte.erro = f"{c.nome}: " + "; ".join(c.avisos)
        except (net.ApiError, ConfigError) as exc:
            fonte.erro = f"{c.nome}: {exc}"
            log.warning("fonte com erro: %s", fonte.erro)
            return True
        except Exception as exc:           # nunca deixa uma fonte derrubar o resto
            log.exception("erro inesperado em %s", c.nome)
            fonte.erro = f"{c.nome}: erro inesperado ({exc})"
            return True
        if c.tipo == "gmail" and not self.cfg["demo"] and getattr(c, "emails_ok", True):
            novos = self.alertas_email.novos(c.conta, c.mensagens, c.opcoes.get("alertas"), c.opcoes.get("regras"))
            for indice, m in enumerate(novos):
                self.avisar("Novo alerta de e-mail", f"{m['de']}: {m['assunto']}",
                            chave=f"email:{c.conta}:{m['id']}", somente_historico=indice >= 5,
                            url=f"https://mail.google.com/mail/?authuser={c.email}#inbox/{m['id']}")
                if indice < 3 and not self.central.silencio(time.time()):
                    self.emitir("toast", titulo="Alerta de e-mail", texto=m["assunto"])
            if len(novos) > 5:
                self.avisar("Mais alertas de e-mail", f"Mais {len(novos) - 5} mensagens; abra o painel para conferir.")
        if c.tipo == "gmail" and c.opcoes.get("resumo_ia", False):
            self.resumir_emails(c)
        elif c.tipo == "gmail":
            conta = c.email or c.empresa
            self.resumos_email[conta] = {**resumo_email.simples(c.mensagens), "empresa": c.empresa,
                                        "gerado": datetime.now().strftime("%H:%M")}
            self.emitir("emails", resumos=dict(self.resumos_email))
        return True

    def montar_resumo(self, avisar_urgentes=True):
        """Junta o que cada fonte já tem (sem buscar nada) e manda para a tela."""
        itens = [i for f in self.fontes for i in (f.itens or []) if i.chave() not in self.limpos]
        erros = self.erros_config + [f.erro for f in self.fontes if f.erro]
        self.resumo = digest.Digest(gerado_em=datetime.now(), itens=digest.ordenar(itens), clima=self.clima, erros=erros)
        if not self.cfg["demo"]:
            digest.salvar(self.resumo)
        self.emitir("resumo", resumo=self.resumo, cores=self.cores)
        if avisar_urgentes:
            novos = self.vistos.novos(self.resumo.itens)
            if novos:   # um aviso só com todos os urgentes novos (evita limite do Discord)
                agora = datetime.now().astimezone()
                texto = "\n".join(digest.linha(i, agora) for i in novos[:8])
                self.avisar(f"‼️ {len(novos)} novidade(s) urgente(s)", texto, "#ff5050", tags=["warning"], prioridade=4)
                for item in novos[:3]:
                    self.emitir("toast", titulo=item.empresa, texto=item.titulo, cor=self.cores.get(item.empresa))
        return self.resumo

    def atualizar_resumo(self, avisar_urgentes=True, forcar=True):
        """Busca completa em todas as fontes (ao abrir, no botão Atualizar e no bom dia)."""
        for f in self.fontes:
            self.atualizar_fonte(f, forcar)
            f.proxima = time.time() + f.intervalo
        return self.montar_resumo(avisar_urgentes)

    def conferir_fontes(self):
        """A cada 30 s: confere só as fontes cujo tempo chegou e só remonta se algo mudou."""
        agora, mudou = time.time(), False
        for f in self.fontes:
            if agora >= f.proxima:
                f.proxima = agora + f.intervalo
                mudou |= self.atualizar_fonte(f)
        if mudou:
            self.montar_resumo()

    def resumir_emails(self, conector):
        """Resumo com IA dos e-mails de uma conta, em segundo plano (a chamada demora alguns segundos)."""
        conta = conector.email or conector.empresa
        mensagens = list(conector.mensagens[:10])

        def trabalho():
            ia = self.cfg["ia"]
            provedor = ia.get("provedor", "anthropic")
            if provedor == "omniroute" and not self.cfg["demo"]:
                r = resumo_email.resumir(conta, mensagens, os.getenv("OMNIROUTE_API_KEY", "").strip(),
                                         os.getenv("OMNIROUTE_MODEL", "").strip() or "auto",
                                         provedor="omniroute", base_url=os.getenv("OMNIROUTE_BASE_URL", "").strip() or "http://localhost:20128/v1")
            else:
                chave = "" if self.cfg["demo"] or provedor == "nenhum" else os.getenv("ANTHROPIC_API_KEY", "").strip()
                r = resumo_email.resumir(conta, mensagens, chave, ia["modelo"])
            r["empresa"] = conector.empresa
            self.resumos_email[conta] = r
            self.emitir("emails", resumos=dict(self.resumos_email))
        threading.Thread(target=trabalho, daemon=True).start()

    # ---------- tarefas ----------
    def atualizar_clima(self):
        local = self.cfg["clima"]
        if not local.get("local") and (local.get("lat") is None or local.get("lon") is None):
            return
        try:
            self.clima = weather.buscar(self.cfg["clima"], self.cfg["usuario"]["fuso"])
            self.emitir("clima", clima=self.clima)
        except net.ApiError as exc:
            self.emitir("erro", texto=str(exc))

    def bom_dia(self):
        self.atualizar_clima()
        r = self.atualizar_resumo(avisar_urgentes=False)
        self.vistos.novos(r.itens)       # o que já está no resumo não precisa de aviso separado
        titulo, texto, campos = digest.texto_resumo(r, self.nome)
        self.avisar(titulo, texto, "#ffcc4d", campos=campos, tags=["sunny"])
        self.emitir("bom_dia", resumo=r)

    def fim_do_dia(self):
        r = self.resumo or self.atualizar_resumo(avisar_urgentes=False)
        titulo, texto = digest.texto_fim(r, self.nome)
        self.avisar(titulo, texto, "#6b5bd6", tags=["crescent_moon"])
        self.emitir("fim_do_dia")

    # ---------- comandos vindos da tela ----------
    def _comando(self, tipo, dados):
        if tipo == "limpar":
            self.limpar(dados.get("chaves"))
        elif tipo == "atualizar":
            self.atualizar_clima()
            self.atualizar_resumo()
        elif tipo == "demo":
            self._demo(dados["acao"])

    def _demo(self, acao):
        """Atalhos da apresentação: disparam os mesmos caminhos do uso real."""
        if acao == "bom_dia":
            self.bom_dia()
        elif acao == "fim_do_dia":
            self.fim_do_dia()

    def encerrar(self):
        """Para o motor (usado ao salvar novas configurações)."""
        self.parar.set()
        self.sistema.parar.set()
        if self.telegram:
            self.telegram.parar.set()

    # ---------- laço principal ----------
    def run(self):
        self.sistema.start()
        if self.telegram:
            self.telegram.start()
        anterior = None if self.cfg["demo"] else digest.carregar_hoje()
        if anterior:
            anterior.itens = [i for i in anterior.itens if i.chave() not in self.limpos]
            self.resumo = anterior
            self.emitir("resumo", resumo=anterior, cores=self.cores)
        self.atualizar_clima()
        self.atualizar_resumo(avisar_urgentes=False)   # a única busca completa (ao abrir)
        while not self.parar.is_set():
            self.agenda.tick(datetime.now(ZoneInfo(self.cfg["usuario"]["fuso"])))
            try:
                tipo, dados = self.comandos.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self._comando(tipo, dados)
            except Exception as exc:
                log.exception("comando %s falhou", tipo)
                self.emitir("erro", texto=f"erro inesperado: {exc}")
