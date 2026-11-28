"""Importação inicial com cópia, sem apagar a pasta antiga ou sobrescrever perfis."""
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import os

import yaml
from . import config


def importar(origem):
    origem=Path(origem).expanduser().resolve()
    destino=config.ARQ_CONFIG.parent.resolve()
    dados=config.DATA.resolve()
    if origem==destino:
        return 'Os dados já estão nesta pasta; nada foi alterado.'
    marcador=destino/'importacao-legado.json'
    if marcador.exists():
        registro=json.loads(marcador.read_text())
        if registro.get('origem')==str(origem):
            return 'Esta pasta já foi importada; o perfil atual foi preservado.'
    if not (origem/'config.yaml').is_file():
        raise config.ConfigError('Selecione a pasta antiga que contém config.yaml')
    aninhado=dados.is_relative_to(destino)
    alvos=[destino] if aninhado else [destino,dados]
    if any(p.exists() and any(p.iterdir()) for p in alvos):
        raise config.ConfigError('O perfil de destino já contém arquivos. Use Backup nas Configurações para importar com revisão.')
    for p in alvos:
        p.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix='.pixeldigest-import-',dir=destino.parent))
    stagedata=stage/dados.relative_to(destino) if aninhado else Path(tempfile.mkdtemp(prefix='.pixeldigest-data-',dir=dados.parent))
    stagedata.mkdir(parents=True,exist_ok=True)
    concluidos=[]
    pares=[(stage,destino)] if aninhado else [(stage,destino),(stagedata,dados)]
    try:
        def copiar(fonte,alvo):
            if fonte.is_symlink():
                raise config.ConfigError('A pasta antiga contém links simbólicos; use o backup do app para importar com segurança')
            alvo.parent.mkdir(parents=True,exist_ok=True)
            if fonte.suffix=='.sqlite3':
                with sqlite3.connect(fonte.as_uri()+'?mode=ro',uri=True) as entrada, sqlite3.connect(alvo) as saida:
                    entrada.backup(saida)
            else:
                shutil.copyfile(fonte,alvo)
            if os.name=='posix':
                alvo.chmod(0o600)
        for nome in ('.env','config.yaml'):
            if (origem/nome).is_file():
                copiar(origem/nome,stage/nome)
        for pasta,alvo in [('tokens',stage/'tokens'),('data',stagedata)]:
            if (origem/pasta).is_symlink():
                raise config.ConfigError('A pasta antiga contém links simbólicos')
            for f in (origem/pasta).rglob('*'):
                if f.is_file() and f.suffix in {'.json','.sqlite3','.log'}:
                    copiar(f,alvo/f.relative_to(origem/pasta))
        bruto=yaml.safe_load((stage/'config.yaml').read_text())
        if not isinstance(bruto,dict):
            raise config.ConfigError('A configuração antiga não é um objeto YAML válido')
        bruto.setdefault('configuracao_concluida',True)
        bruto=config._mesclar(config.PADRAO,bruto)
        # Os arquivos OAuth relativos são resolvidos na pasta de configuração instalada.
        for emp in bruto['empresas']:
            for con in emp.get('conectores',[]):
                cred=con.get('credenciais')
                if cred:
                    arquivo=(origem/Path(cred).expanduser()).resolve()
                    if arquivo.is_relative_to(origem/'tokens'):
                        con['credenciais']=str(destino/'tokens'/arquivo.relative_to(origem/'tokens'))
                    else:
                        con['credenciais']=str(arquivo)
        config.gravar_atomico(stage/'config.yaml',yaml.safe_dump(bruto,allow_unicode=True,sort_keys=False))
        rascunho=stagedata/'config-rascunho.json'
        if rascunho.exists():
            # O rascunho antigo permanece na origem; não substitui a configuração aplicada.
            rascunho.unlink()
        config.gravar_atomico(stage/'importacao-legado.json',json.dumps({'origem':str(origem),'dados':str(dados)}))
        for temporario,final in pares:
            if final.exists():
                final.rmdir()  # somente diretórios vazios, verificados novamente pelo SO
            temporario.replace(final)
            concluidos.append((temporario,final))
        return 'Configuração, tokens e histórico copiados. A pasta antiga foi preservada.'
    except Exception:
        for temporario,final in reversed(concluidos):
            final.replace(temporario)
        raise
    finally:
        for temporario,_ in pares:
            if temporario.exists():
                shutil.rmtree(temporario)
