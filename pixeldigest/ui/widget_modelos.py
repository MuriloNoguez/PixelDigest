"""Desenho puro dos widgets. Todas as instâncias leem o mesmo motor."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pygame

from .. import widgets_desktop as modelos
from . import font, temas, icons


def desenhar(w, motor, agora=None):
    tema = temas.obter(w.get('tema'))
    tipo = w['tipo']
    largura, altura = modelos.TAMANHOS[tipo]
    s = pygame.Surface((largura, altura))
    s.fill(tema['fundo'])
    def texto(t, x, y, escala=2, cor=None, familia='texto', limite=None):
        t = font.cortar(str(t), limite or largura - x - 16, escala, familia)
        s.blit(font.render(t, escala, cor or tema['texto'], familia=familia), (x, y))
    agora = agora or datetime.now(ZoneInfo(motor.cfg['usuario']['fuso']))
    medidas = motor.sistema.medidas
    texto(dict(modelos.MODELOS)[tipo], 16, 8, 1, tema['suave'])
    pygame.draw.line(s, tema['ativo'], (16, 31), (largura - 16, 31))
    def relogio(y):
        t = font.render(agora.strftime('%H:%M'), 6 if largura < 350 else 7, tema['destaque'], familia='titulo')
        s.blit(t, ((largura-t.get_width())//2, y))
        texto(agora.strftime('%d/%m/%Y'), 20, y+64, 2, tema['suave'])
    def metrica(nome, valor, y=44):
        texto('Sem leitura' if valor is None else f'{valor:.0f}%', 16, y, 6 if valor is not None else 3, tema['destaque'], 'titulo' if valor is not None else 'texto')
        pygame.draw.rect(s, tema['ativo'], (16, y+64, largura-32, 8))
        if valor is not None:
            pygame.draw.rect(s, tema['destaque'], (16, y+64, int((largura-32)*max(0,min(100,valor))/100), 8))
    def clima(y):
        c = motor.clima
        if c is None:
            texto('Configure o clima no painel', 16, y, 2, tema['suave'])
            return
        s.blit(icons.clima(c.codigo, tamanho=48), (largura-66,y))
        texto(f'{c.temperatura:.0f}°C', 16,y,5,tema['destaque'], 'rotulo', largura-100)
        texto(c.cidade,16,y+56,2)
        texto(c.descricao,16,y+85,1,tema['suave'])
    if tipo == 'relogio':
        relogio(42)
    elif tipo in ('cpu','ram','disco','bateria'):
        valor = getattr(medidas, tipo)
        metrica(tipo, valor)
        if tipo == 'bateria' and valor is None:
            texto('Bateria indisponível neste PC',16,124,1,tema['suave'])
        elif tipo == 'ram':
            texto(f'{medidas.ram_usada/2**30:.1f} / {medidas.ram_total/2**30:.1f} GiB',16,124,1,tema['suave'])
        elif tipo == 'bateria':
            texto('Carregando' if medidas.carregando else 'Usando bateria',16,124,1,tema['suave'])
    elif tipo == 'clima':
        clima(48)
    elif tipo in ('agenda','emails'):
        itens = motor.resumo.itens if motor.resumo else []
        if tipo == 'agenda':
            itens = sorted([i for i in itens if i.tipo=='evento' and i.quando and i.quando >= agora], key=lambda i:i.quando)
        else:
            itens = [i for i in itens if i.tipo=='email' and i.prioridade>=2]
        if not itens:
            texto('Sem compromissos próximos' if tipo=='agenda' else 'Sem e-mails importantes',16,65,2,tema['suave'])
        for indice, item in enumerate(itens[:3]):
            y=48+indice*62
            texto(item.quando.strftime('%d/%m %H:%M') if tipo=='agenda' else item.empresa,16,y,1,tema['destaque'])
            texto(item.titulo,16,y+24,2)
    elif tipo == 'meu_dia':
        itens=motor.resumo.itens if motor.resumo else []
        compromissos=sorted([i for i in itens if i.tipo=='evento' and i.quando and i.quando>=agora],key=lambda i:i.quando)
        tarefas=[i for i in itens if i.tipo=='tarefa' and (i.quando and i.quando.date()<=agora.date() or not i.quando and i.prioridade>=2)]
        mensagens=[i for i in itens if i.tipo=='email' and i.prioridade>=2]
        y=48
        for titulo,lista in [('Próximo compromisso',compromissos),('Tarefas para hoje',tarefas),('E-mails importantes',mensagens)]:
            texto(titulo,16,y,1,tema['destaque']);y+=28
            if not lista:
                texto('Nada por aqui',16,y,2,tema['suave']);y+=36
            for item in lista[:2]:
                prefixo=item.quando.strftime('%H:%M · ') if item.tipo=='evento' else ''
                texto(prefixo+item.titulo,16,y,2);y+=32
            y+=20
    elif tipo == 'painel':
        relogio(42)
        clima(154)
        texto('CPU                  RAM                 Disco',16,290,1,tema['suave'])
        for i, valor in enumerate((medidas.cpu,medidas.ram,medidas.disco)):
            texto('—' if valor is None else f'{valor:.0f}%',16+i*133,320,3,tema['destaque'])
        itens = motor.resumo.itens if motor.resumo else []
        texto('Próximos itens',16,382,2,tema['suave'])
        for i, item in enumerate(itens[:3]):
            texto(item.titulo,16,420+i*28,1)
    destino = modelos.tamanho(w)
    return pygame.transform.scale(s, destino) if destino != s.get_size() else s
