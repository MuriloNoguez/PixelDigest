# `pixeldigest/ui/settings.py`

[Voltar ao índice](README.md) · [Ver o arquivo](../../pixeldigest/ui/settings.py)

A tela de Configurações. Tudo o que o programa precisa (local do clima, horários, notificações, empresas e chaves de API) é configurado aqui, sem editar arquivo nenhum.

### Linhas 1 a 11

```python
"""Tela de Configurações: tudo o que o programa precisa, sem editar arquivo nenhum.

Abas: Início, Clima, Horários, Notificações, Empresas e Chaves de API.

A tela trabalha numa CÓPIA da configuração (self.cfg) e das chaves (self.chaves).
Nada é gravado até clicar em "Salvar e aplicar": aí config.salvar() escreve o
config.yaml (sem segredos) e o .env (com as chaves), e o app reinicia o Motor.

Botões que usam a internet (buscar endereço, conectar, testar, login) rodam em
segundo plano; o resultado volta por uma fila e aparece embaixo do botão.
"""
```

Docstring: lista as abas e explica que a tela trabalha numa cópia da configuração; nada é gravado até clicar em "Salvar e aplicar". Os botões que usam a internet rodam em segundo plano e o resultado volta por uma fila.

### Linha 12

```python
import copy
```

Importa `copy` (cópia profunda das opções de um serviço para o teste).

### Linha 13

```python
import json
```

Importa `json` (usado para tirar uma "foto" do estado e saber se algo mudou).

### Linha 14

```python
import os
```

Importa `os` (ler e gravar variáveis de ambiente).

### Linha 15

```python
import queue
```

Importa `queue` (fila de resultados dos botões).

### Linha 16

```python
import shutil
```

Importa `shutil` (copiar o arquivo de credenciais do Google).

### Linha 17

```python
import sys
```

Importa `sys` (saber se é Windows).

### Linha 18

```python
import threading
```

Importa `threading` (botões em segundo plano).

### Linha 19

```python
import webbrowser
```

Importa `webbrowser`, que abre um site no navegador padrão.

### Linha 21

```python
import pygame
```

Importa o pygame.

### Linha 23

```python
from .. import assistente, config, net
```

Importa as funções dos botões, a configuração e a rede.

### Linha 24

```python
from ..config import nome_segredo
```

Importa a função que monta o nome das variáveis secretas.

### Linha 25

```python
from ..connectors import weather
```

Importa o clima (botão "Ver o clima agora").

### Linha 26

```python
from . import font
```

Importa as fontes.

### Linha 27

```python
from .widgets import AMARELO, BRANCO, CINZA, PALETA, VERDE, VERMELHO, Form
```

Importa as cores, a paleta e o `Form` dos widgets.

### Linha 29

```python
ABAS = ["Início", "Clima", "Horários", "Notificações", "Empresas", "Chaves de API"]
```

Nomes das abas.

### Linhas 30 a 32

```python
FUSOS = [("America/Sao_Paulo", "Brasília"), ("America/Manaus", "Manaus"), ("America/Cuiaba", "Cuiabá"),
         ("America/Fortaleza", "Fortaleza"), ("America/Recife", "Recife"), ("America/Bahia", "Salvador"),
         ("America/Belem", "Belém"), ("America/Rio_Branco", "Rio Branco"), ("America/Noronha", "Noronha")]
```

Fusos do Brasil oferecidos: nome IANA e nome mostrado.

### Linha 33

```python
SERVICOS = [("slack", "Slack"), ("clickup", "ClickUp"), ("gmail", "Gmail + Agenda")]
```

Serviços que uma empresa pode ligar: Slack, ClickUp e Gmail (com a Google Agenda).

### Linha 34

```python
GLOBAIS = ["DISCORD_WEBHOOK_URL", "NTFY_TOPIC", "NTFY_SERVER", "NTFY_TOKEN", "ANTHROPIC_API_KEY"]
```

Variáveis globais do `.env` (não pertencem a uma empresa específica): Discord, ntfy e a chave do Claude.

### Linha 35

```python
LARGURA = 900          # largura útil do conteúdo
```

Largura útil do conteúdo.

### Linha 38

```python
def servico_novo(tipo, empresa):
```

Opções iniciais de um serviço recém-ligado.

### Linha 39

```python
    """Opções iniciais de um serviço recém-ligado. Segredos apontam para uma variável do .env."""
```

Docstring: os segredos apontam para o nome de uma variável do `.env`.

### Linha 40

```python
    base = {"tipo": tipo}
```

Começa só com o tipo.

### Linhas 41 a 42

```python
    if tipo == "slack":
        base.update(token_env=nome_segredo(empresa, "slack", "token"), meu_id="", canais=[], incluir_dms=False)
```

Slack: nome da variável do token, id, canais e DMs desligadas.

### Linhas 43 a 44

```python
    elif tipo == "clickup":
        base.update(token_env=nome_segredo(empresa, "clickup", "token"), equipe_id="")
```

ClickUp: variável do token e workspace.

### Linhas 45 a 46

```python
    elif tipo == "gmail":
        base.update(credenciais="", conta=nome_segredo(empresa).lower()[3:], agenda=True, resumo_ia=True)
```

Gmail: arquivo de credenciais, nome da conta (o nome da variável sem o "pd_" do começo, em minúsculas), agenda e resumo com IA ligados.

### Linha 47

```python
    return base
```

Devolve.

### Linha 50

```python
class TelaConfig:
```

Classe da tela de Configurações.

### Linha 51

```python
    def __init__(self, app, primeira_vez=False, orientacao="horizontal"):
```

Construtor.

### Linhas 52 a 53

```python
        self.app = app
        self.primeira_vez = primeira_vez
```

Guarda o app e se é a primeira vez.

### Linhas 54 a 56

```python
        # as Configurações têm a própria tela: 1280x720 (abas na lateral) ou 960x1280 (abas em cima)
        self.vertical = orientacao == "vertical"
        self.superficie = pygame.Surface((960, 1280) if self.vertical else (1280, 720))
```

As Configurações têm a própria superfície: 1280x720 com abas na lateral, ou 960x1280 com abas em cima na vertical. O app amplia essa superfície para a janela.

### Linha 57

```python
        self.form = Form(self.superficie)
```

Cria o formulário que desenha nessa superfície.

### Linha 58

```python
        self.cfg = config.carregar_bruto()
```

Carrega a configuração bruta (é a cópia que a tela edita).

### Linha 59

```python
        self.chaves = {n: os.getenv(n, "") for n in GLOBAIS}
```

Lê as chaves globais do ambiente.

### Linhas 60 a 63

```python
        for emp in self.cfg["empresas"]:
            for con in emp["conectores"]:
                if con.get("token_env"):
                    self.chaves[con["token_env"]] = os.getenv(con["token_env"], "")
```

Lê também os tokens de cada serviço que tem `token_env`.

### Linha 64

```python
        self.chaves["NTFY_SERVER"] = self.chaves["NTFY_SERVER"] or "https://ntfy.sh"
```

Servidor do ntfy padrão.

### Linha 65

```python
        self._migrar()
```

Converte configurações antigas (ver `_migrar`).

### Linha 66

```python
        self.iniciar_windows = assistente.inicia_com_windows()
```

Lê se o início com o Windows está ligado.

### Linha 67

```python
        self.original = None           # foto tirada depois do 1º quadro (os campos completam padrões)
```

Foto do estado original, tirada depois do primeiro quadro (o comentário explica: os campos completam valores padrão no primeiro desenho).

### Linha 68

```python
        self.aba = 0
```

Aba atual.

### Linha 69

```python
        self.mensagens = {}            # id do botão -> (texto, cor)
```

Mensagens de resultado por botão.

### Linha 70

```python
        self.dados = {}                # resultados guardados (canais do Slack, workspaces, endereços...)
```

Resultados guardados (canais do Slack, workspaces, endereços...).

### Linha 71

```python
        self.fila = queue.Queue()
```

Fila de resultados dos botões.

### Linha 72

```python
        self.busca = ""
```

Texto da busca de endereço.

### Linha 73

```python
        self.confirmar_remover = None
```

Empresa aguardando confirmação para remover.

### Linha 74

```python
        self.aberta = True
```

Se a tela está aberta.

### Linha 75

```python
        self.erro_salvar = ""
```

Erro ao salvar.

### Linha 77

```python
    # ---------- utilidades ----------
```

Comentário: utilidades.

### Linha 78

```python
    def _migrar(self):
```

Converte configurações antigas.

### Linhas 79 a 82

```python
        """Configs antigas guardavam campos comuns (ID, arquivo) no .env.

        A tela edita esses campos direto no config.yaml; só tokens continuam no .env.
        """
```

Docstring: antes, campos comuns (ids e o arquivo de credenciais) ficavam no `.env`; agora só os tokens ficam lá.

### Linhas 83 a 87

```python
        for emp in self.cfg["empresas"]:
            for con in emp["conectores"]:
                for campo in ("meu_id", "equipe_id", "credenciais"):
                    if f"{campo}_env" in con:
                        con[campo] = os.getenv(con.pop(f"{campo}_env"), "")
```

Para cada campo antigo terminado em `_env`, lê o valor do ambiente, guarda direto no campo e remove a chave antiga (`pop`).

### Linhas 89 a 90

```python
    def _foto(self):
        return json.dumps([self.cfg, self.chaves, self.iniciar_windows], sort_keys=True, default=str)
```

Foto do estado: transforma configuração, chaves e início com o Windows num texto JSON ordenado. Comparar textos é um jeito simples de saber se algo mudou.

### Linhas 92 a 93

```python
    def mudou(self):
        return self.original is not None and self._foto() != self.original
```

Mudou se a foto atual é diferente da original.

### Linha 95

```python
    def rodar(self, id_, funcao, *args, depois=None, aguarde="aguarde..."):
```

Roda uma função em segundo plano.

### Linha 96

```python
        """Roda funcao(*args) em segundo plano e mostra o resultado embaixo do botão."""
```

Docstring.

### Linha 97

```python
        self.mensagens[id_] = (aguarde, AMARELO)
```

Mostra "aguarde..." embaixo do botão.

### Linha 99

```python
        def trabalho():
```

Função que a thread executa.

### Linhas 100 a 101

```python
            try:
                self.fila.put((id_, True, funcao(*args), depois))
```

Chama a função e põe o resultado na fila com sucesso. `depois` é uma função opcional para tratar o resultado.

### Linhas 102 a 103

```python
            except (net.ApiError, config.ConfigError, ValueError) as exc:
                self.fila.put((id_, False, str(exc), None))
```

Erros esperados: põe a mensagem com falha.

### Linhas 104 a 105

```python
            except Exception as exc:  # erro inesperado: mostra em vez de quebrar
                self.fila.put((id_, False, f"erro: {exc}", None))
```

Erro inesperado: mostra em vez de quebrar a tela.

### Linha 106

```python
        threading.Thread(target=trabalho, daemon=True).start()
```

Começa a thread.

### Linha 108

```python
    def _resultados(self):
```

Lê os resultados que chegaram.

### Linhas 109 a 113

```python
        while True:
            try:
                id_, ok, resultado, depois = self.fila.get_nowait()
            except queue.Empty:
                return
```

Tira da fila sem esperar (`get_nowait`); quando a fila está vazia, termina.

### Linhas 114 a 116

```python
            if ok and depois:
                texto = depois(resultado)
                self.mensagens[id_] = (texto or "pronto!", VERDE)
```

Sucesso com `depois`: chama e mostra o texto que ela devolver (ou "pronto!") em verde.

### Linhas 117 a 118

```python
            elif ok:
                self.mensagens[id_] = (str(resultado), VERDE)
```

Sucesso sem `depois`: mostra o resultado em verde.

### Linhas 119 a 120

```python
            else:
                self.mensagens[id_] = (resultado, VERMELHO)
```

Falha: mostra em vermelho.

### Linhas 122 a 126

```python
    def _aplicar_chaves_no_ambiente(self):
        """Antes de testar, deixa as chaves digitadas visíveis para os conectores (sem gravar)."""
        for nome, valor in self.chaves.items():
            if valor:
                os.environ[nome] = valor.strip()
```

Antes de testar, coloca as chaves digitadas no ambiente (sem gravar no arquivo), para os conectores enxergarem.

### Linhas 128 a 130

```python
    def _cfg_pronto(self):
        self._aplicar_chaves_no_ambiente()
        return config.preparar(self.cfg)
```

Prepara uma configuração válida com as chaves digitadas, para os testes.

### Linha 132

```python
    # ---------- eventos ----------
```

Comentário: eventos.

### Linhas 133 a 136

```python
    def evento(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE and not self.form.foco:
            self.fechar()
            return
```

Esc sem campo em foco fecha a tela.

### Linha 137

```python
        self.form.evento(ev)
```

Os outros eventos vão para o formulário.

### Linhas 139 a 140

```python
    def fechar(self):
        self.aberta = False
```

Fecha.

### Linha 142

```python
    def salvar(self):
```

Salva.

### Linhas 143 a 147

```python
        try:
            config.preparar(self.cfg)          # valida antes de gravar
        except config.ConfigError as exc:
            self.erro_salvar = str(exc)
            return
```

Valida antes de gravar; se houver erro, mostra e não salva.

### Linha 148

```python
        config.salvar(self.cfg, self.chaves)
```

Grava o YAML e o `.env`.

### Linha 149

```python
        assistente.definir_inicio_com_windows(self.iniciar_windows)
```

Liga ou desliga o início com o Windows.

### Linhas 150 a 152

```python
        self.original = self._foto()
        self.erro_salvar = ""
        self.aberta = False
```

Atualiza a foto, limpa o erro e fecha.

### Linha 153

```python
        self.app.recarregar()
```

Pede ao app para recarregar tudo com a configuração nova.

### Linha 155

```python
    # ---------- desenho ----------
```

Comentário: desenho.

### Linha 156

```python
    def desenhar(self, fundo):
```

Desenha a tela inteira.

### Linha 157

```python
        """Desenha tudo na própria superfície; o app ajusta ela ao tamanho da janela."""
```

Docstring.

### Linha 158

```python
        self._resultados()
```

Processa os resultados dos botões.

### Linhas 159 a 160

```python
        tela = self.superficie
        largura, altura = tela.get_size()
```

Superfície e tamanho.

### Linha 161

```python
        pygame.transform.scale(fundo, (largura, altura), tela)      # o cenário aparece atrás
```

Copia o cenário ampliado para o fundo.

### Linhas 162 a 165

```python
        if not hasattr(self, "_escuro"):          # criado uma vez só (economiza memória)
            self._escuro = pygame.Surface(tela.get_size(), pygame.SRCALPHA)
            self._escuro.fill((6, 8, 16, 215))
        tela.blit(self._escuro, (0, 0))
```

Escurece o fundo com uma camada criada uma vez só.

### Linhas 166 a 170

```python
        # cabeçalho: mesma barra do topo da tela principal
        topo = pygame.Surface((tela.get_width(), 76), pygame.SRCALPHA)
        topo.fill((10, 12, 22, 235))
        tela.blit(topo, (0, 0))
        pygame.draw.line(tela, (60, 70, 100), (0, 76), (tela.get_width(), 76), 2)
```

Barra do topo.

### Linha 171

```python
        tela.blit(font.render("CONFIGURAÇÕES", 4, BRANCO, shadow=(0, 0, 0), familia="titulo"), (40, 20))
```

Título.

### Linhas 172 a 174

```python
        if not self.vertical:
            sub = "Tudo do PixelDigest se ajusta aqui. Nada é gravado até você clicar em Salvar."
            tela.blit(font.render(sub, 1, CINZA), (largura - font.largura(sub, 1) - 40, 30))
```

Na horizontal, um subtítulo à direita.

### Linhas 176 a 177

```python
        f = self.form
        f.comecar(pygame.Rect(0, 0, largura, altura))
```

Começa a parte das abas.

### Linhas 178 a 184

```python
        if self.vertical:
            # abas em duas linhas no topo
            for i, nome in enumerate(ABAS):
                if f.botao(f"aba{i}", 20 + (i % 4) * 232, 92 + (i // 4) * 48, 220, nome,
                           VERDE if i == self.aba else (110, 116, 140), h=40):
                    self.aba, f.rolagem, f.foco = i, 0, None
            area = pygame.Rect(20, 200, 930, altura - 200 - 110)
```

Vertical: abas em duas linhas de 4 no topo. Clicar troca a aba, zera a rolagem e tira o foco. A área de conteúdo fica embaixo.

### Linhas 185 a 192

```python
        else:
            # abas na lateral (fora da área com rolagem)
            for i, nome in enumerate(ABAS):
                if f.botao(f"aba{i}", 40, 96 + i * 50, 210, nome, VERDE if i == self.aba else (110, 116, 140), h=40):
                    self.aba, f.rolagem, f.foco = i, 0, None
            if self.mudou():
                f.paragrafo(40, 470, "Você tem alterações que ainda não foram salvas.", 210, AMARELO)
            area = pygame.Rect(280, 90, 960, 540)
```

Horizontal: abas na lateral esquerda, aviso de alterações não salvas e área de conteúdo à direita.

### Linha 193

```python
        f.terminar()
```

Termina a parte das abas.

### Linha 195

```python
        # conteúdo da aba, com rolagem
```

Comentário: conteúdo com rolagem.

### Linhas 196 a 197

```python
        f.comecar(area, rolar=True)
        x, y = area.x + 10, area.y + 6
```

Começa a área com rolagem e a posição inicial.

### Linhas 198 a 199

```python
        desenhar_aba = [self.aba_inicio, self.aba_clima, self.aba_horarios, self.aba_notificacoes,
                        self.aba_empresas, self.aba_chaves][self.aba]
```

Lista das funções de cada aba; escolhe a da aba atual pelo índice.

### Linhas 200 a 201

```python
        fim = desenhar_aba(x, y)
        f.terminar(fim - area.y + 20)
```

Desenha a aba e informa a altura do conteúdo para limitar a rolagem.

### Linhas 202 a 205

```python
        if f.altura > area.h:      # barrinha de rolagem
            prop = area.h / f.altura
            barra = pygame.Rect(area.right + 8, area.y + int(f.rolagem * prop), 6, int(area.h * prop))
            pygame.draw.rect(tela, (90, 100, 130), barra)
```

Se o conteúdo é maior que a área, desenha uma barra de rolagem proporcional.

### Linha 207

```python
        # rodapé
```

Comentário: rodapé.

### Linhas 208 a 209

```python
        f.comecar(pygame.Rect(0, 0, largura, altura))
        rodape = altura - 70
```

Começa o rodapé.

### Linhas 210 a 213

```python
        if f.botao("salvar", largura - 280, rodape, 240, "Salvar e aplicar", VERDE, h=44):
            self.salvar()
        if f.botao("cancelar", largura - 450, rodape, 160, "Cancelar", (160, 160, 180), h=44):
            self.fechar()
```

Botões Salvar e Cancelar.

### Linhas 214 a 220

```python
        texto_w = largura - 520
        if self.erro_salvar:
            f.paragrafo(40, rodape + 6, self.erro_salvar, texto_w, VERMELHO)
        elif self.vertical and self.mudou():
            f.paragrafo(40, rodape + 12, "Alterações ainda não salvas.", texto_w, AMARELO)
        else:
            f.paragrafo(40, rodape + 12, "Esc fecha. Ctrl+V cola. Tab vai para o próximo campo.", texto_w, CINZA)
```

Texto do rodapé: erro ao salvar, aviso de não salvo (na vertical) ou as dicas de teclado.

### Linhas 221 a 222

```python
        f.terminar()
        f.fim_do_quadro()
```

Termina o rodapé e o quadro.

### Linhas 223 a 224

```python
        if self.original is None:
            self.original = self._foto()
```

Tira a foto original no primeiro quadro.

### Linha 226

```python
    # ---------- abas ----------
```

Comentário: abas.

### Linha 227

```python
    def aba_inicio(self, x, y):
```

Aba Início.

### Linhas 228 a 234

```python
        f = self.form
        if self.primeira_vez:
            y = f.secao(x, y, "Bem-vindo ao PixelDigest!", LARGURA)
            y = f.paragrafo(x, y, "Vamos deixar tudo pronto em poucos passos. Siga as abas da esquerda de cima para baixo: "
                                  "Clima, Horários, Notificações, Empresas e Chaves de API. Cada aba tem um botão para testar. "
                                  "No fim, clique em Salvar e aplicar.", LARGURA, BRANCO) + 16
            y = f.paragrafo(x, y, "Só quer ver funcionando? Ligue o Modo demonstração abaixo e salve.", LARGURA, AMARELO) + 20
```

Na primeira vez, mostra boas-vindas e o passo a passo.

### Linhas 235 a 238

```python
        y = f.secao(x, y, "Você", LARGURA)
        f.texto(x, y, "Seu nome (aparece no bom dia)")
        self.cfg["usuario"]["nome"] = f.campo("nome", x, y + 22, 420, self.cfg["usuario"]["nome"], dica="ex.: Felipe")
        y += 80
```

Campo do nome.

### Linhas 239 a 240

```python
        self.cfg["demo"] = f.alternar("demo", x, y, self.cfg["demo"], "Modo demonstração (empresas de exemplo, sem contas reais)")
        y += 40
```

Modo demonstração.

### Linhas 241 a 243

```python
        if sys.platform == "win32":
            self.iniciar_windows = f.alternar("win", x, y, self.iniciar_windows, "Abrir sozinho quando o Windows ligar")
            y += 40
```

No Windows, o interruptor de abrir com o Windows.

### Linha 244

```python
        y = self._tela(x, y)
```

Seção da tela (orientação e resolução).

### Linhas 245 a 247

```python
        y = f.secao(x, y + 10, "Fuso horário", LARGURA)
        y = f.paragrafo(x, y, "Ajustado sozinho quando você escolhe o local do clima. Mude aqui se precisar.", LARGURA)
        self.cfg["usuario"]["fuso"] = f.opcoes("fuso", x, y + 6, self.cfg["usuario"]["fuso"], FUSOS, 200, 4)
```

Fuso horário.

### Linha 248

```python
        return y + 6 + 42 * 3
```

Devolve o y final.

### Linha 250

```python
    def _tela(self, x, y):
```

Seção Tela.

### Linha 251

```python
        """Orientação, resolução e tela cheia (o layout se ajusta como uma media query)."""
```

Docstring.

### Linha 252

```python
        from .tela import ORIENTACOES, RESOLUCOES
```

Importa as opções de orientação e resolução.

### Linhas 253 a 256

```python
        f, t = self.form, self.cfg["tela"]
        y = f.secao(x, y + 10, "Tela", LARGURA)
        y = f.paragrafo(x, y, "Automática: o layout fica vertical quando a janela é mais alta que larga, e horizontal "
                              "no contrário. Dá para redimensionar a janela arrastando a borda.", LARGURA)
```

Atalhos, título e explicação.

### Linhas 257 a 258

```python
        t["orientacao"] = f.opcoes("orient", x, y + 6, t["orientacao"], ORIENTACOES, 200, 4)
        y += 56
```

Botões de orientação.

### Linhas 259 a 262

```python
        f.texto(x, y, "Tamanho da janela ao abrir")
        lista = RESOLUCOES["vertical" if t["orientacao"] == "vertical" else "horizontal"]
        if t["orientacao"] == "automatica":
            lista = RESOLUCOES["horizontal"] + RESOLUCOES["vertical"]
```

Resoluções conforme a orientação (na automática, todas).

### Linha 263

```python
        escolhas = [(r, r.replace("x", " x ")) for r in lista]
```

Texto mostrado com espaços em volta do "x".

### Linhas 264 a 265

```python
        if t["resolucao"] not in lista:
            t["resolucao"] = lista[1]
```

Se a resolução salva não está na lista, usa a segunda (a padrão de cada grupo).

### Linhas 266 a 267

```python
        t["resolucao"] = f.opcoes("resol", x, y + 26, t["resolucao"], escolhas, 200, 4)
        y += 26 + 42 * ((len(escolhas) + 3) // 4) + 8
```

Botões de resolução e cálculo da altura usada (linhas de 4).

### Linha 268

```python
        t["tela_cheia"] = f.alternar("cheia", x, y, t["tela_cheia"], "Tela cheia (ocupa o monitor inteiro)")
```

Tela cheia.

### Linha 269

```python
        return y + 40
```

Devolve.

### Linha 271

```python
    def aba_clima(self, x, y):
```

Aba Clima.

### Linhas 272 a 275

```python
        f = self.form
        y = f.secao(x, y, "Local do clima e tempo", LARGURA)
        y = f.paragrafo(x, y, "Digite um endereço, bairro ou cidade e clique em Buscar. Depois escolha o resultado certo.", LARGURA)
        self.busca = f.campo("busca", x, y + 8, 520, self.busca, dica="ex.: Av. Paulista 1000, São Paulo")
```

Título, explicação e campo de busca.

### Linhas 276 a 278

```python
        if f.botao("buscar", x + 532, y + 8, 120, "Buscar"):
            self.rodar("buscar", assistente.buscar_endereco, self.busca,
                       depois=lambda r: self.dados.__setitem__("enderecos", r) or f"{len(r)} resultado(s). Clique no certo:")
```

Botão Buscar: roda a busca de endereço e guarda os resultados. O truque `__setitem__(...) or texto` guarda e depois devolve o texto, numa `lambda` de uma linha (o `__setitem__` devolve `None`).

### Linhas 279 a 281

```python
        if f.botao("aqui", x + 664, y + 8, 236, "Minha localização"):
            self.rodar("buscar", assistente.minha_localizacao,
                       depois=lambda r: self.dados.__setitem__("enderecos", [r]) or "Achei pela internet. Confirme clicando:")
```

Botão Minha localização, pelo IP.

### Linha 282

```python
        y = f.status(x, y + 52, self.mensagens.get("buscar")) + 6
```

Mensagem do resultado.

### Linhas 283 a 287

```python
        for i, r in enumerate(self.dados.get("enderecos", [])):
            rotulo = font.cortar(r["local"], LARGURA - 30)
            if f.botao(f"end{i}", x, y, LARGURA, rotulo, (120, 200, 255)):
                self.escolher_local(r)
            y += 42
```

Cada resultado vira um botão; clicar escolhe o local.

### Linhas 288 a 292

```python
        y = f.secao(x, y + 14, "Escolhido", LARGURA)
        c = self.cfg["clima"]
        y = f.paragrafo(x, y, c.get("local") or "nenhum", LARGURA, BRANCO)
        if c.get("lat") is not None:
            y = f.paragrafo(x, y, f"coordenadas {c['lat']}, {c['lon']}  |  fuso {self.cfg['usuario']['fuso']}", LARGURA)
```

Mostra o local escolhido e as coordenadas.

### Linhas 293 a 297

```python
        if f.botao("climaagora", x, y + 10, 220, "Ver o clima agora"):
            def ver():
                k = weather.buscar(self.cfg["clima"], self.cfg["usuario"]["fuso"])
                return f"Agora em {k.cidade}: {k.temperatura:.0f}°, {k.descricao}, chuva {k.prob_chuva}%"
            self.rodar("climaagora", ver)
```

Botão "Ver o clima agora": busca e mostra temperatura, descrição e chance de chuva.

### Linha 298

```python
        return f.status(x, y + 56, self.mensagens.get("climaagora"))
```

Mensagem do resultado.

### Linha 300

```python
    def escolher_local(self, r):
```

Escolhe um local.

### Linhas 301 a 302

```python
        self.cfg["clima"] = {"local": r["local"], "cidade": r.get("cidade") or r["local"].split(",")[0],
                             "lat": r["lat"], "lon": r["lon"]}
```

Grava local, cidade e coordenadas.

### Linha 303

```python
        self.dados["enderecos"] = []
```

Limpa a lista de resultados.

### Linhas 304 a 306

```python
        if r.get("fuso"):
            self.cfg["usuario"]["fuso"] = r["fuso"]
            self.mensagens["buscar"] = ("Local escolhido!", VERDE)
```

Se o resultado trouxe o fuso, usa.

### Linhas 307 a 312

```python
        else:
            def ajustar(fuso):
                if fuso:
                    self.cfg["usuario"]["fuso"] = fuso
                return f"Local escolhido! Fuso: {fuso}"
            self.rodar("buscar", assistente.fuso_do_local, r["lat"], r["lon"], depois=ajustar)
```

Senão, pergunta o fuso ao Open-Meteo em segundo plano e aplica.

### Linha 314

```python
    def aba_horarios(self, x, y):
```

Aba Horários.

### Linhas 315 a 322

```python
        f = self.form
        h = self.cfg["horarios"]
        y = f.secao(x, y, "Animações e resumos do dia", LARGURA)
        f.texto(x, y + 10, "Bom dia (resumo da manhã)")
        h["inicio_dia"] = f.hora("ini", x + 420, y, h["inicio_dia"])
        f.texto(x, y + 60, "Fim do expediente")
        h["fim_dia"] = f.hora("fim", x + 420, y + 50, h["fim_dia"])
        return y + 110
```

Seletores de horário do bom dia e do fim do expediente. Devolve onde a aba termina, para a rolagem.

### Linha 324

```python
    def aba_notificacoes(self, x, y):
```

Aba Notificações.

### Linha 325

```python
        f, n, ch = self.form, self.cfg["notificacoes"], self.chaves
```

Atalhos.

### Linhas 326 a 330

```python
        y = f.secao(x, y, "Discord", LARGURA)
        n["discord"] = f.alternar("ndisc", x, y, n["discord"], "Mandar os avisos para um canal do Discord")
        y += 40
        if n["discord"]:
            y = self._discord(x, y)
```

Discord: interruptor e, se ligado, a seção do webhook.

### Linhas 331 a 333

```python
        y = f.secao(x, y + 10, "Celular (app ntfy, grátis)", LARGURA)
        n["celular"] = f.alternar("ncel", x, y, n["celular"], "Mandar os avisos para o celular")
        y += 40
```

Celular: interruptor.

### Linhas 334 a 337

```python
        if n["celular"]:
            topo = y
            y = f.paragrafo(x, y, "1. Instale o app ntfy (Play Store).  2. Toque em + e digite o tópico abaixo, "
                                  "ou leia o QR code com a câmera.  3. Clique em Testar.", 560)
```

Se ligado: passo a passo.

### Linhas 338 a 341

```python
            f.texto(x, y + 8, "Tópico (funciona como senha, não divulgue)")
            ch["NTFY_TOPIC"] = f.campo("topico", x, y + 30, 420, ch["NTFY_TOPIC"], dica="clique em Gerar")
            if f.botao("gertop", x + 430, y + 30, 120, "Gerar"):
                ch["NTFY_TOPIC"] = assistente.novo_topico()
```

Campo do tópico e botão Gerar.

### Linhas 342 a 344

```python
            if f.botao("testcel", x, y + 76, 220, "Testar celular"):
                self.rodar("testcel", assistente.testar_ntfy, ch["NTFY_SERVER"], ch["NTFY_TOPIC"], ch["NTFY_TOKEN"])
            y = f.status(x, y + 120, self.mensagens.get("testcel"))
```

Botão Testar celular.

### Linhas 345 a 347

```python
            if ch["NTFY_TOPIC"]:
                lado = f.qrcode(x + 640, topo, f"{ch['NTFY_SERVER'].rstrip('/')}/{ch['NTFY_TOPIC']}", 5) or 0
                y = max(y, topo + lado + 10)
```

QR code do endereço do tópico, para assinar com a câmera do celular.

### Linhas 348 a 352

```python
        y = f.secao(x, y + 10, "Avançado (opcional)", LARGURA)
        f.texto(x, y, "Servidor ntfy")
        ch["NTFY_SERVER"] = f.campo("ntfysrv", x, y + 22, 420, ch["NTFY_SERVER"])
        f.texto(x + 470, y, "Token do ntfy")
        ch["NTFY_TOKEN"] = f.campo("ntfytok", x + 470, y + 22, 420, ch["NTFY_TOKEN"], secreto=True, dica="vazio no ntfy.sh")
```

Avançado: servidor e token do ntfy.

### Linha 353

```python
        return y + 70
```

Devolve.

### Linha 355

```python
    def _discord(self, x, y):
```

Seção do Discord (usada em duas abas).

### Linhas 356 a 359

```python
        f = self.form
        y = f.paragrafo(x, y, "No Discord: editar canal > Integrações > Webhooks > Novo webhook > Copiar URL. Cole aqui:", LARGURA)
        self.chaves["DISCORD_WEBHOOK_URL"] = f.campo("webhook", x, y + 8, 760, self.chaves["DISCORD_WEBHOOK_URL"],
                                                    secreto=True, dica="https://discord.com/api/webhooks/...")
```

Passo a passo e campo secreto do webhook.

### Linhas 360 a 361

```python
        if f.botao("testdisc", x, y + 52, 220, "Testar Discord"):
            self.rodar("testdisc", assistente.testar_discord, self.chaves["DISCORD_WEBHOOK_URL"].strip())
```

Botão Testar Discord.

### Linha 362

```python
        return f.status(x, y + 96, self.mensagens.get("testdisc")) + 6
```

Mensagem.

### Linha 364

```python
    def aba_empresas(self, x, y):
```

Aba Empresas.

### Linhas 365 a 367

```python
        f = self.form
        y = f.paragrafo(x, y, "Adicione as empresas em que você trabalha e ligue os serviços que cada uma usa. "
                              "As chaves de cada serviço ficam na aba Chaves de API.", LARGURA) + 10
```

Explicação.

### Linha 368

```python
        for i, emp in enumerate(list(self.cfg["empresas"])):
```

Para cada empresa (em cópia da lista, porque ela pode ser removida no meio).

### Linhas 369 a 370

```python
            topo = y
            pygame.draw.rect(f.tela, config.cor_rgb(emp.get("cor", "#5ab0ff")), f.r(x - 10, topo, 4, 10))
```

Faixa colorida à esquerda.

### Linhas 371 a 373

```python
            f.texto(x, y, "Nome da empresa")
            novo_nome = f.campo(f"emp{i}nome", x, y + 22, 420, emp["nome"], dica="ex.: Minha Empresa")
            emp["nome"] = novo_nome
```

Nome da empresa.

### Linhas 374 a 375

```python
            f.texto(x + 470, y, "Cor")
            emp["cor"] = f.cores(f"emp{i}cor", x + 470, y + 24, emp.get("cor", PALETA[0]))
```

Cor.

### Linhas 376 a 379

```python
            y += 72
            emp["ativa"] = f.alternar(f"emp{i}ativa", x, y, emp.get("ativa", True),
                                      "Empresa ativa" if emp.get("ativa", True) else "Desligada: nada desta empresa é buscado")
            y += 40
```

Interruptor de empresa ativa.

### Linhas 380 a 381

```python
            f.texto(x, y, "Serviços que essa empresa usa:")
            y += 24
```

Título dos serviços.

### Linha 382

```python
            ligados = {c["tipo"] for c in emp["conectores"]}
```

Tipos já ligados.

### Linhas 383 a 388

```python
            for j, (tipo, rotulo) in enumerate(SERVICOS):
                marcado, _ = f.chip(f"emp{i}{tipo}", x + (j % 3) * 300, y + (j // 3) * 38, rotulo, tipo in ligados)
                if marcado and tipo not in ligados:
                    emp["conectores"].append(servico_novo(tipo, emp["nome"] or f"empresa{i}"))
                elif not marcado and tipo in ligados:
                    emp["conectores"] = [c for c in emp["conectores"] if c["tipo"] != tipo]
```

Um chip por serviço. Marcar acrescenta um serviço novo com as opções iniciais; desmarcar remove.

### Linha 389

```python
            y += 38 * ((len(SERVICOS) + 2) // 3) + 8
```

Altura usada pelos chips.

### Linhas 390 a 396

```python
            rotulo = "Clique de novo para confirmar" if self.confirmar_remover == i else "Remover empresa"
            if f.botao(f"emp{i}rem", x, y, 300, rotulo, VERMELHO):
                if self.confirmar_remover == i:
                    self.cfg["empresas"].pop(i)
                    self.confirmar_remover = None
                    return y
                self.confirmar_remover = i
```

Remover empresa com confirmação: o primeiro clique troca o texto, o segundo remove.

### Linha 397

```python
            pygame.draw.rect(f.tela, config.cor_rgb(emp.get("cor", "#5ab0ff")), f.r(x - 10, topo, 4, y + 34 - topo))
```

Faixa colorida com a altura total do bloco.

### Linha 398

```python
            y += 60
```

Espaço entre empresas.

### Linhas 399 a 402

```python
        if f.botao("addemp", x, y, 300, "+ Adicionar empresa", VERDE, h=40):
            n = len(self.cfg["empresas"])
            self.cfg["empresas"].append({"nome": "", "cor": PALETA[n % len(PALETA)], "conectores": []})
            self.mensagens.pop("addemp", None)
```

Adicionar empresa com a próxima cor da paleta.

### Linha 403

```python
        return y + 50
```

Devolve.

### Linha 405

```python
    def aba_chaves(self, x, y):
```

Aba Chaves de API.

### Linhas 406 a 408

```python
        f = self.form
        y = f.paragrafo(x, y, "Todas as chaves de API ficam aqui. Elas são gravadas só no arquivo .env do seu "
                              "computador (nunca no GitHub). Use os botões Conectar e Testar para conferir.", LARGURA) + 8
```

Explicação: as chaves ficam só no `.env` do computador.

### Linhas 409 a 410

```python
        y = f.secao(x, y, "Discord", LARGURA)
        y = self._discord(x, y)
```

Discord.

### Linhas 411 a 416

```python
        y = f.secao(x, y + 6, "Celular (ntfy)", LARGURA)
        f.texto(x, y, "Tópico das notificações")
        self.chaves["NTFY_TOPIC"] = f.campo("topico2", x, y + 22, 420, self.chaves["NTFY_TOPIC"], dica="gere na aba Notificações")
        f.texto(x + 470, y, "Token do ntfy (opcional)")
        self.chaves["NTFY_TOKEN"] = f.campo("ntfytok2", x + 470, y + 22, 420, self.chaves["NTFY_TOKEN"], secreto=True)
        y += 76
```

ntfy: tópico e token.

### Linha 417

```python
        y = self._chaves_claude(x, y)
```

Claude.

### Linhas 418 a 419

```python
        if not self.cfg["empresas"]:
            return f.paragrafo(x, y + 10, "Nenhuma empresa ainda. Adicione na aba Empresas.", LARGURA, AMARELO)
```

Sem empresas, avisa.

### Linhas 420 a 424

```python
        for i, emp in enumerate(self.cfg["empresas"]):
            if not emp.get("ativa", True):
                y = f.secao(x, y + 10, f"{emp['nome']}: desligada", LARGURA)
                y = f.paragrafo(x, y, "Ligue a empresa na aba Empresas para configurar as chaves dela.", LARGURA) + 6
                continue
```

Empresa desligada: mostra só o aviso.

### Linhas 425 a 428

```python
            for con in emp["conectores"]:
                titulo = f"{emp['nome'] or 'Empresa sem nome'}: {dict(SERVICOS)[con['tipo']]}"
                y = f.secao(x, y + 10, titulo, LARGURA)
                y = getattr(self, f"_chaves_{con['tipo']}")(f"{i}{con['tipo']}", emp, con, x, y)
```

Para cada serviço, um título e a seção específica. `getattr(self, f"_chaves_{tipo}")` chama o método pelo nome montado (ex.: `_chaves_slack`).

### Linhas 429 a 431

```python
                if f.botao(f"t{i}{con['tipo']}", x, y, 260, "Testar este serviço"):
                    self.rodar(f"t{i}{con['tipo']}", lambda e=emp, c=con: assistente.testar_servico(
                        c["tipo"], e["nome"], copy.deepcopy(c), self._cfg_pronto()))
```

Botão Testar este serviço: roda `testar_servico` com uma cópia das opções. Os argumentos padrão `e=emp, c=con` da `lambda` congelam os valores do laço (sem isso, todas as `lambda` usariam a última empresa).

### Linha 432

```python
                y = f.status(x, y + 44, self.mensagens.get(f"t{i}{con['tipo']}")) + 4
```

Mensagem.

### Linha 433

```python
        return y
```

Devolve.

### Linha 435

```python
    def _segredo(self, id_, con, campo, x, y, w, rotulo, dica):
```

Campo de chave secreta.

### Linha 436

```python
        """Campo de chave secreta: o valor vai para self.chaves[nome da variável]."""
```

Docstring.

### Linha 437

```python
        nome = con.setdefault(f"{campo}_env", nome_segredo(id_, campo))
```

Nome da variável: o que já está nas opções ou um novo (`setdefault` grava se faltar).

### Linhas 438 a 440

```python
        self.form.texto(x, y, rotulo)
        self.chaves[nome] = self.form.campo(id_ + campo, x, y + 22, w, self.chaves.get(nome, os.getenv(nome, "")),
                                            secreto=True, dica=dica)
```

Campo secreto; o valor vai para o dicionário de chaves.

### Linha 441

```python
        return self.chaves[nome]
```

Devolve.

### Linha 443

```python
    def _chaves_slack(self, id_, emp, con, x, y):
```

Seção do Slack.

### Linhas 444 a 448

```python
        f = self.form
        y = f.paragrafo(x, y, "Use o token de USUÁRIO (xoxp-): ele lê como você, então aparecem seus canais privados "
                              "e suas DMs. No app em api.slack.com/apps, em OAuth & Permissions > User Token Scopes, "
                              "adicione channels:history, channels:read, groups:history, groups:read, im:history, "
                              "im:read, mpim:history, mpim:read e users:read. Reinstale e copie o User OAuth Token.", LARGURA)
```

Instruções com os escopos necessários.

### Linhas 449 a 450

```python
        if f.botao(id_ + "guia", x, y + 6, 240, "Abrir api.slack.com"):
            webbrowser.open("https://api.slack.com/apps")
```

Abrir api.slack.com.

### Linhas 451 a 452

```python
        y += 50
        token = self._segredo(id_, con, "token", x, y, 700, "Token do Slack (de usuário, começa com xoxp-)", "xoxp-...")
```

Campo do token.

### Linha 453

```python
        if f.botao(id_ + "con", x + 710, y + 22, 180, "Conectar"):
```

Botão Conectar.

### Linhas 454 a 465

```python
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
```

Função que trata o resultado: guarda os canais, usa o id de membro do próprio token, remove da seleção canais que não existem mais e devolve o texto.

### Linha 466

```python
            self.rodar(id_ + "con", assistente.slack_conectar, token.strip(), depois=pronto)
```

Roda a conexão em segundo plano.

### Linha 467

```python
        y = f.status(x, y + 66, self.mensagens.get(id_ + "con"))
```

Mensagem.

### Linhas 468 a 469

```python
        canais = self.dados.get(id_ + "canais")
        escolhidos = set(con.get("canais", []))
```

Canais disponíveis e escolhidos.

### Linhas 470 a 483

```python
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
```

Desenha um chip por canal, quebrando a linha quando não cabe, e atualiza a seleção.

### Linhas 484 a 485

```python
        elif escolhidos:
            y = f.paragrafo(x, y + 4, f"{len(escolhidos)} canal(is) escolhido(s). Clique em Conectar para mudar.", LARGURA) + 6
```

Sem a lista carregada, mostra quantos estão escolhidos.

### Linhas 486 a 487

```python
        f.texto(x, y + 4, "Seu ID de membro no Slack (para saber quando te marcam)")
        con["meu_id"] = f.campo(id_ + "meuid", x, y + 26, 420, con.get("meu_id", ""), dica="U0123... (perfil > Copiar ID)")
```

Campo do id de membro.

### Linhas 488 a 489

```python
        con["incluir_dms"] = f.alternar(id_ + "dms", x + 450, y + 30, con.get("incluir_dms", False),
                                        "Ler DMs e grupos")
```

Interruptor de ler DMs e grupos.

### Linha 490

```python
        return y + 76
```

Devolve.

### Linha 492

```python
    def _chaves_clickup(self, id_, emp, con, x, y):
```

Seção do ClickUp.

### Linhas 493 a 495

```python
        f = self.form
        y = f.paragrafo(x, y, "No ClickUp: avatar > Configurações > Apps > API Token > Gerar. Cole abaixo e clique em Conectar.", LARGURA)
        y += 8
```

Instruções.

### Linha 496

```python
        token = self._segredo(id_, con, "token", x, y, 700, "Token pessoal do ClickUp", "pk_...")
```

Campo do token.

### Linhas 497 a 504

```python
        if f.botao(id_ + "con", x + 710, y + 22, 180, "Conectar"):
            def pronto(lista, k=id_, c=con):
                self.dados[k + "ws"] = lista
                if len(lista) == 1:
                    c["equipe_id"] = lista[0][0]
                    return f"conectado ao workspace {lista[0][1]}"
                return "escolha o workspace:"
            self.rodar(id_ + "con", assistente.clickup_workspaces, token.strip(), depois=pronto)
```

Conectar: se houver um workspace só, escolhe sozinho; se houver vários, pede para escolher.

### Linha 505

```python
        y = f.status(x, y + 66, self.mensagens.get(id_ + "con"))
```

Mensagem.

### Linhas 506 a 509

```python
        lista = self.dados.get(id_ + "ws", [])
        if len(lista) > 1:
            con["equipe_id"] = f.opcoes(id_ + "ws", x, y + 4, con.get("equipe_id"), lista, 290, 3)
            y += 4 + 42 * ((len(lista) + 2) // 3)
```

Botões dos workspaces, se houver mais de um.

### Linhas 510 a 511

```python
        f.texto(x, y + 4, f"Workspace escolhido: {con.get('equipe_id') or 'nenhum'}", CINZA)
        return y + 34
```

Workspace escolhido.

### Linha 513

```python
    def _chaves_claude(self, x, y):
```

Seção do Claude.

### Linha 514

```python
        """Chave do Claude para o resumo dos e-mails com IA."""
```

Docstring.

### Linhas 515 a 519

```python
        f = self.form
        y = f.secao(x, y + 6, "Resumo dos e-mails com IA (Claude)", LARGURA)
        y = f.paragrafo(x, y, "Com a chave, os 10 e-mails mais recentes de cada conta viram um resumo dos pontos "
                              "importantes. O texto dos e-mails é enviado para a API da Anthropic. Crie a chave em "
                              "console.anthropic.com > API Keys.", LARGURA)
```

Título e explicação (incluindo o aviso de privacidade).

### Linhas 520 a 521

```python
        if f.botao("claudeguia", x, y + 6, 260, "Abrir console.anthropic.com"):
            webbrowser.open("https://console.anthropic.com/settings/keys")
```

Abrir o console da Anthropic.

### Linhas 522 a 525

```python
        y += 52
        f.texto(x, y, "Chave do Claude")
        self.chaves["ANTHROPIC_API_KEY"] = f.campo("claudekey", x, y + 22, 640, self.chaves.get("ANTHROPIC_API_KEY", ""),
                                                   secreto=True, dica="sk-ant-...")
```

Campo da chave.

### Linhas 526 a 528

```python
        if f.botao("claudetest", x + 720, y + 22, 170, "Testar"):
            self.rodar("claudetest", assistente.testar_claude, self.chaves["ANTHROPIC_API_KEY"].strip(),
                       self.cfg["ia"]["modelo"])
```

Testar a chave com o modelo escolhido.

### Linha 529

```python
        y = f.status(x, y + 64, self.mensagens.get("claudetest"))
```

Mensagem.

### Linhas 530 a 532

```python
        f.texto(x, y + 6, "Modelo")
        from ..resumo_email import MODELOS
        self.cfg["ia"]["modelo"] = f.opcoes("modelo", x + 90, y, self.cfg["ia"]["modelo"], MODELOS, 260, 3)
```

Escolha do modelo.

### Linha 533

```python
        return y + 50
```

Devolve.

### Linha 535

```python
    def _chaves_gmail(self, id_, emp, con, x, y):
```

Seção do Gmail.

### Linhas 536 a 541

```python
        f = self.form
        if not con.get("credenciais"):          # outra conta já tem o arquivo? usa o mesmo
            for e in self.cfg["empresas"]:
                for c in e["conectores"]:
                    if c is not con and c.get("tipo") == "gmail" and c.get("credenciais"):
                        con["credenciais"] = c["credenciais"]
```

Se esta conta não tem arquivo de credenciais e outra conta já tem, reaproveita o mesmo (um app do Google serve para várias contas).

### Linhas 542 a 546

```python
        y = f.paragrafo(x, y, "No Google Cloud: crie um projeto, ative Gmail API e Calendar API, configure a tela de "
                              "consentimento e crie um ID do cliente OAuth do tipo App para computador. "
                              "Baixe o arquivo .json e escolha ele aqui.", LARGURA)
        if f.botao(id_ + "guia", x, y + 6, 260, "Abrir Google Cloud"):
            webbrowser.open("https://console.cloud.google.com/apis/credentials")
```

Instruções e botão para o Google Cloud.

### Linhas 547 a 549

```python
        y += 54
        f.texto(x, y, "Arquivo de credenciais OAuth (.json)")
        con["credenciais"] = f.campo(id_ + "cred", x, y + 22, 560, con.get("credenciais", ""), dica="clique em Procurar")
```

Campo do arquivo de credenciais.

### Linhas 550 a 555

```python
        if f.botao(id_ + "proc", x + 570, y + 22, 150, "Procurar..."):
            caminho = escolher_arquivo()
            if caminho:
                destino = config.TOKENS / f"google-cliente-{con.get('conta', 'padrao')}.json"
                shutil.copyfile(caminho, destino)
                con["credenciais"] = str(destino.relative_to(config.ROOT)).replace("\\", "/")
```

Procurar: abre a janela do sistema, copia o arquivo para `tokens/` (fora do GitHub) e grava o caminho relativo com barras normais.

### Linha 556

```python
        conta = config.TOKENS / f"google-{con.get('conta', 'padrao')}.json"
```

Arquivo do login desta conta.

### Linhas 557 a 563

```python
        if f.botao(id_ + "login", x + 730, y + 22, 160, "Fazer login"):
            def entrar(e=emp, c=con):
                from ..connectors.google import GmailConector
                email = GmailConector(e["nome"], c, self._cfg_pronto()).login()
                c["email"] = email
                return f"login feito como {email}!"
            self.rodar(id_ + "login", entrar, aguarde="abrindo o navegador... escolha a conta certa e autorize")
```

Fazer login: em segundo plano, cria o conector e chama `login()` (abre o navegador); grava o e-mail da conta.

### Linha 564

```python
        y = f.status(x, y + 66, self.mensagens.get(id_ + "login"))
```

Mensagem.

### Linhas 565 a 568

```python
        if conta.exists():
            f.texto(x, y + 4, f"Conectado{' como ' + con['email'] if con.get('email') else ''}", VERDE)
        else:
            f.texto(x, y + 4, "Ainda não conectado", AMARELO)
```

Mostra se está conectado e como quem.

### Linhas 569 a 571

```python
        y += 34
        con["agenda"] = f.alternar(id_ + "agenda", x, y, con.get("agenda", True), "Incluir a Google Agenda")
        con["resumo_ia"] = f.alternar(id_ + "ia", x + 400, y, con.get("resumo_ia", True), "Resumir os e-mails com IA")
```

Interruptores de agenda e resumo com IA.

### Linha 572

```python
        return y + 40
```

Devolve.

### Linha 574

```python
def escolher_arquivo():
```

Abre a janela do sistema para escolher um arquivo.

### Linha 575

```python
    """Janela do sistema para escolher o .json do Google."""
```

Docstring.

### Linhas 576 a 578

```python
    try:
        import tkinter
        from tkinter import filedialog
```

Usa o `tkinter` e o diálogo de arquivos.

### Linhas 579 a 581

```python
        raiz = tkinter.Tk()
        raiz.withdraw()
        raiz.attributes("-topmost", True)
```

Cria uma janela escondida e deixa o diálogo por cima de tudo.

### Linhas 582 a 583

```python
        caminho = filedialog.askopenfilename(title="Arquivo de credenciais do Google",
                                             filetypes=[("JSON", "*.json"), ("Todos", "*.*")])
```

Abre o diálogo filtrando arquivos JSON.

### Linhas 584 a 585

```python
        raiz.destroy()
        return caminho
```

Fecha a janela escondida e devolve o caminho.

### Linhas 586 a 587

```python
    except Exception:
        return ""
```

Se algo falhar, devolve vazio.
