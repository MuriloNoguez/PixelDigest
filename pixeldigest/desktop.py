"""Integração com a sessão gráfica Linux, sem dependências Python extras."""
import html
import os
from pathlib import Path
import shutil
import subprocess
import sys

from .config import ROOT
from .paths import comando_app


def _pasta(variavel, padrao):
    valor = Path(os.environ.get(variavel) or Path.home() / padrao)
    return valor if valor.is_absolute() else Path.home() / padrao


def atalho(automatico=False):
    if automatico:
        return _pasta("XDG_CONFIG_HOME", ".config") / "autostart/pixeldigest.desktop"
    return _pasta("XDG_DATA_HOME", ".local/share") / "applications/pixeldigest.desktop"


def _valor(texto):
    return str(texto).replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def _argumento(texto):
    texto = str(texto).replace("%", "%%")
    for caractere in ('\\', '"', '`', '$'):
        texto = texto.replace(caractere, "\\" + caractere)
    return _valor('"' + texto + '"')


def instalar(automatico=False):
    if not sys.platform.startswith("linux"):
        raise ValueError("O lançador .desktop está disponível apenas no Linux.")
    from .ui.identidade import arquivo_icone
    icone=arquivo_icone()
    if icone and not getattr(sys, 'frozen', False):
        destino_icone=_pasta("XDG_DATA_HOME", ".local/share") / "icons/hicolor/256x256/apps/pixeldigest.png"
        destino_icone.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(icone.with_name("pixeldigest-256.png") if icone.with_name("pixeldigest-256.png").exists() else icone,destino_icone)
    destino = atalho(automatico)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        "[Desktop Entry]\nType=Application\nName=PixelDigest\n"
        "Comment=Resumo diário do trabalho em pixel art\n"
        f"Exec={' '.join(_argumento(a) for a in comando_app())}\n"
        f"Path={_valor(Path.home() if getattr(sys, 'frozen', False) else ROOT)}\nIcon=pixeldigest\nTerminal=false\n"
        "Categories=Office;\nStartupNotify=false\nStartupWMClass=pixeldigest\n", encoding="utf-8")
    return destino


def inicio_automatico():
    return sys.platform.startswith("linux") and atalho(True).exists()


def definir_inicio_automatico(ligar):
    if ligar:
        instalar(automatico=True)
    else:
        atalho(True).unlink(missing_ok=True)


def programa_notificacao():
    if not sys.platform.startswith("linux"):
        return None
    programa = shutil.which("notify-send")
    local = ROOT / ".venv/native/usr/bin/notify-send"
    return programa or (str(local) if local.is_file() and os.access(local, os.X_OK) else None)


def disponivel():
    return sys.platform == "win32" or programa_notificacao() is not None


def notificar(titulo, texto, prioridade=3):
    if sys.platform == "win32":
        from .bandeja import notificar as windows_notificar
        return windows_notificar(titulo,texto)
    programa = programa_notificacao()
    if not programa:
        raise RuntimeError("Instale notify-send (libnotify-bin no Ubuntu/Pop!_OS).")
    subprocess.run(
        [programa, "--app-name=PixelDigest", "--icon=office-calendar",
         "--urgency=" + ("critical" if prioridade >= 4 else "normal"),
         "--", titulo[:256], html.escape(texto[:3500])],
        check=True, timeout=10, capture_output=True)


def abrir_pasta(caminho):
    pasta=Path(caminho).resolve()
    if sys.platform=='win32':
        os.startfile(str(pasta))
    else:
        env=os.environ.copy()
        if getattr(sys,'frozen',False):
            original=env.pop('LD_LIBRARY_PATH_ORIG',None)
            if original is None:env.pop('LD_LIBRARY_PATH',None)
            else:env['LD_LIBRARY_PATH']=original
        subprocess.Popen(['xdg-open',str(pasta)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
