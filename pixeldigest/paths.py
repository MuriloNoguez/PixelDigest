"""Recursos imutáveis e arquivos pessoais possuem donos e diretórios distintos."""
import os
from pathlib import Path
import sys


def diretorios(*, frozen=None, plataforma=None, ambiente=None, home=None, projeto=None):
    frozen = getattr(sys, 'frozen', False) if frozen is None else frozen
    plataforma = sys.platform if plataforma is None else plataforma
    ambiente = os.environ if ambiente is None else ambiente
    home = Path.home() if home is None else Path(home)
    projeto = Path(__file__).resolve().parent.parent if projeto is None else Path(projeto)
    override = ambiente.get('PIXELDIGEST_HOME')
    if override:
        raiz = Path(override).expanduser().resolve()
        return raiz, raiz/'data'
    if not frozen:
        # Compatibilidade com o checkout existente; nenhuma mudança automática de dados.
        return projeto, projeto/'data'
    if plataforma == 'win32':
        base = Path(ambiente.get('LOCALAPPDATA') or home/'AppData/Local')/'PixelDigest'
        return base, base/'data'
    def xdg(nome, padrao):
        caminho = Path(ambiente.get(nome) or home/padrao)
        return caminho if caminho.is_absolute() else home/padrao
    return xdg('XDG_CONFIG_HOME','.config')/'pixeldigest', xdg('XDG_DATA_HOME','.local/share')/'pixeldigest'


def comando_app():
    if getattr(sys, 'frozen', False):
        return [os.environ.get('APPIMAGE') or sys.executable]
    return [sys.executable, '-m', 'pixeldigest']
