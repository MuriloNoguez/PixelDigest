"""Modelos e posições persistentes das instâncias de widgets, sem dependência GTK."""
import copy
import json
import re
import uuid

from . import config

MODELOS = [('relogio', 'Relógio pixel art'), ('cpu', 'CPU'), ('ram', 'Memória RAM'),
           ('disco', 'Disco'), ('bateria', 'Bateria'), ('clima', 'Clima'),
           ('agenda', 'Agenda'), ('emails', 'E-mails importantes'), ('painel', 'Painel completo'), ('meu_dia','Meu dia')]
TAMANHOS = {'relogio': (320, 150), 'cpu': (280, 150), 'ram': (280, 150), 'disco': (280, 150),
            'bateria': (280, 150), 'clima': (320, 200), 'agenda': (360, 250), 'emails': (360, 250), 'painel': (420, 520), 'meu_dia': (380, 420)}
ESCALAS = {'pequeno': .8, 'medio': 1, 'grande': 1.4}


def novo(tipo='relogio', indice=0):
    return {'id': uuid.uuid4().hex[:12], 'tipo': tipo, 'ativo': True, 'x': 32 + (indice % 4) * 70,
            'y': 80 + (indice % 4) * 60, 'monitor': 0, 'tema': 'original', 'tamanho': 'medio', 'travado': False}


def validar(bloco):
    if not isinstance(bloco, dict) or not isinstance(bloco.get('instancias', []), list):
        raise config.ConfigError('A lista de widgets é inválida')
    lista = bloco.get('instancias', [])
    if len(lista) > 20:
        raise config.ConfigError('Use até 20 widgets ao mesmo tempo')
    ids = set()
    for w in lista:
        if not isinstance(w, dict) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', str(w.get('id', ''))):
            raise config.ConfigError('Identificador de widget inválido')
        if w['id'] in ids:
            raise config.ConfigError('Cada widget precisa de um identificador próprio')
        ids.add(w['id'])
        if w.get('tipo') not in dict(MODELOS) or w.get('tamanho', 'medio') not in ESCALAS or w.get('tema', 'original') not in {'original','floresta','ameixa'}:
            raise config.ConfigError('Modelo, tamanho ou tema de widget inválido')
        for campo in ('x', 'y', 'monitor'):
            if not isinstance(w.get(campo, 0), int) or not 0 <= w.get(campo, 0) <= (31 if campo == 'monitor' else 100000):
                raise config.ConfigError('Posição ou tela do widget inválida')


def instancias(cfg):
    bloco = cfg.get('widgets', {})
    if bloco.get('configurado'):
        return [copy.deepcopy(w) for w in bloco.get('instancias', []) if w.get('ativo', True)]
    if cfg.get('tela', {}).get('widget'):
        x, y = 32, 80
        try:
            pos = json.loads((config.DATA / 'widget-posicao.json').read_text())
            x, y = max(0, int(pos['x'])), max(0, int(pos['y']))
        except (OSError, ValueError, TypeError, KeyError):
            pass
        return [dict(novo('painel'), id='principal', x=x, y=y, tema=cfg.get('tela', {}).get('tema', 'original'))]
    return []


def _origem(w):
    return [w.get('x', 32), w.get('y', 80), w.get('monitor', 0)]


def posicao(w, demo=False):
    origem = _origem(w)
    if demo:
        return origem
    try:
        salvo = json.loads((config.DATA / 'widgets-posicoes.json').read_text())[w['id']]
        if salvo.get('origem') == origem:
            return [max(0, int(salvo['x'])), max(0, int(salvo['y'])), max(0, int(salvo['monitor']))]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return origem


def salvar_posicao(w, x, y, monitor=0):
    arquivo = config.DATA / 'widgets-posicoes.json'
    try:
        dados = json.loads(arquivo.read_text())
        if not isinstance(dados, dict):
            dados = {}
    except (OSError, ValueError):
        dados = {}
    dados[w['id']] = {'x': int(x), 'y': int(y), 'monitor': int(monitor), 'origem': _origem(w)}
    config.gravar_atomico(arquivo, json.dumps(dados))


def tamanho(w):
    largura, altura = TAMANHOS[w['tipo']]
    escala = ESCALAS.get(w.get('tamanho'), 1)
    return int(largura * escala), int(altura * escala)


def ancorar(ancora, tela, widget):
    """Coordenadas locais no monitor; mantém margem de 16 pixels."""
    coluna, linha = ancora % 3, ancora // 3
    largura, altura = tela
    w, h = widget
    return (max(0, [16, (largura - w)//2, largura - w - 16][coluna]),
            max(0, [16, (altura - h)//2, altura - h - 16][linha]))


PRESETS = {
    'trabalho': ('Trabalho', [('meu_dia',32,80),('agenda',440,80),('cpu',440,360)]),
    'monitoramento': ('Monitoramento', [('cpu',32,80),('ram',340,80),('disco',32,260),('bateria',340,260)]),
    'minimalista': ('Minimalista', [('relogio',32,80),('clima',32,260)]),
}


def aplicar_preset(cfg,nome,substituir=False):
    if nome not in PRESETS:
        raise config.ConfigError('Preset de widgets desconhecido')
    bloco=cfg.setdefault('widgets',{'configurado':True,'instancias':[]})
    itens=[] if substituir else list(bloco['instancias'])
    if len(itens)+len(PRESETS[nome][1])>20:
        raise config.ConfigError('O conjunto ultrapassa o limite de 20 widgets')
    for tipo,x,y in PRESETS[nome][1]:
        item=novo(tipo,len(itens));item.update(x=x,y=y);itens.append(item)
    bloco.update(configurado=True,instancias=itens)
    cfg['tela']['manter_ativo']=True
    return itens
