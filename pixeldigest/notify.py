"""Notificações: desktop Linux, Discord (webhook) e celular (ntfy) em paralelo.

- Discord: POST de um "embed" (cartão colorido) no webhook do canal.
- Celular: POST no ntfy (app grátis no Android). Chega como notificação normal.
- Linux: notify-send na sessão gráfica; falhas locais são registradas sem reenvio.

Resiliência: os dois envios rodam em paralelo; se um falhar (sem internet, 5xx),
a mensagem vai para data/pendentes.json e é reenviada depois.
"""
import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from . import desktop, net, telegram
from .config import DATA, cor_rgb, env, gravar_atomico

log = logging.getLogger(__name__)
PENDENTES = DATA / "pendentes.json"


class Notificador:
    def __init__(self, cfg):
        n = cfg["notificacoes"]
        self.discord_url = env("DISCORD_WEBHOOK_URL", obrigatorio=False) if n["discord"] else ""
        self.ntfy_topico = env("NTFY_TOPIC", obrigatorio=False) if n["celular"] else ""
        self.ntfy_servidor = (env("NTFY_SERVER", obrigatorio=False) or "https://ntfy.sh").rstrip("/")
        self.ntfy_token = env("NTFY_TOKEN", obrigatorio=False)
        self.telegram_token=env("TELEGRAM_BOT_TOKEN",obrigatorio=False) if n.get("telegram") else ""
        self.telegram_chat=env("TELEGRAM_CHAT_ID",obrigatorio=False) if n.get("telegram") else ""
        self.desktop = n.get("desktop", True) and desktop.disponivel()
        self.client = None              # os testes trocam por um cliente falso
        self._fila_lock = threading.RLock()
        self._pool = ThreadPoolExecutor(max_workers=4)

    def ativo(self):
        return bool(self.discord_url or self.ntfy_topico or self.desktop or self.telegram_token and self.telegram_chat)

    # ---------- montagem dos payloads (JSON) ----------
    def payload_discord(self, titulo, texto, cor, campos, url):
        embed = {
            "title": titulo[:256], "description": texto[:4000], "color": int("%02x%02x%02x" % cor_rgb(cor), 16),
            "fields": [{"name": nome[:256], "value": (valor or "-")[:1024], "inline": False} for nome, valor in (campos or [])][:25],
            "footer": {"text": "PixelDigest"}, "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if url:
            embed["url"] = url
        return {"username": "PixelDigest", "embeds": [embed]}

    def payload_ntfy(self, titulo, texto, campos, tags, prioridade, url):
        corpo = texto
        for nome, valor in campos or []:
            corpo += f"\n\n{nome}\n{valor}"
        p = {"topic": self.ntfy_topico, "title": titulo, "message": corpo[:3500],
             "tags": tags or [], "priority": prioridade}
        if url:
            p["click"] = url
        return p

    # ---------- envio ----------
    def _enviar(self, canal, payload):
        if canal == "desktop":
            desktop.notificar(**payload)
        elif canal == "telegram":
            if str(payload.get("chat_id")) != self.telegram_chat:
                raise net.ApiError("Telegram","chat pendente difere do autorizado")
            telegram.chamar(self.telegram_token,"sendMessage",payload,client=self.client)
        elif canal == "discord":
            net.request("Discord", "POST", self.discord_url, json=payload, client=self.client)
        else:
            headers = {"Authorization": f"Bearer {self.ntfy_token}"} if self.ntfy_token else {}
            net.request("ntfy", "POST", self.ntfy_servidor, json=payload, headers=headers, client=self.client)

    def enviar(self, titulo, texto, cor="#5ab0ff", campos=None, tags=None, prioridade=3, url="", aviso_id=None):
        """Manda para os canais ativos em paralelo. Devolve {canal: True/False}."""
        envios = {}
        if self.discord_url:
            envios["discord"] = self.payload_discord(titulo, texto, cor, campos, url)
        if self.ntfy_topico:
            envios["celular"] = self.payload_ntfy(titulo, texto, campos, tags, prioridade, url)
        if self.telegram_token and self.telegram_chat:
            corpo=texto+"".join(f"\n\n{nome}\n{valor}" for nome,valor in (campos or []))
            envios["telegram"]=telegram.payload(self.telegram_chat,titulo,corpo,aviso_id)
        if self.desktop:
            corpo = texto + "".join(f"\n\n{nome}\n{valor}" for nome, valor in (campos or []))
            envios["desktop"] = {"titulo": titulo, "texto": corpo, "prioridade": prioridade}
        futuros = {canal: self._pool.submit(self._enviar, canal, p)
                   for canal, p in envios.items()}
        resultado = {}
        for canal, futuro in futuros.items():
            try:
                futuro.result(timeout=40)
                resultado[canal] = True
            except Exception as exc:
                if canal == "desktop":
                    log.warning("notificação local falhou: %s", exc)
                    resultado[canal] = False
                    continue
                log.warning("notificação por %s falhou: %s (guardada para reenviar)", canal, exc)
                self._guardar(canal, envios[canal])
                resultado[canal] = False
        return resultado

    def _guardar(self, canal, payload):
        with self._fila_lock:
            fila = self._ler_pendentes()
            fila.append({"canal": canal, "payload": payload})
            gravar_atomico(PENDENTES, json.dumps(fila[-100:], ensure_ascii=False))

    def _ler_pendentes(self):
        try:
            dados = json.loads(PENDENTES.read_text(encoding="utf-8"))
            return [i for i in dados if isinstance(i, dict) and i.get("canal") in {"discord", "celular", "telegram"}
                    and isinstance(i.get("payload"), dict)] if isinstance(dados, list) else []
        except (OSError, ValueError):
            return []

    def reenviar_pendentes(self):
        """Tenta de novo o que falhou antes (roda a cada 5 minutos)."""
        with self._fila_lock:
            fila = self._ler_pendentes()
            if not fila:
                return 0
            sobrou = []
            for item in fila:
                # Desligar um canal também impede reenvios antigos para ele.
                if item["canal"] == "discord" and not self.discord_url:
                    sobrou.append(item)
                    continue
                if item["canal"] == "celular" and not self.ntfy_topico:
                    sobrou.append(item)
                    continue
                if item["canal"] == "telegram" and (not self.telegram_token or str(item["payload"].get("chat_id")) != self.telegram_chat):
                    sobrou.append(item)
                    continue
                try:
                    self._enviar(item["canal"], item["payload"])
                except Exception:
                    sobrou.append(item)
            gravar_atomico(PENDENTES, json.dumps(sobrou, ensure_ascii=False))
            return len(fila) - len(sobrou)
