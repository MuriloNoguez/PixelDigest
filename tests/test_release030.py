import copy
from datetime import datetime
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import httpx
import pytest

from pixeldigest import config,widgets_desktop,atualizacoes,telegram,bandeja
from pixeldigest.central import Central
from pixeldigest.connectors.todoist import TodoistConector


def cfg():return copy.deepcopy(config.PADRAO)


def test_todoist_pagina_tarefas_e_preserva_prioridades(monkeypatch):
    monkeypatch.setenv('TODOIST_TEST_TOKEN','fake-token')
    c=TodoistConector('Pessoal',{'token_env':'TODOIST_TEST_TOKEN'},cfg())
    requests=[]
    def responder(r):
        requests.append(r)
        if len(requests)==1:
            return httpx.Response(200,json={'results':[{'id':'1','content':'Pagar conta','priority':1,'due':{'date':'2020-01-01'}}],'next_cursor':'proxima'})
        return httpx.Response(200,json={'results':[{'id':'2','content':'Estudar','priority':3,'due':None}],'next_cursor':None})
    with httpx.Client(transport=httpx.MockTransport(responder)) as c.client:
        itens=c.coletar()
    assert len(itens)==2 and itens[0].prioridade==3 and itens[1].prioridade==2
    assert requests[1].url.params['cursor']=='proxima'
    assert all(r.method=='GET' and r.headers['Authorization']=='Bearer fake-token' for r in requests)


def test_telegram_acoes_autorizadas_e_offset_sem_token(tmp_path):
    central=Mock();id_='a'*32
    b=telegram.ControleTelegram('123:token-ficticio','10',central,pasta=tmp_path)
    def evento(n,chat,acao):
        return {'update_id':n,'callback_query':{'id':str(n),'data':'pd:'+acao+':'+id_,
                'message':{'chat':{'id':chat,'type':'private'}}}}
    with httpx.Client(transport=httpx.MockTransport(lambda r:httpx.Response(200,json={'ok':True,'result':True}))) as b.client:
        b.processar([evento(1,99,'v'),evento(2,10,'v'),evento(3,10,'a')])
        b.processar([evento(3,10,'a')])
    central.ver.assert_called_once_with(id_)
    central.adiar.assert_called_once_with(id_,600)
    texto=(tmp_path/'telegram-offset.json').read_text()
    assert 'token-ficticio' not in texto and json.loads(texto)['offset']==4


def test_telegram_envia_botao_e_respeita_chat_configurado(monkeypatch):
    from pixeldigest.notify import Notificador
    c=cfg();c['notificacoes']={'desktop':False,'discord':False,'celular':False,'telegram':True}
    monkeypatch.setenv('TELEGRAM_BOT_TOKEN','123:teste-ficticio')
    monkeypatch.setenv('TELEGRAM_CHAT_ID','10')
    n=Notificador(c);requests=[]
    def responder(r):
        requests.append(r)
        return httpx.Response(200,json={'ok':True,'result':{'message_id':1}})
    try:
        with httpx.Client(transport=httpx.MockTransport(responder)) as n.client:
            assert n.enviar('Teste','Texto',aviso_id='b'*32)=={'telegram':True}
            with pytest.raises(Exception):
                n._enviar('telegram',{'chat_id':'outro','text':'bloquear'})
        dados=json.loads(requests[0].content)
        assert dados['chat_id']=='10' and 'reply_markup' in dados
        assert len(requests)==1
    finally:n._pool.shutdown()


def release():
    base='https://github.com/MuriloNoguez/PixelDigest/releases/download/v0.9.0/'
    return {'tag_name':'v0.9.0','body':'Melhorias','assets':[
        {'name':'PixelDigest-Setup-0.9.0-x64.exe','browser_download_url':base+'PixelDigest-Setup-0.9.0-x64.exe'},
        {'name':'SHA256SUMS','browser_download_url':base+'SHA256SUMS'}]}


def test_atualizacao_consulta_versao_e_confere_hash(tmp_path):
    dados=release();arquivo=b'instalador-simulado'
    def responder(r):
        if r.url.host=='api.github.com':return httpx.Response(200,json=dados)
        if r.url.path.endswith('SHA256SUMS'):
            return httpx.Response(200,text=hashlib.sha256(arquivo).hexdigest()+'  '+dados['assets'][0]['name'])
        return httpx.Response(200,content=arquivo)
    with httpx.Client(transport=httpx.MockTransport(responder)) as client:
        r=atualizacoes.consultar(client=client,sistema='Windows')
        assert r['nova']
        caminho=atualizacoes.baixar(r,pasta=tmp_path,client=client)
    assert __import__('pathlib').Path(caminho).read_bytes()==arquivo


def test_download_incorreto_descartado_e_url_externa_recusada(tmp_path):
    d=release()
    r={'tag':d['tag_name'],'arquivo':d['assets'][0],'hashes':d['assets'][1]}
    def responder(req):
        return httpx.Response(200,text='0'*64+'  '+d['assets'][0]['name']) if req.url.path.endswith('SHA256SUMS') else httpx.Response(200,content=b'corrompido')
    with httpx.Client(transport=httpx.MockTransport(responder)) as client:
        with pytest.raises(config.ConfigError):atualizacoes.baixar(r,pasta=tmp_path,client=client)
    assert list(tmp_path.iterdir())==[]
    with pytest.raises(config.ConfigError):atualizacoes.validar_url('https://evil.invalid/instalador','v0.9.0','Setup.exe')
    with pytest.raises(config.ConfigError):atualizacoes.validar_url('https://github.com/qualquer','v0.9.0','../.env')


def test_preset_adiciona_sem_remover_e_substitui_quando_pedido():
    c=cfg();primeiro=widgets_desktop.novo('cpu')
    c['widgets']={'configurado':True,'instancias':[primeiro]}
    widgets_desktop.aplicar_preset(c,'minimalista')
    assert c['widgets']['instancias'][0]==primeiro and len(c['widgets']['instancias'])==3
    widgets_desktop.aplicar_preset(c,'trabalho',substituir=True)
    assert len(c['widgets']['instancias'])==3 and c['widgets']['instancias'][0]['tipo']=='meu_dia'
    assert len({i['id'] for i in c['widgets']['instancias']})==3


def test_bandeja_pausa_e_retomada_sem_api():
    b=bandeja.Bandeja();motor=SimpleNamespace(central=SimpleNamespace(pausado_ate=0))
    b.acoes.put(('pausar',3600));b.acoes.put(('abrir',None))
    assert b.bombear(motor)==[('abrir',None)] and motor.central.pausado_ate>0
    b.acoes.put(('pausar',0));b.bombear(motor)
    assert motor.central.pausado_ate==0


def test_pausa_global_inclui_urgentes(tmp_path):
    c=Central(cfg(),tmp_path/'central.sqlite3')
    c.pausado_ate=100
    assert c.silencio(99,prioridade=4)
    assert not c.silencio(101,prioridade=4)


def test_fechar_painel_pode_ocultar_na_bandeja_e_ctrl_q_encerra(monkeypatch):
    import pygame
    from pixeldigest.ui.app import App
    janela=Mock()
    monkeypatch.setattr(pygame,'Window',SimpleNamespace(from_display_module=lambda:janela))
    monkeypatch.setattr(bandeja,'_atual',SimpleNamespace(ativa=True))
    app=App.__new__(App);app.cfg=cfg();app.config_tela=None
    app.widget_nativo=False;app.rodando=True;app.proximo_modo=None;app.demo=False
    app.tratar(pygame.event.Event(pygame.QUIT))
    assert app.oculto and app.rodando
    janela.hide.assert_called_once()
    app.tratar(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_q,mod=pygame.KMOD_CTRL))
    assert not app.rodando
