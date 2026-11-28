"""Ponte HTTP com o endpoint OpenAI-compatible do OmniRoute."""
import json
from urllib.parse import urlsplit

from . import net


def url_base(valor):
    valor = valor.strip().rstrip("/")
    try:
        partes = urlsplit(valor)
        partes.port  # valida também portas malformadas
    except ValueError as exc:
        raise net.ApiError("OmniRoute", "URL base inválida") from exc
    if partes.scheme not in {"http", "https"} or not partes.hostname or partes.username or partes.password or partes.query or partes.fragment:
        raise net.ApiError("OmniRoute", "informe a URL base, por exemplo http://localhost:20128/v1, sem chave na URL")
    return valor


def _json(resposta):
    try:
        return resposta.json()
    except ValueError as exc:
        raise net.ApiError("OmniRoute", "o servidor não retornou JSON; confira a URL base da API") from exc


def modelos(base, chave="", client=None):
    dados = _json(net.request("OmniRoute", "GET", url_base(base) + "/models", client=client,
                              headers={"Authorization": f"Bearer {chave}"} if chave else {}, retries=1))
    if not isinstance(dados, dict) or not isinstance(dados.get("data"), list):
        raise net.ApiError("OmniRoute", "catálogo de modelos em formato inesperado")
    return sorted({d["id"] for d in dados["data"] if isinstance(d, dict) and isinstance(d.get("id"), str)})


def completar(base, chave, modelo, mensagens, client=None):
    if not modelo.strip():
        raise net.ApiError("OmniRoute", "escolha um modelo ou combo do seu roteador")
    dados = _json(net.request("OmniRoute", "POST", url_base(base) + "/chat/completions", client=client,
                              headers={"Authorization": f"Bearer {chave}"} if chave else {},
                              json={"model": modelo.strip(), "messages": mensagens, "max_tokens": 2000, "stream": False},
                              timeout=60, retries=1))
    try:
        texto = dados["choices"][0]["message"]["content"]
        if not isinstance(texto, str) or not texto.strip():
            raise ValueError
        return texto
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise net.ApiError("OmniRoute", "o modelo não retornou uma resposta de texto") from exc


def validar_resumo(texto):
    texto = texto.strip()
    if texto.startswith("```") and texto.endswith("```"):
        texto = texto.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        r = json.loads(texto)
        if not isinstance(r, dict) or not isinstance(r.get("resumo"), str) or not isinstance(r.get("pontos"), list):
            raise ValueError
        pontos = []
        for p in r["pontos"][:6]:
            if not isinstance(p, dict) or any(not isinstance(p.get(k), str) for k in ("titulo", "detalhe", "prioridade", "acao")):
                raise ValueError
            if p["prioridade"] not in {"alta", "media", "baixa"}:
                raise ValueError
            pontos.append({"titulo": p["titulo"][:60], "detalhe": p["detalhe"][:140],
                           "prioridade": p["prioridade"], "acao": p["acao"][:140]})
        return {"resumo": r["resumo"][:500], "pontos": pontos, "fonte": "ia"}
    except (ValueError, TypeError) as exc:
        raise net.ApiError("IA", "o modelo não devolveu um resumo válido; usando resumo simples") from exc
