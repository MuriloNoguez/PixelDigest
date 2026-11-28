import json
from pathlib import Path
import struct

import pytest
import yaml

from pixeldigest import config, paths
from pixeldigest.importar_dados import importar


def test_paths_instalados_ficam_fora_do_bundle(tmp_path):
    conf,data=paths.diretorios(frozen=True,plataforma='linux',ambiente={},home=tmp_path,projeto='/opt/pixeldigest')
    assert conf==tmp_path/'.config/pixeldigest'
    assert data==tmp_path/'.local/share/pixeldigest'
    conf,data=paths.diretorios(frozen=True,plataforma='win32',ambiente={'LOCALAPPDATA':str(tmp_path)},home=tmp_path)
    assert conf==tmp_path/'PixelDigest' and data==conf/'data'
    conf,_=paths.diretorios(frozen=True,plataforma='linux',ambiente={'XDG_CONFIG_HOME':'relativo'},home=tmp_path)
    assert conf==tmp_path/'.config/pixeldigest'


def test_source_preserva_layout_e_override_isola_perfil(tmp_path):
    assert paths.diretorios(frozen=False,ambiente={},projeto=tmp_path)==(tmp_path,tmp_path/'data')
    pasta=tmp_path/'perfil'
    assert paths.diretorios(frozen=True,ambiente={'PIXELDIGEST_HOME':str(pasta)})==(pasta,pasta/'data')


def test_comando_frozen_nao_precisa_de_python(monkeypatch,tmp_path):
    monkeypatch.setattr(paths.sys,'frozen',True,raising=False)
    monkeypatch.setattr(paths.sys,'executable',str(tmp_path/'PixelDigest.exe'))
    monkeypatch.delenv('APPIMAGE',raising=False)
    assert paths.comando_app()==[str(tmp_path/'PixelDigest.exe')]
    monkeypatch.setenv('APPIMAGE',str(tmp_path/'PixelDigest.AppImage'))
    assert paths.comando_app()==[str(tmp_path/'PixelDigest.AppImage')]


@pytest.fixture
def perfil(monkeypatch,tmp_path):
    origem=tmp_path/'antigo';origem.mkdir()
    destino=tmp_path/'novo'
    monkeypatch.setattr(config,'ARQ_CONFIG',destino/'config.yaml')
    monkeypatch.setattr(config,'DATA',destino/'data')
    (origem/'tokens').mkdir()
    (origem/'data').mkdir()
    (origem/'config.yaml').write_text(yaml.safe_dump({'usuario':{'nome':'Pessoa'},'empresas':[{'nome':'Pessoal','conectores':[{'tipo':'gmail','credenciais':'tokens/cliente.json'}]}]}))
    (origem/'.env').write_text("CHAVE='segredo-original'\n")
    (origem/'tokens/cliente.json').write_text('{"installed":{}}')
    (origem/'data/historico.json').write_text('{"id":1}')
    return origem,destino


def test_importacao_preserva_origem_e_nao_repete(perfil):
    origem,destino=perfil
    antes={str(p.relative_to(origem)):p.read_bytes() for p in origem.rglob('*') if p.is_file()}
    importar(origem)
    assert (destino/'.env').read_bytes()==antes['.env']
    assert (destino/'data/historico.json').exists()
    assert yaml.safe_load((destino/'config.yaml').read_text())['empresas'][0]['conectores'][0]['credenciais']==str(destino/'tokens/cliente.json')
    assert {str(p.relative_to(origem)):p.read_bytes() for p in origem.rglob('*') if p.is_file()}==antes
    (destino/'.env').write_text('novo segredo')
    importar(origem)
    assert (destino/'.env').read_text()=='novo segredo'


def test_importacao_recusa_destino_ocupado_e_links(perfil):
    origem,destino=perfil
    destino.mkdir()
    (destino/'config.yaml').write_text('preservar')
    with pytest.raises(config.ConfigError):
        importar(origem)
    assert (destino/'config.yaml').read_text()=='preservar'
    (destino/'config.yaml').unlink()
    (origem/'data/link.json').symlink_to(origem/'.env')
    with pytest.raises(config.ConfigError):
        importar(origem)
    assert not (destino/'config.yaml').exists()


def test_icone_multirresolucao_e_recursos_do_app():
    from pixeldigest.ui.identidade import arquivo_icone
    png=arquivo_icone()
    assert png and png.read_bytes().startswith(b'\x89PNG')
    ico=png.with_suffix('.ico').read_bytes()
    _,tipo,quantidade=struct.unpack('<HHH',ico[:6])
    assert tipo==1 and quantidade==7
    for i in range(quantidade):
        w,h,_,_,_,_,tamanho,offset=struct.unpack('<BBBBHHII',ico[6+16*i:22+16*i])
        assert ico[offset:offset+8]==b'\x89PNG\r\n\x1a\n'
        assert len(ico[offset:offset+tamanho])==tamanho
