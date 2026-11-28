"""Consulta e download explícitos de releases do próprio fork; nunca instala sozinho."""
import hashlib
import hmac
import os
from pathlib import Path
import platform
import re
import tempfile
from urllib.parse import urlsplit

import httpx

from . import config, net
from .version import __version__, REPOSITORIO


def versao(texto):
    if not re.fullmatch(r'v?\d+\.\d+\.\d+',texto):
        raise config.ConfigError('Versão da release não reconhecida')
    return tuple(map(int,texto.lstrip('v').split('.')))


def validar_url(url,tag,nome):
    versao(tag)
    if not re.fullmatch(r"[A-Za-z0-9._-]+",nome):
        raise config.ConfigError("Nome de arquivo inválido")
    p=urlsplit(url)
    esperado=f'/{REPOSITORIO}/releases/download/{tag}/{nome}'
    if p.scheme!='https' or p.netloc!='github.com' or p.path!=esperado or p.query or p.fragment:
        raise config.ConfigError('O arquivo de atualização não pertence à release esperada')


def consultar(client=None, sistema=None):
    dados=net.get_json('GitHub',f'https://api.github.com/repos/{REPOSITORIO}/releases/latest',client=client,
                       headers={'Accept':'application/vnd.github+json'},retries=1)
    tag=dados.get('tag_name','')
    versao(tag)
    sistema=sistema or platform.system()
    arquitetura=platform.machine().lower()
    if arquitetura not in {'amd64','x86_64'}:
        raise config.ConfigError('Use a página de releases para escolher a versão da sua arquitetura')
    extensao='.exe' if sistema=='Windows' else '.AppImage' if os.getenv('APPIMAGE') else '.deb'
    assets=dados.get('assets',[])
    arquivo=next((a for a in assets if a.get('name','').endswith(extensao)),None)
    hashes=next((a for a in assets if a.get('name')=='SHA256SUMS'),None)
    if not arquivo or not hashes:
        raise config.ConfigError('A release não possui instalador e hashes para este sistema')
    for a in (arquivo,hashes):
        if not re.fullmatch(r'[A-Za-z0-9._-]+',a['name']):
            raise config.ConfigError('Nome de arquivo inválido na release')
        validar_url(a.get('browser_download_url',''),tag,a['name'])
    return {'tag':tag,'nova':versao(tag)>versao(__version__),'notas':str(dados.get('body') or '')[:5000],
            'url':f'https://github.com/{REPOSITORIO}/releases/tag/{tag}',
            'arquivo':arquivo,'hashes':hashes}


def baixar(release,pasta=None,client=None):
    pasta=Path(pasta or config.DATA/'downloads')
    pasta.mkdir(parents=True,exist_ok=True)
    arquivo,hashes=release['arquivo'],release['hashes']
    for a in (arquivo,hashes):
        validar_url(a['browser_download_url'],release['tag'],a['name'])
    proprio=client is None
    c=client or httpx.Client(timeout=30,follow_redirects=True)
    temporario=None
    try:
        def validar_resposta(r):
            r.raise_for_status()
            if r.url.scheme!='https' or r.url.host not in {'github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'}:
                raise config.ConfigError('Redirecionamento inesperado no download')
        r=c.get(hashes['browser_download_url'],follow_redirects=True)
        validar_resposta(r)
        if len(r.content)>1024*1024:
            raise config.ConfigError('Arquivo de hashes muito grande')
        esperado=None
        for linha in r.text.splitlines():
            partes=linha.split()
            if len(partes)==2 and partes[1].lstrip('*')==arquivo['name'] and re.fullmatch(r'[a-fA-F0-9]{64}',partes[0]):
                esperado=partes[0].lower()
        if not esperado:
            raise config.ConfigError('Hash do instalador não encontrado')
        digest=hashlib.sha256();total=0
        with tempfile.NamedTemporaryFile(dir=pasta,delete=False) as f:
            temporario=Path(f.name)
            with c.stream('GET',arquivo['browser_download_url'],follow_redirects=True) as resposta:
                validar_resposta(resposta)
                for bloco in resposta.iter_bytes():
                    total+=len(bloco)
                    if total>512*1024*1024:
                        raise config.ConfigError('O instalador ultrapassa o limite de 512 MiB')
                    f.write(bloco);digest.update(bloco)
        if not hmac.compare_digest(digest.hexdigest(),esperado):
            raise config.ConfigError('O hash do arquivo não confere; download descartado')
        destino=pasta/arquivo['name']
        temporario.replace(destino);temporario=None
        if destino.name.endswith(".AppImage") and os.name=="posix":
            destino.chmod(0o700)
        return str(destino)
    except httpx.HTTPError as exc:
        raise config.ConfigError('Não foi possível baixar a atualização; tente novamente') from exc
    finally:
        if temporario:temporario.unlink(missing_ok=True)
        if proprio:c.close()
