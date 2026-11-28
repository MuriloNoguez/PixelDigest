"""Instalação/desinstalação com diretórios descartáveis; não usa contas reais."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

if sys.platform!='win32':
    raise SystemExit('Execute com Python Windows')
setup=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='PixelDigestInstallSmoke-') as tmp:
    pasta=Path(tmp)
    app=pasta/'app'
    perfil=pasta/'perfil'
    perfil.mkdir()
    (perfil/'.env').write_text('MARCADOR_TESTE=preservar\n')
    env={**os.environ,'PIXELDIGEST_HOME':str(perfil),'SDL_AUDIODRIVER':'dummy'}
    subprocess.run([str(setup),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/DIR='+str(app)],check=True,timeout=120)
    executavel=app/'PixelDigest.exe'
    assert executavel.exists()
    imagem=pasta/'interface.png'
    subprocess.run([str(executavel),'--demo','--shot',str(imagem),'--clima','sol'],env=env,check=True,timeout=60)
    assert imagem.is_file()
    subprocess.run([str(app/'unins000.exe'),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART'],check=True,timeout=60)
    for _ in range(40):
        if not executavel.exists():
            break
        time.sleep(.25)
    assert not executavel.exists()
    assert (perfil/'.env').read_text()=='MARCADOR_TESTE=preservar\n'
    print('PASS: instalou, abriu a interface e desinstalou preservando o perfil.')
