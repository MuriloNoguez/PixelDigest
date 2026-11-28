"""Diagnóstico sem rede, tokens ou conteúdo de mensagens."""
from pathlib import Path
import sys
from . import config
from .version import __version__


def coletar():
    resultado={'versao':__version__,'executavel':bool(getattr(sys,'frozen',False)),
               'plataforma':sys.platform,'pasta_config':str(config.ARQ_CONFIG.parent),
               'pasta_dados':str(config.DATA)}
    pasta=Path(__file__).resolve().parent/'ui/fontes'
    resultado['fontes_ok']=all((pasta/f).is_file() for f in ('NotoSans-Regular.ttf','Silkscreen-Regular.ttf'))
    if sys.platform.startswith('linux'):
        try:
            from .ui.widget_area import carregar_gtk
            _,Gdk,*_=carregar_gtk()
            resultado['widgets']=bool(Gdk.Display.get_default())
            resultado['widgets_detalhe']='Suporte disponível' if resultado['widgets'] else 'Sem sessão gráfica'
        except config.ConfigError as exc:
            resultado.update(widgets=False,widgets_detalhe=str(exc))
    elif sys.platform=="win32":
        from .ui.widget_windows import monitores
        resultado.update(widgets=bool(monitores()),widgets_detalhe="Win32; fixação no desktop depende do host oferecido pelo Explorer")
    else:
        resultado.update(widgets=False,widgets_detalhe='Widgets nativos disponíveis no Linux e Windows')
    return resultado
