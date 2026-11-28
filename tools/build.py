"""Build local por plataforma: bundle, .deb, AppImage ou setup Windows."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
import runpy
VERSION=runpy.run_path(str(ROOT/'pixeldigest/version.py'))['__version__']
PLATAFORMA='windows' if sys.platform=='win32' else 'linux'
BUNDLE_ROOT=ROOT/'dist/bundle'/PLATAFORMA
BUNDLE=BUNDLE_ROOT/'PixelDigest'


def executar(args, **kw):
    subprocess.run([str(a) for a in args], cwd=ROOT, check=True, **kw)


def verificar_bundle(bundle):
    # Falha fechada: diretórios de perfis nunca fazem parte do instalador.
    proibidos={'.env','config.yaml','config-rascunho.json','notificacoes.sqlite3'}
    for p in bundle.rglob('*'):
        if p.name in proibidos or 'tokens' in p.relative_to(bundle).parts:
            raise RuntimeError(f'Arquivo privado indevido no bundle: {p.name}')
    for fonte in ('NotoSans-Regular.ttf','Silkscreen-Regular.ttf'):
        if not (bundle/'_internal/pixeldigest/ui/fontes'/fonte).is_file():
            raise RuntimeError('Fonte não incluída no executável')


def bundle_build():
    ambiente=os.environ.copy()
    if sys.platform.startswith('linux'):
        nativo=ROOT/'.venv/native/usr/lib'
        tipologias=list(nativo.glob('*/girepository-1.0'))
        bibliotecas=[p.parent for p in nativo.glob('*/libgtk-layer-shell.so.0')]
        if tipologias:
            ambiente['GI_TYPELIB_PATH']=os.pathsep.join(map(str,tipologias))
        if bibliotecas:
            ambiente['LD_LIBRARY_PATH']=os.pathsep.join(map(str,bibliotecas)) + os.pathsep + ambiente.get('LD_LIBRARY_PATH','')
    executar([sys.executable,'-m','PyInstaller','--noconfirm','--clean','--distpath',BUNDLE_ROOT,
              '--workpath',ROOT/f'build/pyinstaller-{PLATAFORMA}','packaging/pixeldigest.spec'], env=ambiente)
    verificar_bundle(BUNDLE)


def deb():
    if not sys.platform.startswith('linux'):
        raise RuntimeError('Gere o .deb no Linux')
    arquitetura={'x86_64':'amd64','aarch64':'arm64'}.get(platform.machine())
    if not arquitetura:
        raise RuntimeError('Arquitetura não suportada')
    stage=ROOT/'build/deb'
    if stage.exists():
        shutil.rmtree(stage)
    app=stage/'opt/pixeldigest'
    app.parent.mkdir(parents=True)
    shutil.copytree(BUNDLE,app)
    (stage/'usr/bin').mkdir(parents=True)
    (stage/'usr/bin/pixeldigest').symlink_to('/opt/pixeldigest/PixelDigest')
    (stage/'usr/share/applications').mkdir(parents=True)
    (stage/'usr/share/applications/pixeldigest.desktop').write_text(desktop('/opt/pixeldigest/PixelDigest'))
    icones=stage/'usr/share/icons/hicolor/256x256/apps'
    icones.mkdir(parents=True)
    shutil.copy2(ROOT/'packaging/assets/pixeldigest-256.png',icones/'pixeldigest.png')
    (stage/'DEBIAN').mkdir()
    (stage/'DEBIAN/control').write_text(f'''Package: pixeldigest
Version: {VERSION}
Section: utils
Priority: optional
Architecture: {arquitetura}
Maintainer: PixelDigest
Depends: libc6 (>= 2.39), libgtk-3-0t64, libgtk-layer-shell0, libnotify-bin, libayatana-appindicator3-1
Description: Painel pessoal e widgets para a area de trabalho
 Calendario, alertas e metricas locais. Requer sessao grafica.
''')
    # Recursos ficam legíveis; nenhum arquivo de dados do usuário é instalado aqui.
    for p in stage.rglob('*'):
        if not p.is_symlink():
            p.chmod(0o755 if p.is_dir() or os.access(p,os.X_OK) else 0o644)
    executar(['dpkg-deb','--root-owner-group','--build',stage,ROOT/f'dist/pixeldigest_{VERSION}_{arquitetura}.deb'])


def desktop(exe):
    return f'''[Desktop Entry]
Type=Application
Name=PixelDigest
Comment=Widgets, agenda e alertas pessoais
Exec={exe}
Icon=pixeldigest
Terminal=false
Categories=Office;Utility;
StartupNotify=false
StartupWMClass=pixeldigest
'''


def appimage(ferramenta):
    if not sys.platform.startswith('linux'):
        raise RuntimeError('Gere AppImage no Linux')
    stage=ROOT/'build/PixelDigest.AppDir'
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(BUNDLE,stage/'usr/lib/pixeldigest')
    shutil.copy2(ROOT/'packaging/assets/pixeldigest.png',stage/'pixeldigest.png')
    (stage/'pixeldigest.desktop').write_text(desktop('PixelDigest'))
    (stage/'AppRun').write_text('#!/bin/sh\nAPPDIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"\nexec "$APPDIR/usr/lib/pixeldigest/PixelDigest" "$@"\n')
    (stage/'AppRun').chmod(0o755)
    ambiente={**os.environ,'ARCH':platform.machine()}
    executar([Path(ferramenta).resolve(),stage,ROOT/f'dist/PixelDigest-{VERSION}-{platform.machine()}.AppImage'],env=ambiente)


def checksums():
    arquivos=[p for p in (ROOT/'dist').iterdir() if p.is_file() and VERSION in p.name and p.name!='SHA256SUMS']
    (ROOT/'dist/SHA256SUMS').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in sorted(arquivos)))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--format',choices=['bundle','deb','appimage','windows'],default='bundle')
    p.add_argument('--skip-bundle',action='store_true')
    p.add_argument('--appimagetool')
    p.add_argument('--iscc',default='ISCC.exe')
    a=p.parse_args()
    if not a.skip_bundle:
        bundle_build()
    verificar_bundle(BUNDLE)
    if a.format=='deb':
        deb()
    elif a.format=='appimage':
        if not a.appimagetool:
            p.error('Informe --appimagetool com o executável oficial')
        appimage(a.appimagetool)
    elif a.format=='windows':
        if sys.platform!='win32':
            p.error('Gere o instalador Windows com Python Windows')
        executar([a.iscc, '/O'+str(ROOT/'dist'), ROOT/'packaging/windows.iss'])
    checksums()


if __name__=='__main__':
    main()
