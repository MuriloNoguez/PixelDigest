"""Widget na camada da área de trabalho: Wayland/layer-shell ou desktop X11."""
import ctypes
import json
import logging
import os
from pathlib import Path
import sys

from .. import config

log = logging.getLogger(__name__)


def carregar_gtk(exigir_camada=True):
    if not sys.platform.startswith("linux"):
        raise config.ConfigError("O widget integrado à área de trabalho está disponível no Linux. Use o painel neste sistema.")
    try:
        try:
            import gi
        except ImportError:
            # PyGObject acompanha o Python da distribuição (mesma versão/ABI da venv).
            sys.path.append("/usr/lib/python3/dist-packages")
            import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import Gtk, Gdk, GdkPixbuf, GLib
        GLib.set_prgname("pixeldigest")
        layer = None
        if os.getenv("WAYLAND_DISPLAY") and exigir_camada:
            gi.require_version("GIRepository", "2.0")
            from gi.repository import GIRepository
            # Também aceita dependências extraídas localmente, sem sudo.
            native = config.ROOT / ".venv/native/usr/lib"
            for biblioteca in native.glob("*/libgtk-layer-shell.so.0"):
                ctypes.CDLL(str(biblioteca.resolve()), mode=ctypes.RTLD_GLOBAL)
            for pasta in native.glob("*/girepository-1.0"):
                GIRepository.Repository.prepend_search_path(str(pasta.resolve()))
            gi.require_version("GtkLayerShell", "0.1")
            from gi.repository import GtkLayerShell
            if not GtkLayerShell.is_supported():
                raise config.ConfigError("Seu compositor Wayland não oferece layer-shell. O painel continua disponível.")
            layer = GtkLayerShell
        return Gtk, Gdk, GdkPixbuf, GLib, layer
    except (ImportError, ValueError, OSError) as exc:
        raise config.ConfigError("Faltam dependências do widget Linux. Execute tools/preparar-widget-linux.sh e tente novamente.") from exc


def carregar_posicao():
    try:
        d = json.loads((config.DATA / "widget-posicao.json").read_text())
        return max(0, int(d["x"])), max(0, int(d["y"]))
    except (OSError, ValueError, TypeError, KeyError):
        return 32, 80


def salvar_posicao(x, y):
    config.gravar_atomico(config.DATA / "widget-posicao.json", json.dumps({"x": int(x), "y": int(y)}))


def configurar_camada(janela, Gdk, layer, x, y):
    janela.set_decorated(False)
    janela.set_resizable(False)
    janela.set_skip_taskbar_hint(True)
    janela.set_skip_pager_hint(True)
    if layer:
        layer.init_for_window(janela)
        layer.set_namespace(janela, "pixeldigest-desktop-widget")
        layer.set_layer(janela, layer.Layer.BOTTOM)
        layer.set_anchor(janela, layer.Edge.TOP, True)
        layer.set_anchor(janela, layer.Edge.LEFT, True)
        layer.set_margin(janela, layer.Edge.LEFT, x)
        layer.set_margin(janela, layer.Edge.TOP, y)
        layer.set_exclusive_zone(janela, 0)
        layer.set_keyboard_mode(janela, layer.KeyboardMode.ON_DEMAND)
    else:
        janela.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
        janela.set_keep_below(True)
        janela.stick()
        janela.move(x, y)


class Gerenciador:
    def __init__(self, cfg, motor):
        self.Gtk, self.Gdk, self.Pixbuf, self.GLib, self.layer = carregar_gtk()
        self.cfg, self.motor = cfg, motor
        self.janelas = []
        self.assinatura = None
        self.solicitar = lambda aba=None: None
        try:
            self.sincronizar(cfg, motor)
        except Exception:
            for estado in self.janelas:
                estado['janela'].destroy()
            raise
        self.timer = self.GLib.timeout_add(500, self.atualizar)

    def sincronizar(self, cfg, motor):
        from .. import widgets_desktop as modelos
        self.cfg, self.motor = cfg, motor
        definicoes = modelos.instancias(cfg)
        assinatura = json.dumps(definicoes, sort_keys=True)
        if assinatura == self.assinatura:
            return
        self.assinatura = assinatura
        for estado in self.janelas:
            estado['janela'].destroy()
        self.janelas = []
        for w in definicoes:
            self.criar(w)
        self.atualizar()

    def criar(self, w):
        from .. import widgets_desktop as modelos
        Gtk, Gdk, layer = self.Gtk, self.Gdk, self.layer
        display = Gdk.Display.get_default()
        if display is None:
            raise config.ConfigError("Nenhuma sessão gráfica disponível para os widgets.")
        x, y, indice = modelos.posicao(w, self.cfg['demo'])
        indice = min(indice, max(0, display.get_n_monitors()-1))
        monitor = display.get_monitor(indice)
        geo = monitor.get_geometry()
        largura, altura = modelos.tamanho(w)
        x, y = min(x, max(0, geo.width-largura)), min(y, max(0, geo.height-altura))
        janela = Gtk.Window(title='PixelDigest · ' + dict(modelos.MODELOS)[w['tipo']])
        from .identidade import arquivo_icone
        icone=arquivo_icone()
        if icone:
            janela.set_icon_from_file(str(icone))
        janela.set_default_size(largura, altura)
        configurar_camada(janela, Gdk, layer, x, y)
        if layer:
            layer.set_monitor(janela, monitor)
        else:
            janela.move(geo.x+x, geo.y+y)
        imagem = Gtk.Image()
        eventos = Gtk.EventBox()
        eventos.add(imagem)
        eventos.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        janela.add(eventos)
        estado = {'janela':janela,'imagem':imagem,'widget':w,'pos':[x,y], 'monitor':indice,
                  'geo':geo,'tamanho':(largura,altura),'arraste':None}
        self.janelas.append(estado)
        def pressionar(_, ev):
            if ev.button == 1 and ev.y < 34 and not w.get('travado'):
                estado['arraste'] = (ev.x,ev.y)
            elif ev.button == 3:
                menu = Gtk.Menu()
                def adicionar(texto, acao, pai=menu):
                    item=Gtk.MenuItem(label=texto)
                    item.connect('activate',lambda _, f=acao:f())
                    pai.append(item)
                    return item
                adicionar('Abrir painel',lambda:self.solicitar(None))
                adicionar('Personalizar widgets',lambda:self.solicitar(6))
                posicoes=Gtk.Menu()
                item=Gtk.MenuItem(label='Posicionar na tela')
                item.set_submenu(posicoes)
                menu.append(item)
                nomes=['Superior esquerdo','Superior centro','Superior direito','Centro esquerdo','Centro','Centro direito','Inferior esquerdo','Inferior centro','Inferior direito']
                for i,nome in enumerate(nomes):
                    adicionar(nome,lambda i=i:self.ancorar(estado,i),posicoes)
                adicionar('Encerrar PixelDigest',self.sair)
                menu.show_all()
                menu.popup_at_pointer(ev)
            return True
        def mover(_,ev):
            if estado['arraste']:
                ox,oy=estado['arraste']
                self.mover(estado,estado['pos'][0]+ev.x-ox,estado['pos'][1]+ev.y-oy)
            return True
        def soltar(_,ev):
            if ev.button==1 and estado['arraste']:
                estado['arraste']=None
                self.salvar(estado)
            return True
        def tecla(_,ev):
            if ev.keyval==Gdk.KEY_F8:
                self.solicitar(None)
            elif ev.keyval==Gdk.KEY_F10:
                self.solicitar(6)
            return False
        eventos.connect('button-press-event',pressionar)
        eventos.connect('motion-notify-event',mover)
        eventos.connect('button-release-event',soltar)
        janela.connect('key-press-event',tecla)
        janela.show_all()

    def mover(self, estado, x, y):
        geo=estado['geo']
        largura,altura=estado['tamanho']
        estado['pos'][:]=[max(0,min(max(0,geo.width-largura),int(x))),max(0,min(max(0,geo.height-altura),int(y)))]
        x,y=estado['pos']
        if self.layer:
            self.layer.set_margin(estado['janela'],self.layer.Edge.LEFT,x)
            self.layer.set_margin(estado['janela'],self.layer.Edge.TOP,y)
        else:
            estado['janela'].move(geo.x+x,geo.y+y)

    def salvar(self, estado):
        from .. import widgets_desktop as modelos
        if not self.cfg['demo']:
            modelos.salvar_posicao(estado['widget'],*estado['pos'],estado['monitor'])

    def ancorar(self, estado, ancora):
        from .. import widgets_desktop as modelos
        if estado['widget'].get('travado'):
            return
        geo=estado['geo']
        self.mover(estado,*modelos.ancorar(ancora,(geo.width,geo.height),estado['tamanho']))
        self.salvar(estado)

    def atualizar(self):
        import pygame
        from .widget_modelos import desenhar
        try:
            for estado in self.janelas:
                s=desenhar(estado['widget'],self.motor)
                largura,altura=s.get_size()
                dados=self.GLib.Bytes.new(pygame.image.tobytes(s,'RGB'))
                pixbuf=self.Pixbuf.Pixbuf.new_from_bytes(dados,self.Pixbuf.Colorspace.RGB,False,8,largura,altura,largura*3)
                estado['imagem'].set_from_pixbuf(pixbuf)
        except Exception:
            log.exception('Falha ao atualizar widgets')
        return True

    def sair(self):
        self.solicitar('sair')

    def encerrar(self):
        self.GLib.source_remove(self.timer)
        for estado in self.janelas:
            estado['janela'].destroy()
        self.janelas=[]


_gerenciador = None


def sincronizar(cfg, motor, solicitar):
    global _gerenciador
    from ..widgets_desktop import instancias
    if _gerenciador is None and instancias(cfg):
        if sys.platform=="win32":
            from .widget_windows import GerenciadorWindows
            _gerenciador=GerenciadorWindows(cfg,motor)
        else:
            _gerenciador = Gerenciador(cfg,motor)
    if _gerenciador:
        _gerenciador.solicitar = solicitar
        _gerenciador.sincronizar(cfg,motor)
    return _gerenciador


def tratar_evento(evento):
    if _gerenciador and sys.platform=="win32":
        return _gerenciador.evento(evento)
    return False


def bombear():
    if _gerenciador and sys.platform=="win32":
        _gerenciador.bombear()
        return
    if _gerenciador:
        while _gerenciador.Gtk.events_pending():
            _gerenciador.Gtk.main_iteration_do(False)


def encerrar():
    global _gerenciador
    if _gerenciador:
        _gerenciador.encerrar()
        _gerenciador=None


def rodar(cfg, motor, demo_forcado=False):
    """Loop compartilhado de widgets e bandeja, sem recriar o motor."""
    import pygame
    import queue
    import time
    from .. import bandeja
    cfg['tela']['widget']=True
    resultado={'painel':False,'aba':None,'pronto':False}
    def solicitar(aba=None):
        resultado.update(pronto=True,painel=aba!='sair',aba=aba if isinstance(aba,int) else None)
    g=sincronizar(cfg,motor,solicitar)
    if not g or not g.janelas:
        raise config.ConfigError('Adicione e ative um widget em Configurações > Widgets.')
    while not resultado['pronto']:
        bombear()
        for evento in pygame.event.get():
            tratar_evento(evento)
            if evento.type==pygame.KEYDOWN and evento.key==pygame.K_F8:
                solicitar()
        b=bandeja.atual()
        if b:
            for acao,valor in b.bombear(motor):
                solicitar('sair' if acao=='sair' else valor if acao=='config' else None)
        try:
            while True:motor.eventos.get_nowait()
        except queue.Empty:pass
        time.sleep(.03)
    return resultado['painel'],resultado['aba']


def listar_telas():
    if sys.platform=="win32":
        from .widget_windows import monitores
        return [(i,f"Tela {i+1} · {g[2]} x {g[3]}") for i,g in enumerate(monitores())]
    try:
        _, Gdk, *_ = carregar_gtk()
        display = Gdk.Display.get_default()
        return [(i, f"Tela {i+1} · {display.get_monitor(i).get_geometry().width} x {display.get_monitor(i).get_geometry().height}")
                for i in range(display.get_n_monitors())]
    except (config.ConfigError, AttributeError):
        return [(0, "Tela principal")]
