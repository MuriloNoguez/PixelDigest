"""Tela de Configurações: tudo o que o programa precisa, sem editar arquivo nenhum.

Abas: Início, Clima, Horários, Notificações, Empresas e Chaves de API.

A tela trabalha numa CÓPIA da configuração (self.cfg) e das chaves (self.chaves).
Nada é gravado até clicar em "Salvar e aplicar": aí config.salvar() escreve o
config.yaml (sem segredos) e o .env (com as chaves), e o app reinicia o Motor.

Botões que usam a internet (buscar endereço, conectar, testar, login) rodam em
segundo plano; o resultado volta por uma fila e aparece embaixo do botão.
"""
import copy
import json
import logging
import os
import queue
import sys
import threading
import webbrowser
import time
import uuid

import pygame

from .. import assistente, config, net, localizacao, ia_gateway
from ..config import nome_segredo
from ..connectors import weather
from . import font, icons
from .ajustes_extras import AjustesExtras
from .widgets import AMARELO, BRANCO, CINZA, PALETA, VERDE, VERMELHO, Form

ABAS = ["Início", "Clima", "Horários", "Notificações", "Contas e serviços", "Conexões", "Widgets", "Central de avisos", "Backup", "Atualizações"]
ETAPAS = [
    (0, "Seu painel", "Escolha seu nome e como quer abrir o PixelDigest."),
    (1, "Clima", "Escolha sua cidade ou continue para configurar depois."),
    (2, "Horários", "Defina quando receber o resumo e encerrar o expediente."),
    (4, "Suas contas", "Adicione uma empresa ou conta pessoal. Você também pode continuar sem contas."),
    (5, "Conectar serviços", "Conecte os serviços escolhidos usando os botões de login e teste. É opcional."),
    (3, "Notificações", "Escolha onde receber seus avisos. Ao concluir, seu painel estará pronto."),
]
FUSOS = [("America/Sao_Paulo", "Brasília"), ("America/Manaus", "Manaus"), ("America/Cuiaba", "Cuiabá"),
         ("America/Fortaleza", "Fortaleza"), ("America/Recife", "Recife"), ("America/Bahia", "Salvador"),
         ("America/Belem", "Belém"), ("America/Rio_Branco", "Rio Branco"), ("America/Noronha", "Noronha")]
SERVICOS = [("slack", "Slack"), ("clickup", "ClickUp"), ("gmail", "Gmail + Agenda"), ("todoist", "Todoist")]
GLOBAIS = ["DISCORD_WEBHOOK_URL", "NTFY_TOPIC", "NTFY_SERVER", "NTFY_TOKEN", "ANTHROPIC_API_KEY",
           "OMNIROUTE_BASE_URL", "OMNIROUTE_API_KEY", "OMNIROUTE_MODEL", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"]
LARGURA = 900          # largura útil do conteúdo


def servico_novo(tipo, empresa):
    """Opções iniciais de um serviço recém-ligado. Segredos apontam para uma variável do .env."""
    base = {"tipo": tipo}
    if tipo == "slack":
        base.update(token_env=nome_segredo(empresa, "slack", "token"), meu_id="", canais=[], incluir_dms=False)
    elif tipo == "clickup":
        base.update(token_env=nome_segredo(empresa, "clickup", "token"), equipe_id="")
    elif tipo == "todoist":
        base.update(token_env=nome_segredo(empresa,"todoist","token"),projeto_id="")
    elif tipo == "gmail":
        base.update(credenciais="", conta=uuid.uuid4().hex[:12], agenda=True, resumo_ia=False)
    return base


class TelaConfig(AjustesExtras):
    def __init__(self, app, primeira_vez=False, orientacao="horizontal"):
        self.app = app
        self._somente_demo = bool(getattr(app, "demo_forcado", False) or getattr(app, "demo", False))
        self.primeira_vez = primeira_vez
        self.etapa = 0
        # as Configurações têm a própria tela: 1280x720 (abas na lateral) ou 960x1280 (abas em cima)
        self.vertical = orientacao == "vertical"
        self.superficie = pygame.Surface((960, 1280) if self.vertical else (1280, 720))
        self.form = Form(self.superficie)
        self.cfg = config.carregar_bruto()
        self.chaves = {n: os.getenv(n, "") for n in GLOBAIS}
        for emp in self.cfg["empresas"]:
            for con in emp["conectores"]:
                if con.get("token_env"):
                    self.chaves[con["token_env"]] = os.getenv(con["token_env"], "")
        self.chaves["NTFY_SERVER"] = self.chaves["NTFY_SERVER"] or "https://ntfy.sh"
        if primeira_vez:
            self.cfg["notificacoes"]["discord"] = bool(self.chaves["DISCORD_WEBHOOK_URL"])
            self.cfg["notificacoes"]["celular"] = bool(self.chaves["NTFY_TOPIC"])
        self._migrar()
        self.iniciar_sistema = assistente.inicia_com_sistema()
        self.original = None           # foto tirada depois do 1º quadro (os campos completam padrões)
        self.aba = 0
        self.mensagens = {}            # id do botão -> (texto, cor)
        self.dados = {}                # resultados guardados (canais do Slack, workspaces, endereços...)
        self.fila = queue.Queue()
        self.pendentes = 0
        self.em_execucao = set()
        self._ids_conexoes = {}
        self.conexao_selecionada = None
        self.confirmar_conexao = None
        self.tokens_importados = {}
        self.backup_importado = False
        self.busca = ""
        self.cep = self.cfg["clima"].get("endereco", {}).get("cep", "")
        self.confirmar_remover = None
        self.aberta = True
        self.erro_salvar = ""
        self._rascunho_foto = None
        self._ultimo_rascunho = 0
        self.restaurado = False
        rascunho = None if self._somente_demo else config.carregar_rascunho()
        if rascunho:
            self.cfg = config._mesclar(config.PADRAO, rascunho["cfg"])
            self.chaves.update(rascunho["chaves"])
            self.iniciar_sistema = bool(rascunho.get("iniciar_sistema", False))
            self.etapa = max(0, min(len(ETAPAS) - 1, int(rascunho.get("etapa", 0))))
            self.aba = ETAPAS[self.etapa][0] if primeira_vez else int(rascunho.get("aba", 0)) % len(ABAS)
            self.cep = self.cfg["clima"].get("endereco", {}).get("cep", "")
            self.tokens_importados = rascunho.get("tokens_importados", {})
            self.backup_importado = rascunho.get("backup_importado", False)
            self.restaurado = True
        from .. import widgets_desktop
        for w in self.cfg.get("widgets", {}).get("instancias", []):
            w["x"],w["y"],w["monitor"] = widgets_desktop.posicao(w, self._somente_demo)
        self.cfg, removidas = config.limpar_conexoes_vazias(self.cfg, self.chaves)
        if removidas:
            self.mensagens["conexoes"] = (f"{removidas} entrada(s) vazia(s) repetida(s) consolidada(s). Seus logins foram preservados.", VERDE)

    # ---------- utilidades ----------
    def _migrar(self):
        """Configs antigas guardavam campos comuns (ID, arquivo) no .env.

        A tela edita esses campos direto no config.yaml; só tokens continuam no .env.
        """
        for emp in self.cfg["empresas"]:
            for con in emp["conectores"]:
                for campo in ("meu_id", "equipe_id", "credenciais"):
                    if f"{campo}_env" in con:
                        con[campo] = os.getenv(con.pop(f"{campo}_env"), "")

    def _foto(self):
        return json.dumps([self.cfg, self.chaves, self.iniciar_sistema], sort_keys=True, default=str)

    def mudou(self):
        return self.original is not None and self._foto() != self.original

    def guardar_rascunho(self, forcar=False):
        if not self.aberta or self._somente_demo:
            return
        dados = {"cfg": self.cfg, "chaves": self.chaves, "etapa": self.etapa, "aba": self.aba,
                 "iniciar_sistema": self.iniciar_sistema, "tokens_importados": self.tokens_importados, "backup_importado": self.backup_importado}
        foto = json.dumps(dados, sort_keys=True, default=str)
        if foto == self._rascunho_foto or (not forcar and time.monotonic() - self._ultimo_rascunho < 0.5):
            return
        try:
            config.salvar_rascunho(dados)
            self._rascunho_foto = foto
            self._ultimo_rascunho = time.monotonic()
        except OSError as exc:
            self.erro_salvar = f"Não foi possível guardar o rascunho: {exc}"

    def rodar(self, id_, funcao, *args, depois=None, aguarde="aguarde..."):
        """Roda funcao(*args) em segundo plano e mostra o resultado embaixo do botão."""
        if id_ in self.em_execucao:
            return False
        self.em_execucao.add(id_)
        self.mensagens[id_] = (aguarde, AMARELO)
        self.pendentes += 1

        def trabalho():
            try:
                self.fila.put((id_, True, funcao(*args), depois))
            except (net.ApiError, config.ConfigError, ValueError) as exc:
                self.fila.put((id_, False, str(exc), None))
            except Exception as exc:  # erro inesperado: mostra em vez de quebrar
                self.fila.put((id_, False, f"erro: {exc}", None))
        threading.Thread(target=trabalho, daemon=True).start()

    def _resultados(self):
        while True:
            try:
                id_, ok, resultado, depois = self.fila.get_nowait()
            except queue.Empty:
                return
            self.pendentes = max(0, self.pendentes - 1)
            self.em_execucao.discard(id_)
            try:
                if ok and depois:
                    texto = depois(resultado)
                    self.mensagens[id_] = (texto or "pronto!", VERDE)
                elif ok:
                    self.mensagens[id_] = (str(resultado), VERDE)
                else:
                    self.mensagens[id_] = (resultado, VERMELHO)
            except Exception as exc:
                logging.getLogger(__name__).warning("Falha ao aplicar resposta do serviço: %s", type(exc).__name__)
                self.mensagens[id_] = ("A resposta do serviço não pôde ser aplicada. Confira a conexão e tente novamente.", VERMELHO)

    def _aplicar_chaves_no_ambiente(self):
        """Antes de testar, deixa as chaves digitadas visíveis para os conectores (sem gravar)."""
        for nome, valor in self.chaves.items():
            os.environ[nome] = (valor or "").strip()

    def _cfg_pronto(self):
        self._aplicar_chaves_no_ambiente()
        return config.preparar(self.cfg)

    # ---------- eventos ----------
    def evento(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE and not self.form.foco:
            self.fechar()
            return
        self.form.evento(ev)

    def fechar(self):
        self.guardar_rascunho(forcar=True)
        self.aberta = False
        if self.primeira_vez:
            self.app.rodando = False

    def avancar(self):
        if self.etapa == 0 and not self.cfg["usuario"]["nome"].strip():
            self.erro_salvar = "Preencha seu nome para continuar."
            self.form.foco = "nome_inicial"
            return
        try:
            # Rascunhos de outras etapas não devem bloquear o caminho de volta.
            parcial = copy.deepcopy(config.PADRAO)
            campo = {1: "usuario", 2: "horarios", 3: "empresas"}.get(self.etapa)
            if campo:
                parcial[campo] = copy.deepcopy(self.cfg[campo])
            config.preparar(parcial)
        except config.ConfigError as exc:
            self.erro_salvar = str(exc)
            return
        self.erro_salvar = ""
        if self.etapa == len(ETAPAS) - 1:
            self.salvar()
        else:
            self.etapa += 1
            self.aba = ETAPAS[self.etapa][0]
            self.form.rolagem, self.form.foco = 0, None
            self.guardar_rascunho(forcar=True)

    def voltar(self):
        self.etapa = max(0, self.etapa - 1)
        self.aba = ETAPAS[self.etapa][0]
        self.form.rolagem, self.form.foco = 0, None
        self.erro_salvar = ""
        self.guardar_rascunho(forcar=True)

    def salvar(self):
        if self.pendentes:
            self.erro_salvar = "Aguarde as consultas ou testes em andamento antes de salvar."
            return
        if self.primeira_vez:
            if self.etapa != len(ETAPAS) - 1 or not self.cfg["usuario"]["nome"].strip():
                self.erro_salvar = "Preencha seu nome e avance pelas etapas antes de concluir."
                return
            self.cfg["demo"] = False
        try:
            config.preparar(self.cfg)          # valida antes de gravar
        except config.ConfigError as exc:
            self.erro_salvar = str(exc)
            return
        try:
            self.cfg["configuracao_concluida"] = True
            config.salvar(self.cfg, self.chaves)
            for conta, token in self.tokens_importados.items():
                if not __import__('re').fullmatch(r"[A-Za-z0-9_-]{1,128}", conta):
                    raise config.ConfigError("Identificador de token inválido no backup")
                config.gravar_atomico(config.TOKENS / f"google-{conta}.json", json.dumps(token))
            if self.backup_importado:
                from ..widgets_desktop import salvar_posicao
                for w in self.cfg.get("widgets", {}).get("instancias", []):
                    salvar_posicao(w, w.get("x",32), w.get("y",80), w.get("monitor",0))
            assistente.definir_inicio_com_sistema(self.iniciar_sistema)
            config.apagar_rascunho()
        except (OSError, config.ConfigError) as exc:
            self.erro_salvar = f"Não foi possível salvar: {exc}"
            return
        self.original = self._foto()
        self.erro_salvar = ""
        self.aberta = False
        self.app.recarregar()

    # ---------- desenho ----------
    def desenhar_primeiro_acesso(self, fundo):
        self._resultados()
        tela, f = self.superficie, self.form
        largura, altura = tela.get_size()
        tela.fill((12, 18, 29))
        tela.blit(font.render("VAMOS CONFIGURAR", 4, BRANCO, familia="titulo"), (32, 24))
        titulo, descricao = ETAPAS[self.etapa][1:]
        f.comecar(tela.get_rect())
        if self.vertical:
            f.texto(32, 82, f"Etapa {self.etapa + 1} de {len(ETAPAS)} · {titulo}", VERDE)
            f.paragrafo(32, 118, descricao, largura - 64, BRANCO)
            area = pygame.Rect(24, 202, largura - 60, altura - 310)
        else:
            for i, (_, nome, _) in enumerate(ETAPAS):
                cor = VERDE if i == self.etapa else (BRANCO if i < self.etapa else CINZA)
                f.texto(32, 112 + i * 56, f"{i + 1}. {nome}", cor)
            f.paragrafo(32, 480, "Rascunho salvo automaticamente. Você pode fechar e continuar depois. Só o nome é obrigatório.", 230, CINZA)
            f.texto(310, 94, f"Etapa {self.etapa + 1} de {len(ETAPAS)} · {titulo}", VERDE)
            f.paragrafo(310, 126, descricao, 900, BRANCO)
            area = pygame.Rect(300, 178, 940, 440)
        f.terminar()
        f.comecar(area, rolar=True)
        desenhar = self.aba_primeiro_inicio if self.etapa == 0 else [
            self.aba_inicio, self.aba_clima, self.aba_horarios, self.aba_notificacoes,
            self.aba_empresas, self.aba_chaves, self.aba_widgets, self.aba_central, self.aba_backup, self.aba_atualizacoes][self.aba]
        fim = desenhar(area.x + 10, area.y + 6)
        f.terminar(fim - area.y + 20)
        if f.altura > area.h:
            prop = area.h / f.altura
            pygame.draw.rect(tela, (90, 100, 130), (area.right + 8, area.y + int(f.rolagem * prop), 6, int(area.h * prop)))
        f.comecar(tela.get_rect())
        y = altura - 70
        if f.botao("avancar", largura - 260, y, 220, "Concluir" if self.etapa == len(ETAPAS) - 1 else "Continuar", VERDE, h=44):
            self.avancar()
        if self.etapa > 0 and f.botao("voltar", largura - 430, y, 150, "Voltar", CINZA, h=44):
            self.voltar()
        if f.botao("sair_inicial", 32, y, 130, "Sair", CINZA, h=44):
            self.fechar()
        if self.erro_salvar:
            f.paragrafo(180, y - 32, self.erro_salvar, largura - 240, VERMELHO)
        f.terminar()
        f.fim_do_quadro()
        self.guardar_rascunho()

    def aba_primeiro_inicio(self, x, y):
        from . import temas
        f, t = self.form, self.cfg["tela"]
        y = f.secao(x, y, "Como podemos te chamar?", LARGURA)
        self.cfg["usuario"]["nome"] = f.campo("nome_inicial", x, y, 520, self.cfg["usuario"]["nome"], dica="Seu nome")
        y = f.paragrafo(x, y + 62, "O painel começa vazio. E-mails, tarefas e compromissos só aparecem quando você conecta suas contas.", LARGURA, BRANCO) + 22
        f.texto(x, y, "Paleta do painel e do widget")
        t["tema"] = f.opcoes("tema_inicial", x, y + 26, t.get("tema", "original"), temas.OPCOES, 220, 3)
        y += 84
        t["widget"] = f.alternar("widget_inicial", x, y, t.get("widget", False), "Fixar widget na área de trabalho (F8 abre o painel)")
        y += 44
        if sys.platform == "win32" or sys.platform.startswith("linux"):
            self.iniciar_sistema = f.alternar("auto_inicial", x, y, self.iniciar_sistema, "Abrir automaticamente ao entrar na sessão")
            y += 44
        return f.paragrafo(x, y + 12, "CPU, memória e disco funcionam sem contas. Seu preenchimento é guardado automaticamente; Concluir ativa as escolhas.", LARGURA, CINZA)

    def desenhar(self, fundo):
        """Desenha tudo na própria superfície; o app ajusta ela ao tamanho da janela."""
        if self.primeira_vez:
            return self.desenhar_primeiro_acesso(fundo)
        self._resultados()
        tela = self.superficie
        largura, altura = tela.get_size()
        tela.fill((12, 18, 29))
        # cabeçalho: mesma barra do topo da tela principal
        topo = pygame.Surface((tela.get_width(), 76), pygame.SRCALPHA)
        topo.fill((16, 24, 38, 255))
        tela.blit(topo, (0, 0))
        pygame.draw.line(tela, (60, 70, 100), (0, 76), (tela.get_width(), 76), 2)
        tela.blit(font.render("CONFIGURAÇÕES", 4, BRANCO, shadow=(0, 0, 0), familia="titulo"), (40, 20))
        if not self.vertical:
            sub = "Rascunho automático. Salvar e aplicar ativa as alterações."
            tela.blit(font.render(sub, 1, CINZA), (largura - font.largura(sub, 1) - 40, 30))

        f = self.form
        f.comecar(pygame.Rect(0, 0, largura, altura))
        if self.vertical:
            # abas em duas linhas no topo
            for i, nome in enumerate(ABAS):
                if f.botao(f"aba{i}", 20 + (i % 4) * 232, 92 + (i // 4) * 48, 220, nome,
                           VERDE if i == self.aba else (110, 116, 140), h=40):
                    self.aba, f.rolagem, f.foco = i, 0, None
            area = pygame.Rect(20, 244, 930, altura - 244 - 110)
        else:
            # abas na lateral (fora da área com rolagem)
            for i, nome in enumerate(ABAS):
                if f.botao(f"aba{i}", 40, 96 + i * 40, 210, nome, VERDE if i == self.aba else (110, 116, 140), h=34):
                    self.aba, f.rolagem, f.foco = i, 0, None
            if self.mudou():
                f.paragrafo(40, 516, "Alterações guardadas em rascunho. Salvar e aplicar ativa as escolhas.", 210, AMARELO)
            area = pygame.Rect(280, 90, 960, 540)
        f.terminar()

        # conteúdo da aba, com rolagem
        f.comecar(area, rolar=True)
        x, y = area.x + 10, area.y + 6
        desenhar_aba = [self.aba_inicio, self.aba_clima, self.aba_horarios, self.aba_notificacoes,
                        self.aba_empresas, self.aba_chaves, self.aba_widgets, self.aba_central, self.aba_backup, self.aba_atualizacoes][self.aba]
        fim = desenhar_aba(x, y)
        f.terminar(fim - area.y + 20)
        if f.altura > area.h:      # barrinha de rolagem
            prop = area.h / f.altura
            barra = pygame.Rect(area.right + 8, area.y + int(f.rolagem * prop), 6, int(area.h * prop))
            pygame.draw.rect(tela, (90, 100, 130), barra)

        # rodapé
        f.comecar(pygame.Rect(0, 0, largura, altura))
        rodape = altura - 70
        if f.botao("salvar", largura - 280, rodape, 240, "Salvar e aplicar", VERDE, h=44):
            self.salvar()
        if f.botao("cancelar", largura - 450, rodape, 160, "Fechar", (160, 160, 180), h=44):
            self.fechar()
        texto_w = largura - 520
        if self.erro_salvar:
            f.paragrafo(40, rodape + 6, self.erro_salvar, texto_w, VERMELHO)
        elif self.vertical and self.mudou():
            f.paragrafo(40, rodape + 12, "Rascunho guardado; falta aplicar.", texto_w, AMARELO)
        else:
            f.paragrafo(40, rodape + 12, "Esc fecha. Ctrl+V cola. Tab vai para o próximo campo.", texto_w, CINZA)
        f.terminar()
        f.fim_do_quadro()
        self.guardar_rascunho()
        if self.original is None:
            self.original = self._foto()

    # ---------- abas ----------
    def aba_inicio(self, x, y):
        f = self.form
        y = f.secao(x, y, "Você", LARGURA)
        f.texto(x, y, "Seu nome (aparece no bom dia)")
        self.cfg["usuario"]["nome"] = f.campo("nome", x, y + 22, 420, self.cfg["usuario"]["nome"], dica="ex.: Felipe")
        y += 80
        self.cfg["demo"] = f.alternar("demo", x, y, self.cfg["demo"], "Modo demonstração (empresas de exemplo, sem contas reais)")
        y += 40
        if sys.platform == "win32" or sys.platform.startswith("linux"):
            self.iniciar_sistema = f.alternar("inicio_auto", x, y, self.iniciar_sistema, "Abrir automaticamente ao entrar na sessão")
            y += 40
        if sys.platform.startswith("linux") or sys.platform=="win32":
            self.cfg["tela"]["manter_ativo"] = f.alternar("manter_ativo", x, y, self.cfg["tela"].get("manter_ativo", False), "Ao fechar o painel, continuar no widget da área de trabalho")
            y += 40
            y = f.paragrafo(x, y, "O monitor continua enquanto sua sessão estiver ativa. Para encerrar de verdade: Ctrl+Q no painel ou Encerrar no menu do widget.", LARGURA) + 12
        self.cfg["tela"]["bandeja_ao_fechar"]=f.alternar("bandeja_fechar",x,y,self.cfg["tela"].get("bandeja_ao_fechar",True),"Continuar na bandeja ao fechar o painel (se disponível)")
        y+=42
        y = f.paragrafo(x,y,"Quando a bandeja estiver disponível, fechar o painel mantém o app ativo. Use o menu da bandeja para abrir, pausar avisos ou encerrar. Ctrl+Q encerra tudo.",LARGURA)+12
        y = self._tela(x, y)
        y = f.secao(x, y + 10, "Fuso horário", LARGURA)
        y = f.paragrafo(x, y, "Ajustado sozinho quando você escolhe o local do clima. Mude aqui se precisar.", LARGURA)
        self.cfg["usuario"]["fuso"] = f.opcoes("fuso", x, y + 6, self.cfg["usuario"]["fuso"], FUSOS, 200, 4)
        return y + 6 + 42 * 3

    def _tela(self, x, y):
        """Orientação, resolução e tela cheia (o layout se ajusta como uma media query)."""
        from .tela import ORIENTACOES, RESOLUCOES
        f, t = self.form, self.cfg["tela"]
        y = f.secao(x, y + 10, "Tela", LARGURA)
        from . import temas
        f.texto(x, y, "Paleta dos painéis e do widget")
        t["tema"] = f.opcoes("tema", x, y + 26, t.get("tema", "original"), temas.OPCOES, 200, 3)
        y += 76
        t["widget"] = f.alternar("widget", x, y, t.get("widget", False), "Fixar widget na área de trabalho (atrás dos aplicativos)")
        y += 48
        y = f.paragrafo(x, y, "Automática: o layout fica vertical quando a janela é mais alta que larga, e horizontal "
                              "no contrário. Dá para redimensionar a janela arrastando a borda.", LARGURA)
        t["orientacao"] = f.opcoes("orient", x, y + 6, t["orientacao"], ORIENTACOES, 200, 4)
        y += 56
        f.texto(x, y, "Tamanho da janela ao abrir")
        lista = RESOLUCOES["vertical" if t["orientacao"] == "vertical" else "horizontal"]
        if t["orientacao"] == "automatica":
            lista = RESOLUCOES["horizontal"] + RESOLUCOES["vertical"]
        escolhas = [(r, r.replace("x", " x ")) for r in lista]
        if t["resolucao"] not in lista:
            t["resolucao"] = lista[1]
        t["resolucao"] = f.opcoes("resol", x, y + 26, t["resolucao"], escolhas, 200, 4)
        y += 26 + 42 * ((len(escolhas) + 3) // 4) + 8
        t["tela_cheia"] = f.alternar("cheia", x, y, t["tela_cheia"], "Tela cheia (ocupa o monitor inteiro)")
        return y + 40

    def aba_clima(self, x, y):
        f = self.form
        y = f.secao(x, y, "Preencher pelo CEP", LARGURA)
        self.cep = f.campo("cep", x, y, 240, self.cep, dica="00000-000")
        if f.botao("buscarcep", x + 258, y, 220, "Buscar CEP"):
            self.rodar("buscarcep", localizacao.buscar_cep, self.cep,
                       depois=lambda r: self.escolher_local(r) or "Endereço preenchido pelo ViaCEP.")
        y = f.status(x, y + 48, self.mensagens.get("buscarcep")) + 12
        y = f.secao(x, y, "Ou localizar por endereço / IP", LARGURA)
        y = f.paragrafo(x, y, "Digite um endereço, bairro ou cidade e clique em Buscar. Depois escolha o resultado certo.", LARGURA)
        self.busca = f.campo("busca", x, y + 8, 520, self.busca, dica="ex.: Av. Paulista 1000, São Paulo")
        if f.botao("buscar", x + 532, y + 8, 120, "Buscar"):
            self.rodar("buscar", assistente.buscar_endereco, self.busca,
                       depois=lambda r: self.dados.__setitem__("enderecos", r) or f"{len(r)} resultado(s). Clique no certo:")
        if f.botao("aqui", x + 664, y + 8, 236, "Localização por IP"):
            self.rodar("buscar", assistente.minha_localizacao,
                       depois=lambda r: self.dados.__setitem__("enderecos", [r]) or "Aproximação da cidade pelo IP. Confirme abaixo; use CEP para preencher o endereço.")
        y = f.status(x, y + 52, self.mensagens.get("buscar")) + 6
        for i, r in enumerate(self.dados.get("enderecos", [])):
            rotulo = font.cortar(r["local"], LARGURA - 30)
            if f.botao(f"end{i}", x, y, LARGURA, rotulo, (120, 200, 255)):
                self.escolher_local(r)
            y += 42
        y = f.secao(x, y + 14, "Escolhido", LARGURA)
        c = self.cfg["clima"]
        y = f.paragrafo(x, y, c.get("local") or "nenhum", LARGURA, BRANCO)
        if c.get("endereco"):
            e = c["endereco"]
            y = f.paragrafo(x, y, f"CEP {e['cep']} · {e['bairro']} · {e['cidade']} / {e['uf']}", LARGURA) + 8
            f.texto(x, y, "Número (opcional; não vem no CEP)")
            e["numero"] = f.campo("numero_endereco", x + 400, y - 4, 170, e.get("numero", ""))
            y += 46
        if c.get("precisao"):
            y = f.paragrafo(x, y, "Precisão da localização: " + c["precisao"], LARGURA)
        if c.get("lat") is not None:
            y = f.paragrafo(x, y, f"coordenadas {c['lat']}, {c['lon']}  |  fuso {self.cfg['usuario']['fuso']}", LARGURA)
        y = f.status(x, y + 8, self.mensagens.get("detalhes_local")) + 12
        f.texto(x, y, "Cenário do seu ambiente")
        c["ambiente"] = f.opcoes("ambiente", x, y + 26, c.get("ambiente", "automatico"),
                                  [("automatico", "Automático"), ("urbano", "Urbano"), ("floresta", "Floresta"), ("campo", "Campo")], 210, 4)
        y += 76
        detectado = c.get("ambiente_detectado", "desconhecido")
        y = f.paragrafo(x, y, "Estimativa OpenStreetMap: " + (detectado if detectado != "desconhecido" else "não classificado; cenário urbano padrão") + ". Você pode corrigir acima.", LARGURA)
        if f.botao("climaagora", x, y + 10, 220, "Ver o clima agora"):
            def ver():
                k = weather.buscar(self.cfg["clima"], self.cfg["usuario"]["fuso"])
                return f"Agora em {k.cidade}: {k.temperatura:.0f}°, {k.descricao}, chuva {k.prob_chuva}%"
            self.rodar("climaagora", ver)
        y = f.status(x, y + 56, self.mensagens.get("climaagora")) + 12
        return f.paragrafo(x, y, "Endereços: ViaCEP / © OpenStreetMap contributors. Clima: Open-Meteo. IP: ipwho.is (aproximado).", LARGURA)

    def escolher_local(self, r):
        ambiente = self.cfg["clima"].get("ambiente", "automatico")
        self.cfg["clima"] = {**r, "cidade": r.get("cidade") or r["local"].split(",")[0],
                             "ambiente": ambiente, "ambiente_detectado": "desconhecido"}
        self.dados["enderecos"] = []
        escolhido = self.cfg["clima"]
        if r.get("fuso"):
            self.cfg["usuario"]["fuso"] = r["fuso"]
        def aplicar(detalhes):
            if self.cfg["clima"] is not escolhido:
                return "Seleção anterior ignorada."
            escolhido["ambiente_detectado"] = detalhes.get("ambiente_detectado", "desconhecido")
            if detalhes.get("fuso"):
                self.cfg["usuario"]["fuso"] = detalhes["fuso"]
            return "Local pronto. Confira o endereço e a estimativa do cenário."
        self.rodar("detalhes_local", localizacao.enriquecer, dict(r), depois=aplicar, aguarde="conferindo fuso e ambiente do local…")

    def aba_horarios(self, x, y):
        f = self.form
        h = self.cfg["horarios"]
        y = f.secao(x, y, "Animações e resumos do dia", LARGURA)
        f.texto(x, y + 10, "Bom dia (resumo da manhã)")
        h["inicio_dia"] = f.hora("ini", x + 420, y, h["inicio_dia"])
        f.texto(x, y + 60, "Fim do expediente")
        h["fim_dia"] = f.hora("fim", x + 420, y + 50, h["fim_dia"])
        return y + 110

    def aba_notificacoes(self, x, y):
        f, n, ch = self.form, self.cfg["notificacoes"], self.chaves
        y = f.secao(x,y,"Silêncio e compromissos",LARGURA)
        silencio=n.setdefault("silencio", {"ativo":False,"inicio":"22:00","fim":"07:00","permitir_urgentes":True})
        silencio["ativo"]=f.alternar("silencio",x,y,silencio.get("ativo",False),"Pausar notificações no horário de silêncio")
        y+=42
        if silencio["ativo"]:
            for i,(campo,nome) in enumerate([("inicio","Começa às"),("fim","Termina às")]):
                f.texto(x+i*280,y,nome)
                silencio[campo]=f.campo("silencio_"+campo,x+i*280,y+28,240,silencio.get(campo,"22:00" if campo=="inicio" else "07:00"))
            y+=80
            silencio["permitir_urgentes"]=f.alternar("urgentes_silencio",x,y,silencio.get("permitir_urgentes",True),"Permitir avisos urgentes mesmo no silêncio")
            y+=44
        lembretes=self.cfg.setdefault("lembretes",{"antecedencia":15})
        f.texto(x,y,"Lembrar antes dos compromissos")
        lembretes["antecedencia"]=f.opcoes("antecedencia",x,y+28,lembretes.get("antecedencia",15),[(0,"Desativado"),(5,"5 minutos"),(15,"15 minutos"),(30,"30 minutos")],210,4)
        y+=86
        sistema=self.cfg.setdefault("alertas_sistema",{"ativo":True})
        sistema["ativo"]=f.alternar("alertas_sistema",x,y,sistema.get("ativo",True),"Avisar sobre CPU sustentada, disco cheio e bateria baixa")
        y+=42
        if sistema["ativo"]:
            for i,(campo,nome,padrao) in enumerate([("cpu","CPU acima de (%)",90),("disco","Disco acima de (%)",90),("bateria","Bateria abaixo de (%)",20)]):
                f.texto(x+i*300,y,nome)
                sistema[campo]=self.numero("limite_"+campo,x+i*300,y+28,270,sistema.get(campo,padrao),1,100)
            y+=80
            y=f.paragrafo(x,y,"CPU: precisa permanecer acima do limite por 5 minutos. Avisos do sistema repetem no máximo a cada 6 horas; o app precisa estar em execução.",LARGURA)+18
        y = f.secao(x, y, "Alertas de e-mail", LARGURA)
        y = f.paragrafo(x, y, "Escolha os alertas dentro da conexão Gmail. A verificação ocorre a cada 2 minutos; a primeira leitura apenas reconhece as mensagens existentes. O computador precisa estar ligado, com internet e com o app em execução.", LARGURA) + 18
        if sys.platform.startswith("linux") or sys.platform=="win32":
            from .. import desktop
            y = f.secao(x, y, "Neste computador", LARGURA)
            n["desktop"] = f.alternar("ndesktop", x, y, n.get("desktop", True), "Mostrar notificações na área de trabalho")
            y += 40
            if desktop.disponivel():
                if f.botao("testdesktop", x, y, 260, "Testar neste computador"):
                    self.rodar("testdesktop", desktop.notificar, "PixelDigest", "As notificações locais estão funcionando!")
                y = f.status(x, y + 46, self.mensagens.get("testdesktop")) + 12
            else:
                y = f.paragrafo(x, y, "Falta notify-send. No Ubuntu/Pop!_OS: sudo apt install libnotify-bin. Depois reabra o app.", LARGURA) + 12
        y = self.telegram_config(x,y)
        y = f.secao(x, y, "Discord", LARGURA)
        n["discord"] = f.alternar("ndisc", x, y, n["discord"], "Mandar os avisos para um canal do Discord")
        y += 40
        if n["discord"]:
            y = self._discord(x, y)
        y = f.secao(x, y + 10, "Celular (app ntfy, grátis)", LARGURA)
        n["celular"] = f.alternar("ncel", x, y, n["celular"], "Mandar os avisos para o celular")
        y += 40
        if n["celular"]:
            topo = y
            y = f.paragrafo(x, y, "1. Instale o app ntfy (Play Store).  2. Toque em + e digite o tópico abaixo, "
                                  "ou leia o QR code com a câmera.  3. Clique em Testar.", 560)
            f.texto(x, y + 8, "Tópico (funciona como senha, não divulgue)")
            ch["NTFY_TOPIC"] = f.campo("topico", x, y + 30, 420, ch["NTFY_TOPIC"], dica="clique em Gerar")
            if f.botao("gertop", x + 430, y + 30, 120, "Gerar"):
                ch["NTFY_TOPIC"] = assistente.novo_topico()
            if f.botao("testcel", x, y + 76, 220, "Testar celular"):
                self.rodar("testcel", assistente.testar_ntfy, ch["NTFY_SERVER"], ch["NTFY_TOPIC"], ch["NTFY_TOKEN"])
            y = f.status(x, y + 120, self.mensagens.get("testcel"))
            if ch["NTFY_TOPIC"]:
                lado = f.qrcode(x + 640, topo, f"{ch['NTFY_SERVER'].rstrip('/')}/{ch['NTFY_TOPIC']}", 5) or 0
                y = max(y, topo + lado + 10)
        y = f.secao(x, y + 10, "Avançado (opcional)", LARGURA)
        f.texto(x, y, "Servidor ntfy")
        ch["NTFY_SERVER"] = f.campo("ntfysrv", x, y + 22, 420, ch["NTFY_SERVER"])
        f.texto(x + 470, y, "Token do ntfy")
        ch["NTFY_TOKEN"] = f.campo("ntfytok", x + 470, y + 22, 420, ch["NTFY_TOKEN"], secreto=True, dica="vazio no ntfy.sh")
        return y + 70

    def _discord(self, x, y):
        f = self.form
        y = f.paragrafo(x, y, "No Discord: editar canal > Integrações > Webhooks > Novo webhook > Copiar URL. Cole aqui:", LARGURA)
        self.chaves["DISCORD_WEBHOOK_URL"] = f.campo("webhook", x, y + 8, 760, self.chaves["DISCORD_WEBHOOK_URL"],
                                                    secreto=True, dica="https://discord.com/api/webhooks/...")
        if f.botao("testdisc", x, y + 52, 220, "Testar Discord"):
            self.rodar("testdisc", assistente.testar_discord, self.chaves["DISCORD_WEBHOOK_URL"].strip())
        return f.status(x, y + 96, self.mensagens.get("testdisc")) + 6

    def aba_empresas(self, x, y):
        f = self.form
        y = f.paragrafo(x, y, "Adicione as empresas em que você trabalha e ligue os serviços que cada uma usa. "
                              "As chaves de cada serviço ficam na aba Chaves de API.", LARGURA) + 10
        for i, emp in enumerate(list(self.cfg["empresas"])):
            topo = y
            pygame.draw.rect(f.tela, config.cor_rgb(emp.get("cor", "#5ab0ff")), f.r(x - 10, topo, 4, 10))
            f.texto(x, y, "Nome da empresa")
            novo_nome = f.campo(f"emp{i}nome", x, y + 22, 420, emp["nome"], dica="ex.: Minha Empresa")
            emp["nome"] = novo_nome
            f.texto(x + 470, y, "Cor")
            emp["cor"] = f.cores(f"emp{i}cor", x + 470, y + 24, emp.get("cor", PALETA[0]))
            y += 72
            emp["ativa"] = f.alternar(f"emp{i}ativa", x, y, emp.get("ativa", True),
                                      "Empresa ativa" if emp.get("ativa", True) else "Desligada: nada desta empresa é buscado")
            y += 40
            f.texto(x, y, "Serviços que essa empresa usa:")
            y += 24
            ligados = {c["tipo"] for c in emp["conectores"]}
            for j, (tipo, rotulo) in enumerate(SERVICOS):
                marcado, _ = f.chip(f"emp{i}{tipo}", x + (j % 3) * 300, y + (j // 3) * 38, rotulo, tipo in ligados)
                if marcado and tipo not in ligados:
                    emp["conectores"].append(servico_novo(tipo, emp["nome"] or f"empresa{i}"))
                elif not marcado and tipo in ligados:
                    emp["conectores"] = [c for c in emp["conectores"] if c["tipo"] != tipo]
            y += 38 * ((len(SERVICOS) + 2) // 3) + 8
            rotulo = "Clique de novo para confirmar" if self.confirmar_remover == i else "Remover empresa"
            if f.botao(f"emp{i}rem", x, y, 300, rotulo, VERMELHO):
                if self.confirmar_remover == i:
                    self.cfg["empresas"].pop(i)
                    self.confirmar_remover = None
                    return y
                self.confirmar_remover = i
            pygame.draw.rect(f.tela, config.cor_rgb(emp.get("cor", "#5ab0ff")), f.r(x - 10, topo, 4, y + 34 - topo))
            y += 60
        if f.botao("addemp", x, y, 300, "+ Adicionar empresa", VERDE, h=40):
            n = len(self.cfg["empresas"])
            self.cfg["empresas"].append({"nome": "", "cor": PALETA[n % len(PALETA)], "conectores": []})
            self.mensagens.pop("addemp", None)
        return y + 50

    def adicionar_conexao(self, tipo):
        for emp in self.cfg["empresas"]:
            if not emp.get("ativa", True):
                continue
            for con in emp["conectores"]:
                if con["tipo"] == tipo and self.conexao_pendente(con):
                    self.conexao_selecionada = self.id_conexao(con)
                    self.aba, self.form.rolagem, self.form.foco = 5, 0, None
                    self.mensagens["conexoes"] = ("Continue a conexão pendente abaixo. Nenhuma cópia foi criada.", VERDE)
                    return
        nomes = {"gmail": "Pessoal", "slack": "Slack", "clickup": "ClickUp", "todoist": "Todoist"}
        nome = nomes[tipo]
        existentes = {e["nome"] for e in self.cfg["empresas"]}
        n = 2
        while nome in existentes:
            nome = f"{nomes[tipo]} {n}"
            n += 1
        con = servico_novo(tipo, nome)
        self.cfg["empresas"].append({"nome": nome, "ativa": True, "cor": PALETA[len(existentes) % len(PALETA)],
                                     "conectores": [con]})
        self.conexao_selecionada = self.id_conexao(con)
        self.aba, self.form.rolagem, self.form.foco = 5, 0, None
        self.guardar_rascunho(forcar=True)

    def id_conexao(self, con):
        return self._ids_conexoes.setdefault(id(con), uuid.uuid4().hex[:12])

    def conexao_pendente(self, con):
        if con["tipo"] == "gmail":
            return not con.get("email") and not (config.TOKENS / f"google-{con.get('conta', 'padrao')}.json").exists()
        token = self.chaves.get(con.get("token_env"), os.getenv(con.get("token_env", ""), ""))
        if con["tipo"] == "todoist":
            return not token
        if con["tipo"] == "clickup":
            return not token or not con.get("equipe_id")
        return not token or not (con.get("canais") or con.get("incluir_dms"))

    def remover_conexao(self, emp, con):
        emp["conectores"].remove(con)
        if not emp["conectores"]:
            self.cfg["empresas"].remove(emp)
        self.conexao_selecionada = None
        self.confirmar_conexao = None
        self.guardar_rascunho(forcar=True)

    def abrir_conexao(self, id_):
        self.conexao_selecionada = id_
        self.form.rolagem, self.form.foco = 0, None
        self.confirmar_conexao = None

    def linha_conexao(self, id_, tipo, titulo, descricao, x, y):
        f = self.form
        rect = f.r(x, y, LARGURA, 76)
        pygame.draw.rect(f.tela, (26, 39, 58) if f.sobre(rect) else (18, 28, 43), rect)
        pygame.draw.line(f.tela, (50, 60, 80), rect.bottomleft, rect.bottomright)
        f.tela.blit(icons.conexao(tipo, 40), (x + 14, y + 18 - f.desloc))
        f.texto(x + 72, y + 10, titulo, BRANCO, 3, "rotulo")
        f.texto(x + 72, y + 43, font.cortar(descricao, LARGURA - 110, 1), CINZA, 1)
        if f.clicou(rect):
            return True
        return False

    def aba_chaves(self, x, y):
        f = self.form
        conexoes = [(e, c) for e in self.cfg["empresas"] for c in e["conectores"]]
        selecionada = next(((e, c) for e, c in conexoes if self.id_conexao(c) == self.conexao_selecionada), None)
        if selecionada or self.conexao_selecionada == "ia":
            if f.botao("voltar_conexoes", x, y, 260, "Voltar às conexões", h=38):
                self.abrir_conexao(None)
                return y + 48
            y += 60
            if self.conexao_selecionada == "ia":
                return self._chaves_ia(x, y)
            emp, con = selecionada
            id_ = self.id_conexao(con)
            nome_servico=dict(SERVICOS)[con["tipo"]]
            titulo=nome_servico if emp["nome"]==nome_servico else f"{nome_servico} · {emp['nome']}"
            y = f.secao(x, y, titulo, LARGURA)
            emp["ativa"] = f.alternar(id_ + "ativa", x, y, emp.get("ativa", True), "Monitorar esta conta")
            y += 46
            y = self.estado_conexao(emp, con, x, y)
            y = getattr(self, f"_chaves_{con['tipo']}")(id_, emp, con, x, y)
            if f.botao("testar_" + id_, x, y, 260, "Testar conexão"):
                self.rodar(id_ + "teste", lambda e=emp, c=con: assistente.testar_servico(
                    c["tipo"], e["nome"], copy.deepcopy(c), self._cfg_pronto()))
            y = f.status(x, y + 46, self.mensagens.get(id_ + "teste")) + 24
            if f.botao("remover_" + id_, x, y, 300, "Confirmar remoção" if self.confirmar_conexao == id_ else "Remover do painel", VERMELHO):
                if self.confirmar_conexao == id_:
                    self.remover_conexao(emp, con)
                else:
                    self.confirmar_conexao = id_
            return f.paragrafo(x,y+48,"Remover do painel não revoga o acesso no provedor. "+("Use Remover login local para apagar o token Google deste computador." if con["tipo"]=="gmail" else "Revogue o token no serviço se quiser cortar o acesso."),LARGURA)

        y = f.paragrafo(x, y, "Escolha uma conexão para configurar. Cada conta tem suas próprias opções.", LARGURA, BRANCO) + 8
        y = f.paragrafo(x, y, "Dados salvos neste computador. Conexões e IA usam os serviços que você autorizar.", LARGURA, CINZA, 1) + 22
        if conexoes:
            y = f.secao(x, y, "Suas conexões", LARGURA)
        for emp, con in conexoes:
            estado = "Configuração pendente" if self.conexao_pendente(con) else "Dados locais salvos · teste para verificar o acesso"
            if con["tipo"] == "gmail" and not self.conexao_pendente(con):
                salvo = (config.TOKENS / f"google-{con.get('conta', 'padrao')}.json").exists()
                estado = "Login salvo neste computador · teste para verificar" if salvo else "Reconectar · login local não encontrado"
            if not emp.get("ativa", True):
                estado = "Monitoramento desativado"
            descricao = " · ".join(filter(None, (con.get("email"), estado)))
            if self.linha_conexao(self.id_conexao(con), con["tipo"], f"{dict(SERVICOS)[con['tipo']]} · {emp['nome']}", descricao, x, y):
                self.abrir_conexao(self.id_conexao(con))
            y += 84
        y = f.secao(x, y + 12, "Adicionar conexão", LARGURA)
        descricoes = {"gmail": "E-mails e calendário com um login Google, somente para leitura",
                      "slack": "Canais e mensagens que você escolher acompanhar",
                      "clickup": "Tarefas e prazos do seu espaço de trabalho", "todoist":"Tarefas, prioridades e prazos da sua conta"}
        for tipo, rotulo in sorted(SERVICOS, key=lambda p: p[0] != "gmail"):
            if self.linha_conexao("novo_" + tipo, tipo, rotulo, descricoes[tipo], x, y):
                self.adicionar_conexao(tipo)
            y += 84
        if self.linha_conexao("ia", "ia", "Inteligência artificial", "OmniRoute, Claude ou resumo local sem IA", x, y):
            self.abrir_conexao("ia")
        y += 84
        if self.linha_conexao("avisos", "avisos", "Canais de notificação", "Notificações neste computador, Discord e celular via ntfy", x, y):
            self.aba, self.form.rolagem = 3, 0
        y += 104
        y = f.secao(x, y, "Seus dados neste computador", LARGURA)
        return f.paragrafo(x, y, "Configurações, credenciais e resumos ficam em arquivos locais, fora do Git. No Linux, os arquivos gravados pelo app têm acesso restrito ao seu usuário, mas não são criptografados. Os serviços conectados recebem requisições; ao ativar IA ou Discord/ntfy, o conteúdo necessário é enviado ao serviço escolhido. Nenhum software oferece segurança absoluta.", LARGURA)

    def _segredo(self, id_, con, campo, x, y, w, rotulo, dica):
        """Campo de chave secreta: o valor vai para self.chaves[nome da variável]."""
        nome = con.setdefault(f"{campo}_env", nome_segredo(id_, campo))
        self.form.texto(x, y, rotulo)
        self.chaves[nome] = self.form.campo(id_ + campo, x, y + 22, w, self.chaves.get(nome, os.getenv(nome, "")),
                                            secreto=True, dica=dica)
        return self.chaves[nome]

    def _chaves_slack(self, id_, emp, con, x, y):
        f = self.form
        y = f.paragrafo(x, y, "Use o token de USUÁRIO (xoxp-): ele lê como você, então aparecem seus canais privados "
                              "e suas DMs. No app em api.slack.com/apps, em OAuth & Permissions > User Token Scopes, "
                              "adicione channels:history, channels:read, groups:history, groups:read, im:history, "
                              "im:read, mpim:history, mpim:read e users:read. Reinstale e copie o User OAuth Token.", LARGURA)
        if f.botao(id_ + "guia", x, y + 6, 240, "Abrir api.slack.com"):
            webbrowser.open("https://api.slack.com/apps")
        y += 50
        token = self._segredo(id_, con, "token", x, y, 700, "Token do Slack (de usuário, começa com xoxp-)", "xoxp-...")
        if f.botao(id_ + "con", x + 710, y + 22, 180, "Conectar"):
            def pronto(r, c=con, k=id_):
                texto, canais, usuario = r
                self.dados[k + "canais"] = canais
                if usuario:                      # token de usuário: o ID de membro é o do próprio token
                    c["meu_id"] = usuario
                # tira da seleção canais que não existem mais (ou que este token não enxerga)
                existentes = {cid for cid, _ in canais}
                sumidos = [cid for cid in c.get("canais", []) if cid not in existentes]
                c["canais"] = [cid for cid in c.get("canais", []) if cid in existentes]
                if sumidos:
                    texto += f". Removi {len(sumidos)} canal(is) que não existem mais"
                return f"{texto}. Marque os canais que quer acompanhar:"
            self.rodar(id_ + "con", assistente.slack_conectar, token.strip(), depois=pronto)
        y = f.status(x, y + 66, self.mensagens.get(id_ + "con"))
        canais = self.dados.get(id_ + "canais")
        escolhidos = set(con.get("canais", []))
        if canais:
            cx, cy = x, y + 4
            for cid, nome in canais:
                w = Form.largura_chip("#" + nome)
                if cx + w > x + LARGURA:
                    cx, cy = x, cy + 38
                marcado, w = f.chip(id_ + cid, cx, cy, "#" + nome, cid in escolhidos)
                if marcado:
                    escolhidos.add(cid)
                else:
                    escolhidos.discard(cid)
                cx += w + 8
            con["canais"] = sorted(escolhidos)
            y = cy + 44
        elif escolhidos:
            y = f.paragrafo(x, y + 4, f"{len(escolhidos)} canal(is) escolhido(s). Clique em Conectar para mudar.", LARGURA) + 6
        f.texto(x, y + 4, "Seu ID de membro no Slack (para saber quando te marcam)")
        con["meu_id"] = f.campo(id_ + "meuid", x, y + 26, 420, con.get("meu_id", ""), dica="U0123... (perfil > Copiar ID)")
        con["incluir_dms"] = f.alternar(id_ + "dms", x + 450, y + 30, con.get("incluir_dms", False),
                                        "Ler DMs e grupos")
        return y + 76

    def _chaves_clickup(self, id_, emp, con, x, y):
        f = self.form
        y = f.paragrafo(x, y, "No ClickUp: avatar > Configurações > Apps > API Token > Gerar. Cole abaixo e clique em Conectar.", LARGURA)
        y += 8
        token = self._segredo(id_, con, "token", x, y, 700, "Token pessoal do ClickUp", "pk_...")
        if f.botao(id_ + "con", x + 710, y + 22, 180, "Conectar"):
            def pronto(lista, k=id_, c=con):
                self.dados[k + "ws"] = lista
                if len(lista) == 1:
                    c["equipe_id"] = lista[0][0]
                    return f"conectado ao workspace {lista[0][1]}"
                return "escolha o workspace:"
            self.rodar(id_ + "con", assistente.clickup_workspaces, token.strip(), depois=pronto)
        y = f.status(x, y + 66, self.mensagens.get(id_ + "con"))
        lista = self.dados.get(id_ + "ws", [])
        if len(lista) > 1:
            con["equipe_id"] = f.opcoes(id_ + "ws", x, y + 4, con.get("equipe_id"), lista, 290, 3)
            y += 4 + 42 * ((len(lista) + 2) // 3)
        f.texto(x, y + 4, f"Workspace escolhido: {con.get('equipe_id') or 'nenhum'}", CINZA)
        return y + 34

    def _chaves_ia(self, x, y):
        f, ia = self.form, self.cfg["ia"]
        y = f.secao(x, y + 8, "Resumo com IA (opcional)", LARGURA)
        ia["provedor"] = f.opcoes("provedor_ia", x, y, ia.get("provedor", "anthropic"),
                                  [("nenhum", "Sem IA"), ("anthropic", "Claude direto"), ("omniroute", "OmniRoute")], 260, 3)
        y += 54
        if ia["provedor"] == "nenhum":
            return f.paragrafo(x, y, "Os e-mails usam um resumo simples, sem enviar o conteúdo para uma IA.", LARGURA)
        if ia["provedor"] == "anthropic":
            return self._chaves_claude(x, y)
        y = f.paragrafo(x, y, "Use a URL da API e uma chave gerada no dashboard do seu OmniRoute. O texto dos e-mails será enviado ao roteador e ao provedor que ele selecionar.", LARGURA, BRANCO) + 10
        f.texto(x, y, "URL base da API")
        ch = self.chaves
        ch["OMNIROUTE_BASE_URL"] = f.campo("omniurl", x, y + 24, 880, ch.get("OMNIROUTE_BASE_URL") or "http://localhost:20128/v1")
        y += 82
        f.texto(x, y, "Chave do OmniRoute (fica no .env local)")
        ch["OMNIROUTE_API_KEY"] = f.campo("omnikey", x, y + 24, 880, ch.get("OMNIROUTE_API_KEY", ""), secreto=True)
        y += 82
        f.texto(x, y, "Modelo ou combo")
        ch["OMNIROUTE_MODEL"] = f.campo("omnimodelo", x, y + 24, 880,
                                       ch.get("OMNIROUTE_MODEL") or "auto")
        y += 78
        if f.botao("omnimodelos", x, y, 240, "Listar modelos"):
            self.rodar("omni", ia_gateway.modelos, ch["OMNIROUTE_BASE_URL"].strip(), ch["OMNIROUTE_API_KEY"].strip(),
                       depois=lambda modelos: self.dados.__setitem__("omnimodelos", modelos) or f"{len(modelos)} modelo(s) disponível(is).")
        if f.botao("omnitestar", x + 270, y, 240, "Testar conexão"):
            def testar():
                ia_gateway.completar(ch["OMNIROUTE_BASE_URL"], ch["OMNIROUTE_API_KEY"], ch["OMNIROUTE_MODEL"],
                                     [{"role": "user", "content": "Responda somente: conexão OK"}])
                return "OmniRoute respondeu pelo modelo escolhido."
            self.rodar("omni", testar)
        y = f.status(x, y + 48, self.mensagens.get("omni")) + 8
        for i, modelo in enumerate(self.dados.get("omnimodelos", [])[:20]):
            if f.botao(f"omnim{i}", x, y, 880, font.cortar(modelo, 840, 2), h=34):
                ch["OMNIROUTE_MODEL"] = modelo
            y += 40
        if len(self.dados.get("omnimodelos", [])) > 20:
            y = f.paragrafo(x, y, "Exibindo os primeiros 20 modelos. Para usar outro, copie o ID do dashboard para o campo Modelo ou combo.", LARGURA)
        return y

    def _chaves_claude(self, x, y):
        """Chave do Claude para o resumo dos e-mails com IA."""
        f = self.form
        y = f.secao(x, y + 6, "Resumo dos e-mails com IA (Claude)", LARGURA)
        y = f.paragrafo(x, y, "Com a chave, os 10 e-mails mais recentes de cada conta viram um resumo dos pontos "
                              "importantes. O texto dos e-mails é enviado para a API da Anthropic. Crie a chave em "
                              "console.anthropic.com > API Keys.", LARGURA)
        if f.botao("claudeguia", x, y + 6, 260, "Abrir console.anthropic.com"):
            webbrowser.open("https://console.anthropic.com/settings/keys")
        y += 52
        f.texto(x, y, "Chave do Claude")
        self.chaves["ANTHROPIC_API_KEY"] = f.campo("claudekey", x, y + 22, 640, self.chaves.get("ANTHROPIC_API_KEY", ""),
                                                   secreto=True, dica="sk-ant-...")
        if f.botao("claudetest", x + 720, y + 22, 170, "Testar"):
            self.rodar("claudetest", assistente.testar_claude, self.chaves["ANTHROPIC_API_KEY"].strip(),
                       self.cfg["ia"]["modelo"])
        y = f.status(x, y + 64, self.mensagens.get("claudetest"))
        f.texto(x, y + 6, "Modelo")
        from ..resumo_email import MODELOS
        self.cfg["ia"]["modelo"] = f.opcoes("modelo", x + 90, y, self.cfg["ia"]["modelo"], MODELOS, 260, 3)
        return y + 50

    def _chaves_gmail(self, id_, emp, con, x, y):
        f = self.form
        if not con.get("credenciais"):          # outra conta já tem o arquivo? usa o mesmo
            for e in self.cfg["empresas"]:
                for c in e["conectores"]:
                    if c is not con and c.get("tipo") == "gmail" and c.get("credenciais"):
                        con["credenciais"] = c["credenciais"]
        y = f.paragrafo(x, y, "Um login conecta Gmail e Google Agenda, somente para leitura. Escolha sua conta e autorize no navegador.", LARGURA, BRANCO) + 10
        if f.botao(id_ + "proc", x + 300, y, 280, "Importar JSON OAuth"):
            try:
                caminho = escolher_arquivo()
            except config.ConfigError as exc:
                self.mensagens[id_ + "login"] = (str(exc), VERMELHO)
                caminho = ""
            if caminho:
                try:
                    from ..connectors.google import cliente_oauth
                    cliente_oauth(caminho)
                    destino = config.TOKENS / f"google-cliente-{con.get('conta', 'padrao')}.json"
                    config.gravar_atomico(destino, config.Path(caminho).read_text(encoding="utf-8"))
                    con["credenciais"] = str(destino.resolve())
                    self.guardar_rascunho(forcar=True)
                except (OSError, config.ConfigError) as exc:
                    self.mensagens[id_ + "login"] = (str(exc), VERMELHO)
        conta = config.TOKENS / f"google-{con.get('conta', 'padrao')}.json"
        if f.botao(id_ + "config_app", x + 600, y, 280, "Configurar aplicativo"):
            self.dados[id_ + "config_app"] = not self.dados.get(id_ + "config_app", False)
        if f.botao(id_ + "login", x, y, 280, "Entrar com Google", VERDE):
            def entrar(e=emp, c=con):
                from ..connectors.google import GmailConector
                email = GmailConector(e["nome"], c, self._cfg_pronto()).login()
                return email
            def conectado(email):
                con["email"] = email
                self.guardar_rascunho(forcar=True)
                return f"Conectado como {email}. Salve e aplique para iniciar a sincronização."
            self._aplicar_chaves_no_ambiente()
            self.guardar_rascunho(forcar=True)
            self.rodar(id_ + "login", entrar, depois=conectado, aguarde="abrindo o navegador... escolha a conta certa e autorize")
        y = f.status(x, y + 48, self.mensagens.get(id_ + "login"))
        if conta.exists():
            y = f.paragrafo(x, y + 4, f"Login salvo{' como ' + con['email'] if con.get('email') else ''}. Use Testar conexão para verificar o acesso.", LARGURA, VERDE) + 10
            if f.botao(id_ + "sair", x, y, 260, "Remover login local", VERMELHO):
                conta.unlink(missing_ok=True)
                con.pop("email", None)
                self.guardar_rascunho(forcar=True)
            y += 48
        else:
            y = f.paragrafo(x, y + 4, "Ainda não conectado", LARGURA, AMARELO) + 16
        con["agenda"] = f.alternar(id_ + "agenda", x, y, con.get("agenda", True), "Incluir a Google Agenda")
        con["resumo_ia"] = f.alternar(id_ + "ia", x + 400, y, con.get("resumo_ia", False), "Resumir os e-mails com IA")
        y += 48
        y = f.secao(x, y, "Avisar sobre e-mails", LARGURA)
        for chave, rotulo, padrao in [("importantes", "Marcados como importantes no Gmail", True),
                                       ("notas_fiscais", "Notas fiscais (identificação pelo assunto)", True),
                                       ("compras", "Compras e pedidos (identificação pelo assunto)", True),
                                       ("novos", "Outros e-mails novos não lidos", False)]:
            opcoes = con.setdefault("alertas", {})
            opcoes[chave] = f.alternar(id_ + chave, x, y, opcoes.get(chave, padrao), rotulo)
            y += 40
        y = f.paragrafo(x, y, "Classificação feita neste computador, sem IA. Pode haver enganos; confira a mensagem original. O alerta mostra remetente e assunto nos canais de notificação ativados.", LARGURA) + 18
        if con.get("resumo_ia"):
            y = f.paragrafo(x, y, "IA ativada: remetente, assunto e trechos dos e-mails são enviados ao provedor configurado, inclusive via OmniRoute. Desative para manter o resumo local.", LARGURA, AMARELO) + 12
        y = self.regras_email(id_,con,x,y)
        configurado = con.get("credenciais") or (self.chaves.get("GOOGLE_CLIENT_ID") and self.chaves.get("GOOGLE_CLIENT_SECRET"))
        if not configurado or self.dados.get(id_ + "config_app"):
            y = f.secao(x, y + 8, "Identificação do aplicativo Google", LARGURA)
            y = f.paragrafo(x, y, "Configure uma vez para habilitar o login. Use um cliente OAuth do tipo Aplicativo para computador, com Gmail API e Calendar API habilitadas. Não é a senha do seu e-mail.", LARGURA) + 8
            if f.botao(id_ + "guia", x, y, 260, "Abrir Google Cloud"):
                webbrowser.open("https://console.cloud.google.com/apis/credentials")
            y += 48
            f.texto(x, y, "Client ID (alternativa ao arquivo JSON)")
            self.chaves["GOOGLE_CLIENT_ID"] = f.campo(id_ + "client_id", x, y + 24, 880, self.chaves.get("GOOGLE_CLIENT_ID", ""))
            y += 76
            f.texto(x, y, "Client secret")
            self.chaves["GOOGLE_CLIENT_SECRET", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"] = f.campo(id_ + "client_secret", x, y + 24, 880, self.chaves.get("GOOGLE_CLIENT_SECRET", ""), secreto=True)
            y += 76
            f.texto(x, y, "Ou caminho do arquivo JSON desktop")
            con["credenciais"] = f.campo(id_ + "cred", x, y + 24, 880, con.get("credenciais", ""), dica="Importe pelo botão acima ou cole o caminho do arquivo")
            y += 76
        return y

def escolher_arquivo(titulo="Credencial Google OAuth desktop"):
    """Janela do sistema para escolher o .json do Google."""
    try:
        import tkinter
        from tkinter import filedialog
        raiz = tkinter.Tk()
        raiz.withdraw()
        raiz.attributes("-topmost", True)
        caminho = filedialog.askopenfilename(title=titulo,
                                             filetypes=[("JSON", "*.json"), ("Todos", "*.*")])
        raiz.destroy()
        return caminho
    except Exception:
        try:
            from .widget_area import carregar_gtk
            Gtk, *_ = carregar_gtk()
            dialogo = Gtk.FileChooserDialog(title=titulo, action=Gtk.FileChooserAction.OPEN)
            dialogo.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Abrir", Gtk.ResponseType.ACCEPT)
            filtro = Gtk.FileFilter()
            filtro.set_name("Credenciais JSON")
            filtro.add_pattern("*.json")
            dialogo.add_filter(filtro)
            resposta = dialogo.run()
            caminho = dialogo.get_filename() if resposta == Gtk.ResponseType.ACCEPT else ""
            dialogo.destroy()
            return caminho or ""
        except Exception as exc:
            raise config.ConfigError("Não foi possível abrir o seletor. Cole o caminho do JSON no campo Arquivo de credenciais.") from exc
