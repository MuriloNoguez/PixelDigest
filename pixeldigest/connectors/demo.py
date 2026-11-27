"""Modo demonstração: dados inventados, sem nenhuma conta real.

Serve para o GitHub público e para a apresentação: mostra tudo funcionando sem
expor clientes nem mensagens de empresa nenhuma. Ative com --demo.
"""
from datetime import datetime, timedelta

from ..models import ALTA, NORMAL, URGENTE, Item
from .base import Conector

EMPRESAS_DEMO = [
    {"nome": "Acme Ltda", "cor": "#4fa3ff",
     "conectores": [{"tipo": "slack"}, {"tipo": "clickup"}, {"tipo": "gmail"}]},
    {"nome": "Pessoal", "cor": "#7ad67a",
     "conectores": [{"tipo": "gmail"}]},
]


class DemoConector(Conector):
    """Finge ser um conector real do tipo pedido."""

    def __init__(self, empresa, opcoes, cfg):
        super().__init__(empresa, opcoes, cfg)
        self.tipo = opcoes.get("tipo", "demo")
        self.pessoal = empresa == "Pessoal"
        self.email = f"voce@{empresa.split()[0].lower()}.example" if self.tipo == "gmail" else ""
        agora = datetime.now().timestamp()
        # e-mails de exemplo para o "resumo dos e-mails" da demonstração
        if self.tipo != "gmail":
            self.mensagens = []
        elif self.pessoal:
            self.mensagens = [
                {"id": "p1", "de": "Banco", "assunto": "Fatura do cartão", "quando": agora - 5400,
                 "texto": "Sua fatura de novembro fecha amanhã. Valor parcial: R$ 812,40.",
                 "nao_lido": True, "importante": True},
                {"id": "p2", "de": "Faculdade", "assunto": "Entrega do trabalho final", "quando": agora - 8000,
                 "texto": "Lembrete: o trabalho final deve ser entregue até sexta, com apresentação ao vivo.",
                 "nao_lido": True, "importante": True},
            ]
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

    def coletar(self):
        hoje = self.inicio_do_dia()
        h = lambda horas, minutos=0: hoje + timedelta(hours=horas, minutes=minutos)  # noqa: E731
        e = self.empresa
        if self.pessoal:          # conta pessoal: e-mails e compromissos do Google Agenda
            return [
                Item(e, "gmail", "email", "Banco: fatura do cartão", "fecha amanhã", h(7, 30), prioridade=ALTA, id="pg1"),
                Item(e, "gmail", "email", "Faculdade: entrega do trabalho final", "até sexta", h(8, 5), prioridade=ALTA, id="pg2"),
                Item(e, "google_agenda", "evento", "Academia", "", h(19), id="pa1"),
                Item(e, "google_agenda", "evento", "Dentista", "", h(24 + 10), id="pa2"),
            ]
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
        return dados.get(self.tipo, [])
