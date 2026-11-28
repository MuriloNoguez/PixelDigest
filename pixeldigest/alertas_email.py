"""Detecção local de novidades por conta; a primeira coleta estabelece a base."""
import hashlib
import json
import re
import unicodedata
from pathlib import Path

from .config import DATA, gravar_atomico
from .regras import avaliar

PADROES = {
    "notas_fiscais": r"\b(nota fiscal|notas fiscais|nf ?e|nfs ?e|danfe|invoice)\b",
    "compras": r"\b(compra (aprovada|confirmada|realizada)|pedido (confirmado|aprovado|recebido)|seu pedido|order confirmation|payment received|pagamento aprovado)\b",
}


def categorias(mensagem):
    texto = unicodedata.normalize("NFKD", mensagem.get("assunto", "").lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.replace("-", " ")
    resultado = {chave for chave, padrao in PADROES.items() if re.search(padrao, texto)}
    if mensagem.get("importante"):
        resultado.add("importantes")
    if mensagem.get("nao_lido"):
        resultado.add("novos")
    return resultado


class AlertasEmail:
    def __init__(self, persistir=True, pasta=None):
        self.persistir = persistir
        self.pasta = Path(pasta) if pasta is not None else DATA / "alertas-email"
        self.estados = {}

    def novos(self, conta, mensagens, opcoes=None, regras=None):
        opcoes = {"importantes": True, "notas_fiscais": True, "compras": True, "novos": False, **(opcoes or {})}
        chave = hashlib.sha256(str(conta).encode()).hexdigest()[:32]
        arquivo = self.pasta / f"{chave}.json"
        if chave not in self.estados:
            estado = None
            if self.persistir:
                try:
                    valor = json.loads(arquivo.read_text(encoding="utf-8"))
                    if isinstance(valor, dict) and all(isinstance(v, list) for v in valor.values()):
                        estado = valor
                except (OSError, ValueError):
                    pass
            self.estados[chave] = estado
        anterior = self.estados[chave]
        estado = dict(anterior or {})
        alertas = []
        for mensagem in mensagens:
            id_ = mensagem.get("id")
            if not id_:
                continue
            acao = avaliar(mensagem, regras)
            atuais = categorias(mensagem)
            if acao in {"avisar", "destacar"}:
                atuais.add("regra")
            novas = atuais - set(estado.get(id_, []))
            # Apenas "importante" pode virar alerta em uma mensagem já conhecida.
            elegiveis = novas if id_ not in estado else novas & {"importantes"}
            if anterior is not None and acao != "ignorar" and any(c == "regra" or opcoes.get(c, False) for c in elegiveis):
                alertas.append(mensagem)
            # Atualiza mesmo com alerta desligado: ativar depois não inunda o usuár
            estado.pop(id_, None)
            estado[id_] = sorted(atuais | set((anterior or {}).get(id_, [])))
        estado = dict(list(estado.items())[-3000:])
        if self.persistir:
            gravar_atomico(arquivo, json.dumps(estado))
        self.estados[chave] = estado
        return alertas
