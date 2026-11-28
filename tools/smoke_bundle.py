"""Verifica o executável com perfil descartável, sem rede ou contas pessoais."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def testar(executavel):
    executavel=Path(executavel).resolve()
    with tempfile.TemporaryDirectory(prefix='pixeldigest-smoke-') as tmp:
        pasta=Path(tmp)
        env={**os.environ,'PIXELDIGEST_HOME':str(pasta/'perfil'),'SDL_VIDEODRIVER':'dummy','SDL_AUDIODRIVER':'dummy'}
        subprocess.run([str(executavel),'--version'],env=env,check=True,timeout=30)
        imagem=pasta/'inicio.png'
        subprocess.run([str(executavel),'--demo','--shot',str(imagem),'--clima','sol','--hora','12:00'],env=env,check=True,timeout=60)
        if not imagem.exists() or imagem.stat().st_size<1000:
            raise RuntimeError('O executável não gerou a interface de demonstração')
        if list((pasta/'perfil/tokens').glob('*.json')):
            raise RuntimeError('O teste de demonstração criou tokens indevidos')
        print('PASS: executável iniciou e desenhou a interface com perfil isolado.')


if __name__=='__main__':
    testar(sys.argv[1])
