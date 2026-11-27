# `pixeldigest/core.py`

[Voltar ao índice](README.md) · [Ver o arquivo](../../pixeldigest/core.py)

O Motor é o coração da automação. Ele roda numa thread separada da tela e liga cada gatilho à sua ação: horários, novidades nas fontes e comandos vindos da tela. Conversa com a tela por duas filas.

### Linhas 1 a 16

```python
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
```

Docstring com o fluxo gatilho, processamento e saída, e as regras para não repetir requisições: uma busca completa ao abrir, depois cada fonte no seu ritmo e só quando há novidade. Trocar de aba não busca nada; o botão Atualizar força a busca completa.

### Linha 17

```python
import json
```

Importa `json` (arquivo dos itens apagados).

### Linha 18

```python
import logging
```

Importa `logging`.

### Linha 19

```python
import os
```

Importa `os` para ler a chave do Claude da variável de ambiente.

### Linha 20

```python
import queue
```

Importa `queue`. Uma `queue.Queue` é uma fila segura para várias threads: uma coloca (`put`) e outra tira (`get`), sem precisar de trava manual.

### Linha 21

```python
import threading
```

Importa `threading` para a thread do motor e as threads de envio.

### Linha 22

```python
import time
```

Importa `time` para controlar quando cada fonte será conferida (`time.time()` devolve os segundos desde 1970).

### Linha 23

```python
from datetime import datetime
```

Importa `datetime`.

### Linha 25

```python
from . import connectors, digest, net, resumo_email
```

Importa nossos módulos: conectores, resumo, rede e resumo de e-mails.

### Linha 26

```python
from .config import DATA, ConfigError
```

Importa a pasta `data/` e o erro de configuração.

### Linha 27

```python
from .connectors import weather
```

Importa o conector de clima.

### Linha 28

```python
from .notify import Notificador
```

Importa o notificador (Discord e ntfy).

### Linha 29

```python
from .scheduler import Agenda, Diario, Intervalo
```

Importa as classes do agendador de tarefas.

### Linha 31

```python
log = logging.getLogger(__name__)
```

Logger do módulo.

### Linhas 33 a 34

```python
# De quanto em quanto tempo (segundos) cada tipo de fonte é conferido
INTERVALOS = {"gmail": 120, "slack": 600, "clickup": 900}
```

De quanto em quanto tempo cada tipo de fonte é conferido, em segundos: Gmail a cada 2 min (a conferência é barata), Slack 10 min e ClickUp 15 min.

### Linhas 37 a 38

```python
class Fonte:
    """Um conector + o que ele trouxe da última vez + quando conferir de novo."""
```

Classe `Fonte`: junta um conector com o resultado da última busca e o horário da próxima conferência.

### Linhas 40 a 41

```python
    def __init__(self, conector):
        self.conector = conector
```

Guarda o conector.

### Linha 42

```python
        self.intervalo = INTERVALOS.get(conector.tipo, 900)
```

Pega o intervalo do tipo; se o tipo não estiver no dicionário, usa 15 min.

### Linha 43

```python
        self.proxima = time.time() + self.intervalo
```

Próxima conferência: agora mais o intervalo.

### Linha 44

```python
        self.itens = None          # None = ainda não buscou
```

`None` quer dizer que ainda não buscou nada (diferente de lista vazia, que quer dizer que buscou e não veio nada).

### Linha 45

```python
        self.erro = None
```

Último erro da fonte, se houver.

### Linha 48

```python
class Motor(threading.Thread):
```

O `Motor` herda de `threading.Thread`: ele é uma thread, e o código do método `run` roda em paralelo à tela.

### Linhas 49 a 50

```python
    def __init__(self, cfg):
        super().__init__(daemon=True, name="motor")
```

Construtor. `daemon=True` faz a thread morrer junto com o programa (não segura o processo aberto). O nome "motor" aparece em logs e ferramentas de depuração.

### Linha 51

```python
        self.cfg = cfg
```

Guarda a configuração.

### Linha 52

```python
        self.eventos = queue.Queue()      # motor -> tela
```

Fila de eventos do motor para a tela (resumo novo, clima, animações, erro...).

### Linha 53

```python
        self.comandos = queue.Queue()     # tela -> motor
```

Fila de comandos da tela para o motor (atualizar, limpar, atalhos da demonstração).

### Linha 54

```python
        self.parar = threading.Event()
```

Sinal de parada. `Event` é uma bandeira compartilhada entre threads: começa desligada e `set()` liga.

### Linha 55

```python
        self.nome = cfg["usuario"]["nome"]
```

Nome do usuário, usado nas mensagens.

### Linha 56

```python
        self.conectores, self.erros_config = connectors.montar(cfg)
```

Monta os conectores das empresas ativas e guarda também os erros de configuração (ex.: chave faltando).

### Linha 57

```python
        self.fontes = [Fonte(c) for c in self.conectores]
```

Cria uma `Fonte` para cada conector.

### Linha 58

```python
        self.cores = {e["nome"]: e.get("cor", "#5ab0ff") for e in cfg["empresas"]}
```

Dicionário empresa para cor, usado na tela e nas notificações. É uma dict comprehension.

### Linha 59

```python
        self.notificador = Notificador(cfg)
```

Cria o notificador.

### Linha 60

```python
        self.vistos = digest.Vistos()
```

Cria o controle de itens já avisados.

### Linha 61

```python
        self.limpos = self._ler_limpos()      # itens que o usuário tirou do resumo
```

Carrega os itens que o usuário apagou do resumo.

### Linhas 62 a 64

```python
        self.clima = None
        self.resumo = None
        self.resumos_email = {}               # conta -> resumo dos e-mails (IA)
```

Estado atual: clima, resumo e o dicionário de resumos de e-mail por conta. Começam vazios.

### Linha 66

```python
        self.agenda = Agenda()
```

Cria a agenda de tarefas por tempo.

### Linha 67

```python
        h = cfg["horarios"]
```

Atalho para os horários.

### Linha 68

```python
        self.agenda.adicionar(Diario("bom_dia", h["inicio_dia"], self.bom_dia))
```

Tarefa diária no horário de início do dia: chama `bom_dia`. Repare que a função é passada sem parênteses (`self.bom_dia`): passamos a função em si, para ser chamada depois.

### Linha 69

```python
        self.agenda.adicionar(Diario("fim_do_dia", h["fim_dia"], self.fim_do_dia))
```

Tarefa diária no fim do dia: chama `fim_do_dia`.

### Linha 70

```python
        self.agenda.adicionar(Intervalo("clima", 30 * 60, self.atualizar_clima))
```

A cada 30 min atualiza o clima.

### Linha 71

```python
        self.agenda.adicionar(Intervalo("fontes", 30, self.conferir_fontes))
```

A cada 30 s confere quais fontes chegaram na hora de ser conferidas.

### Linha 72

```python
        self.agenda.adicionar(Intervalo("pendentes", 5 * 60, self.notificador.reenviar_pendentes))
```

A cada 5 min tenta reenviar notificações que falharam.

### Linha 74

```python
    # ---------- itens tirados do resumo ----------
```

Comentário que separa a parte dos itens que o usuário tirou do resumo.

### Linhas 75 a 80

```python
    @staticmethod
    def _ler_limpos():
        try:
            return set(json.loads((DATA / "limpos.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return set()
```

`@staticmethod` indica um método que não usa `self`. Lê o arquivo `data/limpos.json` com as chaves dos itens apagados; se não existir ou estiver corrompido, começa com um conjunto vazio.

### Linhas 82 a 83

```python
    def _salvar_limpos(self):
        (DATA / "limpos.json").write_text(json.dumps(sorted(self.limpos)[-3000:]), encoding="utf-8")
```

Grava as chaves apagadas no arquivo, ordenadas, guardando só as últimas 3000.

### Linha 85

```python
    def limpar(self, chaves=None):
```

Tira itens do resumo: todos (sem argumento) ou só as chaves passadas.

### Linha 86

```python
        """Tira itens do resumo (todos, ou só as chaves passadas). Novidades continuam chegando."""
```

Docstring: novidades continuam chegando depois de limpar.

### Linhas 87 a 88

```python
        if not self.resumo:
            return
```

Se ainda não há resumo, não faz nada.

### Linha 89

```python
        chaves = set(chaves) if chaves else {i.chave() for i in self.resumo.itens}
```

Se vieram chaves, usa elas; senão, pega as chaves de todos os itens do resumo atual.

### Linha 90

```python
        self.limpos |= chaves
```

`|=` faz a união dos conjuntos: acrescenta as chaves novas às já apagadas.

### Linha 91

```python
        self._salvar_limpos()
```

Salva no arquivo, para continuar valendo se o programa reabrir.

### Linha 92

```python
        self.resumo.itens = [i for i in self.resumo.itens if i.chave() not in self.limpos]
```

Remove os itens apagados do resumo atual.

### Linha 93

```python
        self.emitir("resumo", resumo=self.resumo, cores=self.cores)
```

Avisa a tela para redesenhar o resumo.

### Linhas 95 a 96

```python
    def emitir(self, tipo, **dados):
        self.eventos.put((tipo, dados))
```

`emitir` coloca um evento na fila para a tela. `**dados` junta os argumentos nomeados num dicionário, ex.: `emitir("erro", texto="x")` vira `("erro", {"texto": "x"})`.

### Linha 98

```python
    def avisar(self, titulo, texto, cor="#5ab0ff", **kw):
```

Envia uma notificação para o Discord e o celular.

### Linha 99

```python
        """Notifica no Discord e no celular sem travar o motor."""
```

Docstring: sem travar o motor.

### Linhas 100 a 102

```python
        if self.notificador.ativo():
            threading.Thread(target=self.notificador.enviar, args=(titulo, texto, cor),
                             kwargs=kw, daemon=True).start()
```

Se algum canal estiver configurado, cria uma thread só para o envio (a rede pode demorar). `target` é a função, `args` os argumentos posicionais e `kwargs` os nomeados. `start()` começa a thread.

### Linha 104

```python
    # ---------- fontes ----------
```

Comentário da parte das fontes.

### Linha 105

```python
    def atualizar_fonte(self, fonte, forcar=False):
```

Busca uma fonte. Devolve `True` se algo mudou.

### Linha 106

```python
        """Busca uma fonte. Sem 'forcar', pergunta antes se há novidade. Devolve True se mudou algo."""
```

Docstring.

### Linha 107

```python
        c = fonte.conector
```

Atalho para o conector.

### Linhas 108 a 110

```python
        try:
            if not forcar and fonte.itens is not None and hasattr(c, "tem_novidade") and not c.tem_novidade():
                return False
```

Sem `forcar`, se a fonte já buscou antes e o conector sabe responder se há novidade (`hasattr` confere se o método existe), pergunta primeiro. Se não houver novidade, não busca e devolve `False`. É isso que economiza requisições.

### Linha 111

```python
            fonte.itens, fonte.erro = c.coletar(), None
```

Busca os itens e limpa o erro.

### Linhas 112 a 115

```python
        except (net.ApiError, ConfigError) as exc:
            fonte.erro = f"{c.nome}: {exc}"
            log.warning("fonte com erro: %s", fonte.erro)
            return True
```

Erro esperado: guarda a mensagem, registra no log e devolve `True` (o erro é uma mudança que deve aparecer na tela).

### Linhas 116 a 119

```python
        except Exception as exc:           # nunca deixa uma fonte derrubar o resto
            log.exception("erro inesperado em %s", c.nome)
            fonte.erro = f"{c.nome}: erro inesperado ({exc})"
            return True
```

Erro inesperado: mesmo tratamento, com o rastro completo no log.

### Linhas 120 a 121

```python
        if c.tipo == "gmail" and c.opcoes.get("resumo_ia", True):
            self.resumir_emails(c)
```

Se a fonte é Gmail e o resumo com IA não foi desligado, dispara o resumo dos e-mails.

### Linha 122

```python
        return True
```

Devolve `True` porque a fonte foi atualizada.

### Linha 124

```python
    def montar_resumo(self, avisar_urgentes=True):
```

Monta o resumo com o que as fontes já têm, sem buscar nada.

### Linha 125

```python
        """Junta o que cada fonte já tem (sem buscar nada) e manda para a tela."""
```

Docstring.

### Linha 126

```python
        itens = [i for f in self.fontes for i in (f.itens or []) if i.chave() not in self.limpos]
```

Junta os itens de todas as fontes (comprehension com dois `for`) tirando os que o usuário apagou. `f.itens or []` cobre a fonte que ainda não buscou.

### Linha 127

```python
        erros = self.erros_config + [f.erro for f in self.fontes if f.erro]
```

Junta os erros de configuração com os erros de cada fonte.

### Linha 128

```python
        self.resumo = digest.Digest(gerado_em=datetime.now(), itens=digest.ordenar(itens), clima=self.clima, erros=erros)
```

Cria o `Digest` com os itens ordenados.

### Linha 129

```python
        digest.salvar(self.resumo)
```

Salva o JSON do dia.

### Linha 130

```python
        self.emitir("resumo", resumo=self.resumo, cores=self.cores)
```

Manda o resumo para a tela.

### Linhas 131 a 132

```python
        if avisar_urgentes:
            novos = self.vistos.novos(self.resumo.itens)
```

Se for para avisar urgentes, pega só os urgentes que ainda não foram avisados.

### Linha 133

```python
            if novos:   # um aviso só com todos os urgentes novos (evita limite do Discord)
```

Se houver novos, manda um aviso só com todos eles. O comentário explica: um aviso por item estouraria o limite de mensagens do Discord.

### Linhas 134 a 135

```python
                agora = datetime.now().astimezone()
                texto = "\n".join(digest.linha(i, agora) for i in novos[:8])
```

Monta o texto com até 8 linhas.

### Linha 136

```python
                self.avisar(f"‼️ {len(novos)} novidade(s) urgente(s)", texto, "#ff5050", tags=["warning"], prioridade=4)
```

Envia com cor vermelha, tag de alerta e prioridade 4 (alta no ntfy, faz o celular tocar).

### Linhas 137 a 138

```python
                for item in novos[:3]:
                    self.emitir("toast", titulo=item.empresa, texto=item.titulo, cor=self.cores.get(item.empresa))
```

Mostra na tela um aviso pequeno (toast) para os três primeiros, com a cor da empresa.

### Linha 139

```python
        return self.resumo
```

Devolve o resumo.

### Linha 141

```python
    def atualizar_resumo(self, avisar_urgentes=True, forcar=True):
```

Busca completa em todas as fontes.

### Linha 142

```python
        """Busca completa em todas as fontes (ao abrir, no botão Atualizar e no bom dia)."""
```

Docstring: usada ao abrir, no botão Atualizar e no bom dia.

### Linhas 143 a 145

```python
        for f in self.fontes:
            self.atualizar_fonte(f, forcar)
            f.proxima = time.time() + f.intervalo
```

Atualiza cada fonte (forçando, por padrão) e reagenda a próxima conferência dela.

### Linha 146

```python
        return self.montar_resumo(avisar_urgentes)
```

Monta o resumo e devolve.

### Linha 148

```python
    def conferir_fontes(self):
```

Chamada a cada 30 segundos pela agenda.

### Linha 149

```python
        """A cada 30 s: confere só as fontes cujo tempo chegou e só remonta se algo mudou."""
```

Docstring.

### Linha 150

```python
        agora, mudou = time.time(), False
```

Pega a hora atual e começa com "nada mudou".

### Linhas 151 a 154

```python
        for f in self.fontes:
            if agora >= f.proxima:
                f.proxima = agora + f.intervalo
                mudou |= self.atualizar_fonte(f)
```

Para cada fonte cuja hora chegou: reagenda e atualiza. `mudou |= ...` faz "ou" lógico acumulado: basta uma fonte mudar para `mudou` ficar `True`.

### Linhas 155 a 156

```python
        if mudou:
            self.montar_resumo()
```

Só remonta o resumo se algo mudou.

### Linha 158

```python
    def resumir_emails(self, conector):
```

Resume os e-mails de uma conta com IA.

### Linha 159

```python
        """Resumo com IA dos e-mails de uma conta, em segundo plano (a chamada demora alguns segundos)."""
```

Docstring: roda em segundo plano porque a chamada ao Claude leva alguns segundos.

### Linha 160

```python
        conta = conector.email or conector.empresa
```

Identifica a conta pelo e-mail (ou pelo nome da empresa, se o e-mail ainda não for conhecido).

### Linha 161

```python
        mensagens = list(conector.mensagens)
```

Copia a lista de mensagens, para a thread trabalhar numa cópia que não muda no meio.

### Linha 163

```python
        def trabalho():
```

Função interna (definida dentro de outra) que a thread vai executar. Ela enxerga as variáveis de fora (`conta`, `mensagens`), o que se chama closure.

### Linhas 164 a 165

```python
            r = resumo_email.resumir(conta, mensagens, os.getenv("ANTHROPIC_API_KEY", "").strip(),
                                     self.cfg["ia"]["modelo"])
```

Chama o resumo com a conta, as mensagens, a chave do Claude lida do ambiente e o modelo configurado.

### Linha 166

```python
            r["empresa"] = conector.empresa
```

Marca de qual empresa é o resumo.

### Linha 167

```python
            self.resumos_email[conta] = r
```

Guarda o resumo dessa conta.

### Linha 168

```python
            self.emitir("emails", resumos=dict(self.resumos_email))
```

Manda para a tela uma cópia de todos os resumos (`dict(...)` copia, para a tela não ler o dicionário enquanto ele muda).

### Linha 169

```python
        threading.Thread(target=trabalho, daemon=True).start()
```

Começa a thread.

### Linha 171

```python
    # ---------- tarefas ----------
```

Comentário da parte das tarefas.

### Linhas 172 a 175

```python
    def atualizar_clima(self):
        try:
            self.clima = weather.buscar(self.cfg["clima"], self.cfg["usuario"]["fuso"])
            self.emitir("clima", clima=self.clima)
```

Busca o clima e manda para a tela.

### Linhas 176 a 177

```python
        except net.ApiError as exc:
            self.emitir("erro", texto=str(exc))
```

Se falhar, manda o erro para a tela em vez de quebrar.

### Linha 179

```python
    def bom_dia(self):
```

Ação das 07:00.

### Linha 180

```python
        self.atualizar_clima()
```

Atualiza o clima.

### Linha 181

```python
        r = self.atualizar_resumo(avisar_urgentes=False)
```

Faz a busca completa sem avisar urgentes (o resumo inteiro já será enviado).

### Linha 182

```python
        self.vistos.novos(r.itens)       # o que já está no resumo não precisa de aviso separado
```

Marca todos os itens como vistos, para não gerar avisos separados depois.

### Linha 183

```python
        titulo, texto, campos = digest.texto_resumo(r, self.nome)
```

Monta o texto do resumo.

### Linha 184

```python
        self.avisar(titulo, texto, "#ffcc4d", campos=campos, tags=["sunny"])
```

Envia em amarelo, com os campos por empresa e a tag de sol.

### Linha 185

```python
        self.emitir("bom_dia", resumo=r)
```

Avisa a tela para mostrar a animação de bom dia.

### Linha 187

```python
    def fim_do_dia(self):
```

Ação das 18:00.

### Linha 188

```python
        r = self.resumo or self.atualizar_resumo(avisar_urgentes=False)
```

Usa o resumo atual ou, se ainda não existir, busca.

### Linhas 189 a 190

```python
        titulo, texto = digest.texto_fim(r, self.nome)
        self.avisar(titulo, texto, "#6b5bd6", tags=["crescent_moon"])
```

Monta e envia o texto de fim do expediente em roxo, com a tag de lua.

### Linha 191

```python
        self.emitir("fim_do_dia")
```

Avisa a tela para mostrar a animação de fim do dia.

### Linha 193

```python
    # ---------- comandos vindos da tela ----------
```

Comentário da parte dos comandos da tela.

### Linha 194

```python
    def _comando(self, tipo, dados):
```

Executa um comando que veio da tela.

### Linhas 195 a 196

```python
        if tipo == "limpar":
            self.limpar(dados.get("chaves"))
```

Comando "limpar": tira itens do resumo (todos, ou só os que vieram em `chaves`).

### Linhas 197 a 199

```python
        elif tipo == "atualizar":
            self.atualizar_clima()
            self.atualizar_resumo()
```

Comando "atualizar": clima e busca completa.

### Linhas 200 a 201

```python
        elif tipo == "demo":
            self._demo(dados["acao"])
```

Comando "demo": atalhos da apresentação.

### Linha 203

```python
    def _demo(self, acao):
```

Atalhos da demonstração.

### Linha 204

```python
        """Atalhos da apresentação: disparam os mesmos caminhos do uso real."""
```

Docstring: os atalhos usam os mesmos caminhos do uso real (não são telas falsas).

### Linhas 205 a 208

```python
        if acao == "bom_dia":
            self.bom_dia()
        elif acao == "fim_do_dia":
            self.fim_do_dia()
```

Cada ação chama a função correspondente: F1 dispara o bom dia e F2 o fim do dia, pelos mesmos métodos que os horários usam.

### Linhas 210 a 212

```python
    def encerrar(self):
        """Para o motor (usado ao salvar novas configurações)."""
        self.parar.set()
```

Para o motor ligando o sinal de parada. Usado quando o usuário salva novas configurações e o motor é recriado.

### Linha 214

```python
    # ---------- laço principal ----------
```

Comentário do laço principal.

### Linha 215

```python
    def run(self):
```

`run` é o método que a thread executa quando chamamos `start()`.

### Linha 216

```python
        anterior = digest.carregar_hoje()          # mostra na hora o último resumo de hoje
```

Lê o resumo salvo hoje.

### Linhas 217 a 220

```python
        if anterior:
            anterior.itens = [i for i in anterior.itens if i.chave() not in self.limpos]
            self.resumo = anterior
            self.emitir("resumo", resumo=anterior, cores=self.cores)
```

Se existir, tira os itens apagados e manda para a tela na hora (a tela não fica vazia enquanto a busca acontece).

### Linha 221

```python
        self.atualizar_clima()
```

Busca o clima.

### Linha 222

```python
        self.atualizar_resumo(avisar_urgentes=False)   # a única busca completa (ao abrir)
```

A única busca completa automática, feita ao abrir.

### Linha 223

```python
        while not self.parar.is_set():
```

Laço que roda até o sinal de parada ser ligado.

### Linha 224

```python
            self.agenda.tick(datetime.now().astimezone())
```

Roda as tarefas da agenda que estiverem na hora.

### Linhas 225 a 228

```python
            try:
                tipo, dados = self.comandos.get(timeout=0.5)
            except queue.Empty:
                continue
```

Espera um comando da tela por até meio segundo. Se não chegar nenhum (`queue.Empty`), volta ao começo do laço. Esse tempo curto faz o laço conferir a agenda duas vezes por segundo.

### Linhas 229 a 233

```python
            try:
                self._comando(tipo, dados)
            except Exception as exc:
                log.exception("comando %s falhou", tipo)
                self.emitir("erro", texto=f"erro inesperado: {exc}")
```

Executa o comando. Qualquer erro inesperado é registrado no log e mostrado na tela, e o motor continua rodando.
