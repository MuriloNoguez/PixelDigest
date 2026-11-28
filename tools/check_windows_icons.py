"""Confere se o EXE Windows contém as sete resoluções do ícone aprovado."""
from pathlib import Path
import sys
import pefile

exe=pefile.PE(sys.argv[1])
blocos=[]
for recurso in exe.DIRECTORY_ENTRY_RESOURCE.entries:
    if recurso.id==pefile.RESOURCE_TYPE['RT_ICON']:
        for grupo in recurso.directory.entries:
            for idioma in grupo.directory.entries:
                dados=idioma.data.struct
                blocos.append(exe.get_data(dados.OffsetToData,dados.Size))
pasta=Path(__file__).resolve().parents[1]/'packaging/assets'
for tamanho in (16,24,32,48,64,128,256):
    assert (pasta/f'pixeldigest-{tamanho}.png').read_bytes() in blocos
print('PASS: EXE Windows contém as sete resoluções do ícone PixelDigest.')
