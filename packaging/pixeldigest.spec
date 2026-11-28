# Apenas arquivos públicos explicitamente incluídos. Nunca collect_tree(ROOT).
import os
from pathlib import Path
import sys

ROOT = Path(SPECPATH).parent
linux = sys.platform.startswith('linux')
pathex = [str(ROOT)]
if linux:
    # Exponha apenas GI e cairo, sem misturar pacotes Python antigos do sistema.
    bindings=ROOT/'build/gi-bindings'
    bindings.mkdir(parents=True,exist_ok=True)
    for nome in ('gi','cairo'):
        alvo=bindings/nome
        origem=Path('/usr/lib/python3/dist-packages')/nome
        if origem.exists() and not alvo.exists():
            alvo.symlink_to(origem,target_is_directory=True)
    for nome in ('PyGObject-3.48.2.egg-info','pycairo-1.25.1.egg-info'):
        origem=Path('/usr/lib/python3/dist-packages')/nome
        alvo=bindings/nome
        if origem.exists() and not alvo.exists():
            alvo.symlink_to(origem,target_is_directory=True)
    # Versões dos metadados variam entre distribuições.
    for padrao in ('PyGObject-*.egg-info','pygobject-*.dist-info','pycairo-*.egg-info','pycairo-*.dist-info'):
        for origem in Path('/usr/lib/python3/dist-packages').glob(padrao):
            alvo=bindings/origem.name
            if not alvo.exists():
                alvo.symlink_to(origem,target_is_directory=origem.is_dir())
    pathex.append(str(bindings))
hidden = ['gi.repository.Gtk', 'gi.repository.Gdk', 'gi.repository.GdkPixbuf',
          'gi.repository.GLib', 'gi.repository.GIRepository', 'gi.repository.GtkLayerShell','gi.repository.AyatanaAppIndicator3'] if linux else ['pystray._win32']
# Licenças públicas das dependências da bandeja e das imagens.
from importlib.metadata import distribution
licencas=[]
for pacote in ('pystray','Pillow'):
    dist=distribution(pacote)
    for entrada in dist.files or []:
        nome=entrada.name.upper()
        if nome.startswith(('LICENSE','COPYING','NOTICE')) and '..' not in entrada.parts:
            arquivo=dist.locate_file(entrada)
            if arquivo.is_file():
                destino='licenses/'+pacote+'/'+('/'.join(entrada.parts[-2:-1]) if len(entrada.parts)>1 else '')
                licencas.append((str(arquivo),destino))
a = Analysis(
    [str(ROOT/'packaging/entry.py')], pathex=pathex,
    binaries=[], datas=[(str(ROOT/'pixeldigest/ui/fontes'), 'pixeldigest/ui/fontes'),
                        (str(ROOT/'.env.example'), '.'),
                        (str(ROOT/'packaging/assets/pixeldigest.png'), '.')] + licencas,
    hiddenimports=hidden, hookspath=[str(ROOT/'packaging/hooks')],
    hooksconfig={'gi': {'icons': [], 'themes': ['Adwaita'], 'languages': ['pt_BR','en_GB'],
                         'module-versions': {'Gtk':'3.0','Gdk':'3.0','GtkLayerShell':'0.1','GIRepository':'2.0'}}},
    excludes=['sitecustomize','pytest','IPython','matplotlib','numpy','pandas','torch'] + ([] if linux else ['gi']),
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='PixelDigest',
          debug=False, strip=False, upx=False, console=linux,
          icon=str(ROOT/'packaging/assets/pixeldigest.ico') if not linux else None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='PixelDigest')
