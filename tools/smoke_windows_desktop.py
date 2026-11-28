"""Exercita widgets Win32 e bandeja no runner Windows, sem contas ou rede."""
import copy
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from types import SimpleNamespace
import pygame
from pixeldigest import config,widgets_desktop
from pixeldigest.sistema import Medidas
from pixeldigest.bandeja import Bandeja
from pixeldigest.ui.widget_windows import GerenciadorWindows

if sys.platform!='win32':
    raise SystemExit('Execute com Python Windows')
pygame.init()
c=copy.deepcopy(config.PADRAO);c['demo']=True
c['widgets']={'configurado':True,'instancias':[widgets_desktop.novo('relogio'),widgets_desktop.novo('cpu',1)]}
m=SimpleNamespace(cfg=c,sistema=SimpleNamespace(medidas=Medidas(cpu=35,ram=50)),clima=None,resumo=None,
                  central=SimpleNamespace(pausado_ate=0))
g=GerenciadorWindows(c,m);b=Bandeja()
try:
    b.iniciar(m)
    for _ in range(30):
        for e in pygame.event.get():g.evento(e)
        g.bombear();b.bombear(m);time.sleep(.05)
    assert len(g.janelas)==2 and b.ativa
    assert all(j['janela'].handle for j in g.janelas)
    g.mover(g.janelas[0],90,150)
    assert g.janelas[0]['pos']==[90,150]
    b.acoes.put(('pausar',3600));b.bombear(m)
    assert m.central.pausado_ate>time.time()
    b.acoes.put(('pausar',0));b.bombear(m)
    assert m.central.pausado_ate==0
    print('PASS: widgets Win32, bandeja, movimento e pausa de avisos.')
finally:
    b.encerrar();g.encerrar();pygame.quit()
