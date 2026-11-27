# `pixeldigest/connectors/demo.py`

[Voltar ao índice](README.md) · [Ver o arquivo](../../pixeldigest/connectors/demo.py)

Modo demonstração: dados inventados, sem nenhuma conta real. Serve para o GitHub público e para a apresentação, mostrando o programa inteiro funcionando sem expor dados de empresa nenhuma.

### Linhas 1 a 5

```python
"""Modo demonstração: dados inventados, sem nenhuma conta real.

Serve para o GitHub público e para a apresentação: mostra tudo funcionando sem
expor clientes nem mensagens de empresa nenhuma. Ative com --demo.
"""
```

Docstring: para que serve e como ativar (`--demo`).

### Linha 6

```python
from datetime import datetime, timedelta
```

Importa `datetime` e `timedelta`.

### Linhas 8 a 9

```python
from ..models import ALTA, NORMAL, URGENTE, Item
from .base import Conector
```

Importa as prioridades, a classe `Item` e a base dos conectores.

### Linhas 11 a 16

```python
EMPRESAS_DEMO = [
    {"nome": "Acme Ltda", "cor": "#4fa3ff",
     "conectores": [{"tipo": "slack"}, {"tipo": "clickup"}, {"tipo": "gmail"}]},
    {"nome": "Pessoal", "cor": "#7ad67a",
     "conectores": [{"tipo": "gmail"}]},
]
```

Duas "empresas" fictícias: "Acme Ltda" (Slack, ClickUp e Gmail com agenda) e "Pessoal" (só o Gmail pessoal com a agenda). É o mesmo jeito que o programa é usado de verdade: uma conta de trabalho e uma pessoal.

### Linhas 19 a 20

```python
class DemoConector(Conector):
    """Finge ser um conector real do tipo pedido."""
```

Classe que finge ser o conector do tipo pedido.

### Linhas 22 a 23

```python
    def __init__(self, empresa, opcoes, cfg):
        super().__init__(empresa, opcoes, cfg)
```

Construtor; chama o da base.

### Linha 24

```python
        self.tipo = opcoes.get("tipo", "demo")
```

O tipo vem das opções ("slack", "gmail"...), então o resto do programa trata o conector como se fosse o real.

### Linha 25

```python
        self.pessoal = empresa == "Pessoal"
```

Marca se este conector é o da conta pessoal, porque ela tem dados de exemplo diferentes.

### Linha 26

```python
        self.email = f"voce@{empresa.split()[0].lower()}.example" if self.tipo == "gmail" else ""
```

E-mail fictício para o tipo Gmail, como "voce@acme.example" (o domínio `.example` é reservado para exemplos e não existe).

### Linha 27

```python
        agora = datetime.now().timestamp()
```

Hora atual em segundos.

### Linhas 28 a 30

```python
        # e-mails de exemplo para o "resumo dos e-mails" da demonstração
        if self.tipo != "gmail":
            self.mensagens = []
```

Comentário e começo dos e-mails de exemplo. Só o tipo Gmail tem e-mails para resumir; os outros tipos ficam com a lista vazia.

### Linhas 31 a 39

```python
        elif self.pessoal:
            self.mensagens = [
                {"id": "p1", "de": "Banco", "assunto": "Fatura do cartão", "quando": agora - 5400,
                 "texto": "Sua fatura de novembro fecha amanhã. Valor parcial: R$ 812,40.",
                 "nao_lido": True, "importante": True},
                {"id": "p2", "de": "Faculdade", "assunto": "Entrega do trabalho final", "quando": agora - 8000,
                 "texto": "Lembrete: o trabalho final deve ser entregue até sexta, com apresentação ao vivo.",
                 "nao_lido": True, "importante": True},
            ]
```

Conta pessoal: dois e-mails de exemplo (fatura do cartão e entrega do trabalho final). O formato é o mesmo que o conector real do Gmail produz.

### Linhas 40 a 50

```python
        else:
            self.mensagens = [
                {"id": "d1", "de": "Financeiro", "assunto": "Nota fiscal de outubro", "quando": agora - 3600,
                 "texto": "Oi! Segue a nota fiscal de outubro. Precisamos da aprovação até sexta para pagar o fornecedor.",
                 "nao_lido": True, "importante": True},
                {"id": "d2", "de": "Cliente Atlas", "assunto": "Proposta revisada", "quando": agora - 7200,
                 "texto": "Recebemos a proposta, mas queremos rever o prazo de entrega. Podemos conversar amanhã?",
                 "nao_lido": True, "importante": True},
                {"id": "d3", "de": "Newsletter", "assunto": "Novidades da semana", "quando": agora - 9000,
                 "texto": "As 10 notícias mais lidas da semana.", "nao_lido": False, "importante": False},
            ]
```

Conta de trabalho: três e-mails de exemplo para o resumo com IA: nota fiscal com prazo, cliente pedindo conversa e uma newsletter (que não é importante).

### Linha 52

```python
    def coletar(self):
```

Itens de exemplo.

### Linha 53

```python
        hoje = self.inicio_do_dia()
```

Meia-noite de hoje.

### Linha 54

```python
        h = lambda horas, minutos=0: hoje + timedelta(hours=horas, minutes=minutos)  # noqa: E731
```

Função curta que devolve hoje mais X horas e Y minutos. O comentário `noqa: E731` silencia o aviso do verificador de estilo sobre atribuir `lambda` a uma variável.

### Linha 55

```python
        e = self.empresa
```

Atalho para o nome da empresa.

### Linhas 56 a 62

```python
        if self.pessoal:          # conta pessoal: e-mails e compromissos do Google Agenda
            return [
                Item(e, "gmail", "email", "Banco: fatura do cartão", "fecha amanhã", h(7, 30), prioridade=ALTA, id="pg1"),
                Item(e, "gmail", "email", "Faculdade: entrega do trabalho final", "até sexta", h(8, 5), prioridade=ALTA, id="pg2"),
                Item(e, "google_agenda", "evento", "Academia", "", h(19), id="pa1"),
                Item(e, "google_agenda", "evento", "Dentista", "", h(24 + 10), id="pa2"),
            ]
```

Na conta pessoal, devolve direto dois e-mails importantes e dois compromissos do Google Agenda (um hoje e um amanhã).

### Linhas 63 a 79

```python
        dados = {
            "slack": [
                Item(e, "slack", "mensagem", "Marina: @voce consegue revisar o fluxo de onboarding hoje?", "#operacoes", h(8, 42), prioridade=URGENTE, id="s1"),
                Item(e, "slack", "mensagem", "Rafael: subi a nova versão do relatório", "#dados", h(9, 10), id="s2"),
            ],
            "clickup": [
                Item(e, "clickup", "tarefa", "Enviar proposta para o cliente Atlas", "ATRASADA", h(-6), prioridade=URGENTE, id="c1"),
                Item(e, "clickup", "tarefa", "Configurar automação de boas-vindas", "em andamento", h(17), prioridade=ALTA, id="c2"),
                Item(e, "clickup", "tarefa", "Atualizar planilha de métricas", "a fazer", h(40), id="c3"),
            ],
            "gmail": [
                Item(e, "gmail", "email", "Financeiro: nota fiscal de outubro", "Segue em anexo a nota...", h(7, 55), prioridade=ALTA, id="g1"),
                Item(e, "gmail", "email", "Newsletter: novidades da semana", "", h(6, 30), prioridade=NORMAL, id="g2"),
                Item(e, "google_agenda", "evento", "Daily do time", "Google Meet", h(9, 30), prioridade=ALTA, id="a1"),
                Item(e, "google_agenda", "evento", "Planejamento do trimestre", "Google Meet", h(15), prioridade=ALTA, id="a2"),
            ],
        }
```

Dicionário com os itens de cada tipo: mensagens do Slack (uma com menção, urgente), tarefas do ClickUp (uma atrasada), e-mails do Gmail e dois eventos do Google Agenda. Os campos são passados na ordem da classe `Item` (empresa, fonte, tipo, título, detalhe, quando).

### Linha 80

```python
        return dados.get(self.tipo, [])
```

Devolve os itens do tipo deste conector (ou lista vazia, se o tipo não estiver no dicionário).
