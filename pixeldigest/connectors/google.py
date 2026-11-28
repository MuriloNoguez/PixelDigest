"""Gmail + Google Agenda (OAuth 2.0). Dá para ter várias contas (uma por conector).

Login: botão "Fazer login" nas Configurações. Abre o navegador, você autoriza, e o
token fica em tokens/google-<conta>.json (fora do GitHub). Depois o token é
renovado sozinho com o refresh token (POST simples no Google, sem bibliotecas pesadas).

Para não ficar baixando tudo de novo:
- tem_novidade() faz UMA chamada barata (o "historyId" da caixa). Só se mudou é que
  os e-mails são lidos de novo; a agenda é relida no máximo a cada 30 minutos.

Escopos só de leitura: gmail.readonly e calendar.readonly.
"""
import base64
import html
import json
import re
import time
import os
from pathlib import Path
from datetime import datetime

from .. import net
from ..config import ROOT, TOKENS, ConfigError, gravar_atomico
from .. import config
from ..regras import avaliar
from ..models import ALTA, NORMAL, Item
from .base import Conector

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly",
          "https://www.googleapis.com/auth/calendar.readonly"]
GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me/"
AGENDA = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
BUSCA_PADRAO = "newer_than:1d in:inbox -category:promotions -category:social"
AGENDA_A_CADA = 5 * 60       # segundos entre leituras da agenda


def cliente_oauth(caminho=""):
    """A identificação do app pode vir de JSON desktop ou das variáveis locais."""
    if caminho:
        try:
            arquivo = Path(caminho).expanduser()
            if not arquivo.is_absolute():
                arquivo = (ROOT if not getattr(__import__('sys'), 'frozen', False) else config.CONFIG_DIR) / arquivo
            d = json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ConfigError("Google: não foi possível ler o JSON OAuth; escolha o arquivo baixado no Google Cloud") from exc
        instalado = d.get("installed") if isinstance(d, dict) else None
        if not isinstance(instalado, dict) or not instalado.get("client_id") or not instalado.get("client_secret"):
            raise ConfigError("Google: selecione uma credencial OAuth de Aplicativo para computador, não uma conta de serviço ou cliente Web")
        # Não confie em endpoints de um arquivo importado: o segredo é do Google.
        return {"installed": {**instalado, "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                              "token_uri": "https://oauth2.googleapis.com/token",
                              "redirect_uris": ["http://localhost"]}}
    identificador = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    segredo = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    if not identificador or not segredo:
        raise ConfigError("Google: configure a identificação OAuth do aplicativo (GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET) ou importe o JSON desktop. Depois use Entrar com Google.")
    return {"installed": {"client_id": identificador, "client_secret": segredo,
                           "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                           "token_uri": "https://oauth2.googleapis.com/token", "redirect_uris": ["http://localhost"]}}


def texto_do_email(payload, limite=1500):
    """Tira o texto de um e-mail do Gmail (partes em base64), sem citações de respostas antigas."""
    def partes(p):
        yield p
        for filho in p.get("parts", []) or []:
            yield from partes(filho)

    simples, rico = "", ""
    for p in partes(payload):
        dados = (p.get("body") or {}).get("data")
        if not dados:
            continue
        conteudo = base64.urlsafe_b64decode(dados + "=" * (-len(dados) % 4)).decode("utf-8", "replace")
        if p.get("mimeType") == "text/plain" and not simples:
            simples = conteudo
        elif p.get("mimeType") == "text/html" and not rico:
            rico = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", conteudo, flags=re.S | re.I)
            rico = html.unescape(re.sub(r"<[^>]+>", " ", rico))
    texto = simples or rico
    # corta a parte citada ("Em ... escreveu:" / "On ... wrote:") e linhas começando com ">"
    texto = re.split(r"\n(?:Em .{5,80} escreveu:|On .{5,80} wrote:)", texto)[0]
    linhas = [l.strip() for l in texto.splitlines() if l.strip() and not l.strip().startswith(">")]
    return " ".join(" ".join(linhas).split())[:limite]


class GmailConector(Conector):
    tipo = "gmail"

    def __init__(self, empresa, opcoes, cfg):
        super().__init__(empresa, opcoes, cfg)
        self.conta = opcoes.get("conta", "padrao")
        if not isinstance(self.conta, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.conta):
            raise ConfigError("Google: identificador da conta inválido")
        self.arquivo_token = TOKENS / f"google-{self.conta}.json"
        self.segredo = self.opcao("credenciais", obrigatorio=False)
        self.busca = opcoes.get("busca", BUSCA_PADRAO)
        self.com_agenda = opcoes.get("agenda", True)
        self.email = opcoes.get("email", "")
        self.mensagens = []            # até 50 e-mails recentes; a IA recebe no máximo 10
        self._historico = None         # historyId da última leitura
        self._eventos, self._agenda_em = [], 0
        self._acesso, self._expira = None, 0

    @property
    def nome(self):
        return f"{self.empresa} / gmail{(' ' + self.email) if self.email else ''}"

    # ---------- OAuth ----------
    def precisa_login(self):
        try:
            salvo = json.loads(self.arquivo_token.read_text(encoding="utf-8"))
            if not all(salvo.get(k) for k in ("refresh_token", "client_id", "client_secret")):
                return True
            escopos = salvo.get("scopes")
            exigidos = SCOPES if self.com_agenda else SCOPES[:1]
            return bool(escopos is not None and not set(exigidos).issubset(escopos))
        except (OSError, ValueError, TypeError, AttributeError):
            return True

    def login(self):
        """Abre o navegador para autorizar. Devolve o e-mail da conta conectada."""
        from google_auth_oauthlib.flow import InstalledAppFlow
        flow = InstalledAppFlow.from_client_config(cliente_oauth(self.segredo), SCOPES if self.com_agenda else SCOPES[:1])
        creds = flow.run_local_server(host="localhost", bind_addr="127.0.0.1", port=0, timeout_seconds=180,
                                      prompt="consent select_account", access_type="offline",
                                      authorization_prompt_message="Autorize a conexão Google no navegador que foi aberto.",
                                      success_message="Google conectado ao PixelDigest. Você pode fechar esta aba e voltar ao aplicativo.")
        if not creds.refresh_token:
            raise ConfigError("Google não retornou acesso contínuo. Autorize novamente para manter a conta conectada após reiniciar.")
        gravar_atomico(self.arquivo_token, creds.to_json())
        self._acesso, self._expira = creds.token, time.time() + 300
        self.email = self._get(GMAIL + "profile").get("emailAddress", "")
        return self.email

    def _token(self):
        """Token de acesso válido; renova com o refresh token quando vence (a cada ~1 h)."""
        if self._acesso and time.time() < self._expira - 60:
            return self._acesso
        if self.precisa_login():
            raise net.ApiError("Google", "falta fazer o login (Configurações > Conexões > Entrar com Google)")
        salvo = json.loads(self.arquivo_token.read_text(encoding="utf-8"))
        try:
            r = net.request("Google", "POST", "https://oauth2.googleapis.com/token", data={
                "client_id": salvo["client_id"], "client_secret": salvo["client_secret"],
                "refresh_token": salvo["refresh_token"], "grant_type": "refresh_token"}, client=self.client)
        except net.ApiError as exc:
            raise net.ApiError("Google", f"o login venceu ou foi revogado; faça o login de novo ({exc})") from exc
        dados = r.json()
        self._acesso, self._expira = dados["access_token"], time.time() + int(dados.get("expires_in", 3600))
        salvo["token"] = self._acesso
        gravar_atomico(self.arquivo_token, json.dumps(salvo))
        return self._acesso

    def _get(self, url, **params):
        return net.get_json("Google", url, client=self.client, params=params,
                            headers={"Authorization": f"Bearer {self._token()}"})

    # ---------- novidades (barato) ----------
    def tem_novidade(self):
        """True se chegou e-mail novo (1 chamada) ou se a agenda já está velha (30 min)."""
        perfil = self._get(GMAIL + "profile")
        self.email = perfil.get("emailAddress", self.email)
        mudou = perfil.get("historyId") != self._historico
        agenda_velha = self.com_agenda and time.time() - self._agenda_em > AGENDA_A_CADA
        return mudou or agenda_velha

    # ---------- coleta ----------
    def ler_emails(self):
        """Até 50 e-mails mais recentes das últimas 24 h, com o texto (usado na lista e no resumo)."""
        perfil = self._get(GMAIL + "profile")
        self.email = perfil.get("emailAddress", self.email)
        if perfil.get("historyId") == self._historico and self.mensagens:
            return self.mensagens                      # nada novo: reaproveita
        lista = self._get(GMAIL + "messages", q=self.busca, maxResults=50).get("messages", [])
        anteriores = {m["id"]: m for m in self.mensagens}
        mensagens = []
        for ref in lista:
            if ref["id"] in anteriores:                # já lido antes: não baixa de novo
                anterior = dict(anteriores[ref["id"]])
                # O historyId muda também ao ler ou marcar uma mensagem importante.
                metadados = self._get(GMAIL + f"messages/{ref['id']}", format="minimal")
                anterior["nao_lido"] = "UNREAD" in metadados.get("labelIds", [])
                anterior["importante"] = "IMPORTANT" in metadados.get("labelIds", [])
                mensagens.append(anterior)
                continue
            m = self._get(GMAIL + f"messages/{ref['id']}", format="full")
            cab = {h["name"].lower(): h["value"] for h in m.get("payload", {}).get("headers", [])}
            mensagens.append({
                "id": ref["id"],
                "de": cab.get("from", "?").split("<")[0].strip().strip('"'),
                "remetente": cab.get("from", ""),
                "assunto": cab.get("subject", "(sem assunto)"),
                "quando": int(m["internalDate"]) / 1000,
                "texto": texto_do_email(m.get("payload", {})) or m.get("snippet", ""),
                "nao_lido": "UNREAD" in m.get("labelIds", []),
                "importante": "IMPORTANT" in m.get("labelIds", []),
            })
        self.mensagens, self._historico = mensagens, perfil.get("historyId")
        return mensagens

    def emails(self):
        link = f"https://mail.google.com/mail/?authuser={self.email}#inbox/" if self.email else "https://mail.google.com/mail/#inbox/"
        return [Item(
            empresa=self.empresa, fonte="gmail", tipo="email",
            titulo=f"{m['de']}: {m['assunto']}", detalhe=m["texto"][:120],
            quando=datetime.fromtimestamp(m["quando"], self.fuso), url=link + m["id"],
            prioridade=ALTA if m["importante"] or avaliar(m, self.opcoes.get("regras")) == "destacar" else NORMAL, id=m["id"],
        ) for m in self.ler_emails()]

    def eventos(self):
        if time.time() - self._agenda_em < AGENDA_A_CADA and self._agenda_em:
            return self._eventos                      # agenda lida há pouco: reaproveita
        dados = self._get(AGENDA, timeMin=self.inicio_do_dia().isoformat(),
                          timeMax=self.fim_de_amanha().isoformat(),
                          singleEvents="true", orderBy="startTime", maxResults=20)
        itens = []
        for ev in dados.get("items", []):
            inicio = ev.get("start", {})
            if "dateTime" in inicio:
                quando = datetime.fromisoformat(inicio["dateTime"]).astimezone(self.fuso)
            else:  # evento de dia inteiro
                quando = datetime.fromisoformat(inicio["date"]).replace(tzinfo=self.fuso)
            itens.append(Item(
                empresa=self.empresa, fonte="google_agenda", tipo="evento",
                titulo=ev.get("summary", "(sem título)"),
                detalhe="Google Meet" if ev.get("hangoutLink") else ("Zoom" if "zoom.us" in json.dumps(ev) else ""),
                quando=quando, url=ev.get("hangoutLink") or ev.get("htmlLink", ""), prioridade=ALTA, id=ev["id"],
            ))
        self._eventos, self._agenda_em = itens, time.time()
        return itens

    def coletar(self):
        itens, erros = [], []
        self.avisos = []
        self.emails_ok = False
        try:
            itens += self.emails()
            self.emails_ok = True
        except net.ApiError as exc:
            erros.append(exc)
            self.avisos.append(f"Gmail: {exc}")
        if self.com_agenda:
            try:
                itens += self.eventos()
            except net.ApiError as exc:
                erros.append(exc)
                self.avisos.append(f"Agenda: {exc}")
        if erros and not itens:
            raise erros[0]
        return itens
