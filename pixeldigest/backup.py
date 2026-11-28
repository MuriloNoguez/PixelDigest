"""Exportação/restauração local. Segredos somente com criptografia autenticada."""
import base64
import copy
import json
import os
from pathlib import Path

from . import config

CABECALHO = b'PIXELDIGEST-BACKUP-1\n'


def _fernet(senha, salt):
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    chave = Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(senha.encode())
    return Fernet(base64.urlsafe_b64encode(chave))


def exportar(destino, cfg, segredos=None, senha='', incluir_segredos=False):
    if incluir_segredos and len(senha) < 12:
        raise config.ConfigError('Use uma senha com pelo menos 12 caracteres para incluir credenciais')
    if Path(destino).expanduser().exists():
        raise config.ConfigError('O arquivo já existe; escolha outro nome para preservar o backup anterior')
    limpo = copy.deepcopy(cfg)
    if not incluir_segredos:
        def limpar(valor):
            if isinstance(valor, dict):
                for chave in list(valor):
                    if chave.lower() in {'token', 'password', 'senha', 'client_secret', 'api_key', 'access_token', 'refresh_token'}:
                        valor.pop(chave)
                    else:
                        limpar(valor[chave])
            elif isinstance(valor, list):
                for filho in valor:
                    limpar(filho)
        limpar(limpo)
    from .widgets_desktop import posicao
    for w in limpo.get('widgets', {}).get('instancias', []):
        w['x'], w['y'], w['monitor'] = posicao(w, cfg.get('demo', False))
    tokens = {}
    for empresa in limpo.get('empresas', []):
        for con in empresa.get('conectores', []):
            # Caminhos de credenciais não são portáteis e podem apontar para fora do projeto.
            if con.get('tipo') == 'gmail':
                con['credenciais'] = ''
                conta = str(con.get('conta', 'padrao'))
                if incluir_segredos and conta.replace('_','').replace('-','').isalnum():
                    arquivo = config.TOKENS / f'google-{conta}.json'
                    if arquivo.is_file():
                        tokens[conta] = json.loads(arquivo.read_text())
    dados = {'versao': 1, 'cfg': limpo}
    if incluir_segredos:
        dados.update(segredos=segredos or {}, tokens=tokens)
    corpo = json.dumps(dados, ensure_ascii=False).encode()
    if incluir_segredos:
        salt = os.urandom(16)
        corpo = CABECALHO + salt + _fernet(senha, salt).encrypt(corpo)
    config.gravar_atomico(Path(destino).expanduser(), corpo.decode() if not incluir_segredos else base64.b64encode(corpo).decode())
    return 'Backup criptografado criado.' if incluir_segredos else 'Backup das configurações criado, sem credenciais. Contém dados pessoais como localização e nomes de contas.'


def importar(origem, senha=''):
    try:
        caminho = Path(origem).expanduser()
        if caminho.stat().st_size > 10_000_000:
            raise ValueError('arquivo grande demais')
        texto = caminho.read_text()
        criptografado = not texto.lstrip().startswith('{')
        if criptografado:
            corpo = base64.b64decode(texto, validate=True)
            if not corpo.startswith(CABECALHO):
                raise ValueError('formato desconhecido')
            salt = corpo[len(CABECALHO):len(CABECALHO)+16]
            texto = _fernet(senha, salt).decrypt(corpo[len(CABECALHO)+16:]).decode()
        dados = json.loads(texto)
        if dados.get('versao') != 1 or not isinstance(dados.get('cfg'), dict):
            raise ValueError('versão inválida')
        cfg = config._mesclar(config.PADRAO, dados['cfg'])
        config.preparar(cfg)
        segredos = dados.get('segredos', {})
        tokens = dados.get('tokens', {})
        if not criptografado and (segredos or tokens):
            raise ValueError('credenciais sem criptografia')
        if not isinstance(segredos, dict) or not all(isinstance(k, str) and isinstance(v, str) for k,v in segredos.items()):
            raise ValueError('credenciais inválidas')
        import re
        if not isinstance(tokens, dict) or any(not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', k) or not isinstance(v, dict) for k,v in tokens.items()):
            raise ValueError('tokens inválidos')
        return cfg, segredos, tokens
    except Exception as exc:
        raise config.ConfigError('Não foi possível abrir o backup. Confira o arquivo e a senha; nenhum dado foi restaurado.') from exc
