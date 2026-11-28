"""Widgets SDL/Win32: superfícies sem borda ou botão na barra de tarefas.

O Explorer pode oferecer um WorkerW para componentes do desktop. Quando não
oferece, mantém superfícies utilitárias abaixo dos aplicativos, sem foco automático.
"""
import ctypes
from ctypes import wintypes as w
import json
import time

import pygame

from .. import config, widgets_desktop as modelos
from .widget_modelos import desenhar


def _api():
    u=ctypes.WinDLL('user32',use_last_error=True)
    assinaturas={
        'FindWindowW':([w.LPCWSTR,w.LPCWSTR],w.HWND),
        'FindWindowExW':([w.HWND,w.HWND,w.LPCWSTR,w.LPCWSTR],w.HWND),
        'SetParent':([w.HWND,w.HWND],w.HWND),
        'GetWindowLongPtrW':([w.HWND,ctypes.c_int],ctypes.c_ssize_t),
        'SetWindowLongPtrW':([w.HWND,ctypes.c_int,ctypes.c_ssize_t],ctypes.c_ssize_t),
        'SetWindowPos':([w.HWND,w.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,w.UINT],w.BOOL),
        'ScreenToClient':([w.HWND,ctypes.POINTER(w.POINT)],w.BOOL),
        'GetCursorPos':([ctypes.POINTER(w.POINT)],w.BOOL),
        'GetAsyncKeyState':([ctypes.c_int],ctypes.c_short),
        'SetCapture':([w.HWND],w.HWND),'ReleaseCapture':([],w.BOOL),
        'CreatePopupMenu':([],w.HMENU),
        'AppendMenuW':([w.HMENU,w.UINT,ctypes.c_size_t,w.LPCWSTR],w.BOOL),
        'TrackPopupMenu':([w.HMENU,w.UINT,ctypes.c_int,ctypes.c_int,ctypes.c_int,w.HWND,ctypes.c_void_p],w.UINT),
        'DestroyMenu':([w.HMENU],w.BOOL),
    }
    for nome,(args,retorno) in assinaturas.items():
        f=getattr(u,nome);f.argtypes=args;f.restype=retorno
    return u


def monitores():
    u=_api();resultado=[]
    callback=ctypes.WINFUNCTYPE(w.BOOL,w.HMONITOR,w.HDC,ctypes.POINTER(w.RECT),w.LPARAM)
    def coletar(_,__,rect,___):
        r=rect.contents;resultado.append((r.left,r.top,r.right-r.left,r.bottom-r.top));return True
    func=callback(coletar)
    u.EnumDisplayMonitors.argtypes=[w.HDC,ctypes.c_void_p,callback,w.LPARAM]
    u.EnumDisplayMonitors.restype=w.BOOL
    u.EnumDisplayMonitors(None,None,func,0)
    return resultado or [(0,0,1280,720)]


def host_desktop(u):
    """Só usa hosts existentes; não altera o Explorer ou sua configuração."""
    achados=[]
    cb=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def enumerar(hwnd,_):
        if u.FindWindowExW(hwnd,None,'SHELLDLL_DefView',None):
            proximo=u.FindWindowExW(None,hwnd,'WorkerW',None)
            if proximo:
                achados.append(proximo)
        return True
    func=cb(enumerar)
    u.EnumWindows.argtypes=[cb,w.LPARAM];u.EnumWindows.restype=w.BOOL
    u.EnumWindows(func,0)
    return achados[0] if achados else None


class GerenciadorWindows:
    def __init__(self,cfg,motor):
        self.u=_api();self.host=host_desktop(self.u)
        self.janelas=[];self.assinatura=None;self.ultimo=0
        self.cfg,self.motor=cfg,motor
        self.solicitar=lambda aba=None:None
        self.sincronizar(cfg,motor)

    def sincronizar(self,cfg,motor):
        self.cfg,self.motor=cfg,motor
        definicoes=modelos.instancias(cfg)
        assinatura=json.dumps(definicoes,sort_keys=True)
        if assinatura==self.assinatura:
            return
        self.encerrar();self.assinatura=assinatura
        telas=monitores()
        from .identidade import arquivo_icone
        for widget in definicoes:
            x,y,monitor=modelos.posicao(widget,cfg['demo'])
            monitor=min(monitor,len(telas)-1)
            geo=telas[monitor]
            largura,altura=modelos.tamanho(widget)
            x,y=min(x,max(0,geo[2]-largura)),min(y,max(0,geo[3]-altura))
            janela=pygame.Window('PixelDigest · '+dict(modelos.MODELOS)[widget['tipo']],size=(largura,altura),
                                  position=(geo[0]+x,geo[1]+y),borderless=True,utility=True,hidden=True)
            if arquivo_icone():
                janela.set_icon(pygame.image.load(str(arquivo_icone())))
            hwnd=janela.handle
            estilos=self.u.GetWindowLongPtrW(hwnd,-20)
            self.u.SetWindowLongPtrW(hwnd,-20,(estilos|0x00000080|0x08000000)&~0x00040000)
            if self.host:
                estilo=self.u.GetWindowLongPtrW(hwnd,-16)
                self.u.SetWindowLongPtrW(hwnd,-16,(estilo|0x40000000)&~0x80000000)
                self.u.SetParent(hwnd,self.host)
            estado={'janela':janela,'widget':widget,'pos':[x,y],'monitor':monitor,'geo':geo,'hwnd':hwnd,'arraste':None}
            self.janelas.append(estado)
            self.mover(estado,x,y)
            janela.show()
            self.u.SetWindowPos(hwnd,1,0,0,0,0,0x0013)
        self.atualizar()

    def mover(self,estado,x,y):
        geo=estado['geo'];largura,altura=modelos.tamanho(estado['widget'])
        x=max(0,min(max(0,geo[2]-largura),int(x)));y=max(0,min(max(0,geo[3]-altura),int(y)))
        estado['pos'][:]=[x,y]
        ponto=w.POINT(geo[0]+x,geo[1]+y)
        if self.host:
            self.u.ScreenToClient(self.host,ctypes.byref(ponto))
        self.u.SetWindowPos(estado['hwnd'],1,ponto.x,ponto.y,largura,altura,0x0010)

    def salvar(self,estado):
        if not self.cfg['demo']:
            modelos.salvar_posicao(estado['widget'],*estado['pos'],estado['monitor'])

    def menu(self,estado):
        menu=self.u.CreatePopupMenu()
        ponto=w.POINT();self.u.GetCursorPos(ctypes.byref(ponto))
        try:
            for id_,nome in [(1,'Abrir painel'),(2,'Personalizar widgets')]+[(100+i,n) for i,n in enumerate(
                    ['Superior esquerdo','Superior centro','Superior direito','Centro esquerdo','Centro','Centro direito','Inferior esquerdo','Inferior centro','Inferior direito'])]+[(3,'Encerrar PixelDigest')]:
                self.u.AppendMenuW(menu,0,id_,nome)
            escolhido=self.u.TrackPopupMenu(menu,0x0100|0x0080,ponto.x,ponto.y,0,estado['hwnd'],None)
            if escolhido==1:self.solicitar(None)
            elif escolhido==2:self.solicitar(6)
            elif escolhido==3:self.solicitar('sair')
            elif 100<=escolhido<=108 and not estado['widget'].get('travado'):
                self.mover(estado,*modelos.ancorar(escolhido-100,estado['geo'][2:],modelos.tamanho(estado['widget'])))
                self.salvar(estado)
        finally:
            self.u.DestroyMenu(menu)

    def evento(self,evento):
        janela=getattr(evento,'window',None)
        id_=getattr(janela,'id',janela)
        estado=next((j for j in self.janelas if j['janela'].id==id_),None)
        if not estado:return False
        if evento.type==pygame.MOUSEBUTTONDOWN:
            if evento.button==3:self.menu(estado)
            elif evento.button==1 and evento.pos[1]<34*modelos.ESCALAS.get(estado['widget'].get('tamanho'),1) and not estado['widget'].get('travado'):
                ponto=w.POINT();self.u.GetCursorPos(ctypes.byref(ponto))
                estado['arraste']=(ponto.x,ponto.y,*estado['pos'])
                self.u.SetCapture(estado['hwnd'])
        return True

    def atualizar(self):
        for estado in self.janelas:
            if estado['arraste']:
                ox,oy,x,y=estado['arraste']
                ponto=w.POINT();self.u.GetCursorPos(ctypes.byref(ponto))
                self.mover(estado,x+ponto.x-ox,y+ponto.y-oy)
                if not self.u.GetAsyncKeyState(1)&0x8000:
                    self.u.ReleaseCapture();estado['arraste']=None;self.salvar(estado)
            estado['janela'].get_surface().blit(desenhar(estado['widget'],self.motor),(0,0))
            estado['janela'].flip()

    def bombear(self):
        if time.monotonic()-self.ultimo>=.5:
            self.atualizar();self.ultimo=time.monotonic()

    def encerrar(self):
        for estado in self.janelas:estado['janela'].destroy()
        self.janelas=[]
