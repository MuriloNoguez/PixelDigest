"""Menu da sessão: chamadas de UI voltam ao loop principal pela fila."""
import ctypes
import logging
import os
from pathlib import Path
import queue
import sys
import time

log=logging.getLogger(__name__)
_atual=None


class Bandeja:
    def __init__(self):
        self.acoes=queue.Queue()
        self.ativa=False
        self.motor=None
        self.icone=None
        self.Gtk=None
        self.GLlib=None

    def iniciar(self,motor):
        self.motor=motor
        from .ui.identidade import arquivo_icone
        arquivo=arquivo_icone()
        if sys.platform=='win32':
            import pystray
            from PIL import Image
            self.icone=pystray.Icon('pixeldigest',Image.open(arquivo),'PixelDigest',pystray.Menu(
                pystray.MenuItem('Abrir painel',lambda:self.acoes.put(('abrir',None)),default=True),
                pystray.MenuItem('Personalizar widgets',lambda:self.acoes.put(('config',6))),
                pystray.MenuItem('Pausar avisos por uma hora',lambda:self.acoes.put(('pausar',3600))),
                pystray.MenuItem('Retomar avisos',lambda:self.acoes.put(('pausar',0))),
                pystray.MenuItem('Encerrar PixelDigest',lambda:self.acoes.put(('sair',None)))))
            self.icone.run_detached()
        elif sys.platform.startswith('linux'):
            from .ui.widget_area import carregar_gtk
            Gtk,_,_,GLib,_=carregar_gtk(exigir_camada=False)
            import gi
            gi.require_version('GIRepository','2.0')
            from gi.repository import GIRepository
            from . import config
            native=config.ROOT/'.venv/native/usr/lib'
            for pasta in native.glob('*/girepository-1.0'):
                GIRepository.Repository.prepend_search_path(str(pasta))
            for nome in ('libdbusmenu-glib.so.4','libdbusmenu-gtk3.so.4','libayatana-ido3-0.4.so.0','libayatana-indicator3.so.7','libayatana-appindicator3.so.1'):
                for biblioteca in native.glob('*/'+nome):
                    ctypes.CDLL(str(biblioteca),mode=ctypes.RTLD_GLOBAL)
            gi.require_version('AyatanaAppIndicator3','0.1')
            from gi.repository import AyatanaAppIndicator3 as Indicador
            self.Gtk,self.GLib=Gtk,GLib
            self.icone=Indicador.Indicator.new('pixeldigest',str(arquivo),Indicador.IndicatorCategory.APPLICATION_STATUS)
            menu=Gtk.Menu()
            for titulo,acao,valor in [('Abrir painel','abrir',None),('Personalizar widgets','config',6),
                                      ('Pausar avisos por uma hora','pausar',3600),('Retomar avisos','pausar',0),
                                      ('Encerrar PixelDigest','sair',None)]:
                item=Gtk.MenuItem(label=titulo)
                item.connect('activate',lambda _,a=acao,v=valor:self.acoes.put((a,v)))
                menu.append(item)
            menu.show_all()
            self.icone.set_menu(menu)
            self.icone.set_title('PixelDigest')
            self.icone.set_status(Indicador.IndicatorStatus.ACTIVE)
            self._Indicador=Indicador
        else:
            return
        self.ativa=True

    def bombear(self,motor):
        self.motor=motor
        if self.Gtk:
            while self.Gtk.events_pending():
                self.Gtk.main_iteration_do(False)
        resultado=[]
        while True:
            try:
                acao,valor=self.acoes.get_nowait()
            except queue.Empty:
                break
            if acao=='pausar':
                motor.central.pausado_ate=time.time()+valor if valor else 0
            else:
                resultado.append((acao,valor))
        return resultado

    def encerrar(self):
        if self.icone:
            if sys.platform=='win32':
                self.icone.stop()
            elif self.Gtk:
                self.icone.set_status(self._Indicador.IndicatorStatus.PASSIVE)
        self.ativa=False


def iniciar(motor):
    global _atual
    if motor.cfg.get('demo') or os.getenv('SDL_VIDEODRIVER')=='dummy':
        return None
    b=Bandeja()
    try:
        b.iniciar(motor)
    except (ImportError,ValueError,OSError,RuntimeError):
        log.warning('Bandeja indisponível nesta sessão; o painel e os widgets continuam disponíveis')
        return None
    _atual=b
    return b


def atual():
    return _atual


def notificar(titulo,texto):
    if not _atual or not _atual.ativa or sys.platform!='win32':
        raise RuntimeError('Abra o PixelDigest na sessão gráfica para receber avisos Windows')
    _atual.icone.notify(texto[:1500],titulo[:128])


def encerrar():
    global _atual
    if _atual:
        _atual.encerrar()
        _atual=None
