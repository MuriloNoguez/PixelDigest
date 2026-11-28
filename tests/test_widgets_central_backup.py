import copy
from datetime import datetime, timedelta
import json
from types import SimpleNamespace
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import pytest

from pixeldigest import backup, config, widgets_desktop as widgets
from pixeldigest.alertas_email import AlertasEmail
from pixeldigest.central import Central
from pixeldigest.models import Digest, Item
from pixeldigest.regras import avaliar
from pixeldigest.sistema import AlertasSistema, Medidas


@pytest.fixture
def isolado(monkeypatch,tmp_path):
    monkeypatch.setattr(config,'DATA',tmp_path/'data')
    monkeypatch.setattr(config,'TOKENS',tmp_path/'tokens')
    monkeypatch.setattr(config,'ARQ_CONFIG',tmp_path/'config.yaml')
    monkeypatch.setattr(config,'ARQ_ENV',tmp_path/'.env')
    config.DATA.mkdir()
    config.TOKENS.mkdir()
    return tmp_path


def cfg():
    return copy.deepcopy(config.PADRAO)


def test_instancias_independentes_migracao_e_posicoes(isolado):
    c=cfg()
    c['tela']['widget']=True
    config.gravar_atomico(config.DATA/'widget-posicao.json',json.dumps({'x':72,'y':130}))
    legado=widgets.instancias(c)
    assert legado[0]['id']=='principal' and legado[0]['x']==72
    a,b=widgets.novo('cpu'),widgets.novo('relogio')
    c['widgets']={'configurado':True,'instancias':[a,b]}
    widgets.validar(c['widgets'])
    widgets.salvar_posicao(a,210,400,1)
    assert widgets.posicao(a)==[210,400,1]
    assert widgets.posicao(b)==[32,80,0]
    # Edição explícita nas configurações tem prioridade sobre arraste anterior.
    a['x']=600
    assert widgets.posicao(a)==[600,80,0]
    assert len(widgets.instancias(c))==2
    a['ativo']=False
    assert len(widgets.instancias(c))==1
    c['widgets']['instancias']=[]
    assert widgets.instancias(c)==[]


@pytest.mark.parametrize('ancora,esperada',[(0,(16,16)),(4,(800,465)),(8,(1584,914))])
def test_nove_posicoes_na_tela(ancora,esperada):
    assert widgets.ancorar(ancora,(1920,1080),(320,150))==esperada


def test_widgets_recusam_ids_duplicados_e_posicao_invalida():
    w=widgets.novo()
    with pytest.raises(config.ConfigError):
        widgets.validar({'instancias':[w,w]})
    w['x']=-1
    with pytest.raises(config.ConfigError):
        widgets.validar({'instancias':[w]})


def test_central_persiste_nao_repete_pesquisa_e_adia(isolado):
    arquivo=config.DATA/'teste.sqlite3'
    a=Central(cfg(),arquivo)
    id_=a.registrar('Nota fiscal','Loja',chave='email:1')
    assert a.registrar('Nota fiscal','Loja',chave='email:1') is None
    enviar=Mock()
    a.entregar(enviar,agora=10**10)
    a.entregar(enviar,agora=10**10)
    enviar.assert_called_once()
    assert Central(cfg(),arquivo).listar('fiscal')[0]['id']==id_
    a.ver(id_)
    assert a.listar(so_nao_vistos=True)==[]
    a.adiar(id_,600,agora=100)
    a.entregar(enviar,agora=699)
    assert enviar.call_count==1
    a.entregar(enviar,agora=700)
    assert enviar.call_count==2
    assert not a.listar()[0]['visto']


def test_silencio_cruza_meia_noite_e_expira_lembrete(isolado,monkeypatch):
    c=cfg()
    c['notificacoes']['silencio']={'ativo':True,'inicio':'22:00','fim':'07:00','permitir_urgentes':True}
    central=Central(c,config.DATA/'teste.sqlite3')
    noite=datetime(2026,11,28,23,tzinfo=ZoneInfo('America/Sao_Paulo')).timestamp()
    manha=noite+9*3600
    monkeypatch.setattr('pixeldigest.central.time.time',lambda:noite)
    central.registrar('Email','Texto')
    central.registrar('Reunião','Texto',expira_em=noite+600)
    central.registrar('Urgente','Texto',prioridade=4)
    enviar=Mock()
    central.entregar(enviar,agora=noite)
    assert enviar.call_count==1 and enviar.call_args.args[0]=='Urgente'
    central.entregar(enviar,agora=manha)
    assert enviar.call_count==2 and enviar.call_args.args[0]=='Email'
    assert any(r['estado']=='expirado' for r in central.listar())


def test_central_historico_sem_canais_nao_e_enviado_ao_ativar(isolado):
    central=Central(cfg(),config.DATA/'teste.sqlite3')
    central.registrar('Local','Texto',somente_historico=True)
    enviar=Mock()
    central.entregar(enviar,agora=10**10)
    enviar.assert_not_called()
    assert len(central.listar())==1


def test_regras_endereco_dominio_assunto_e_prioridade_de_ignorar():
    m={'id':'novo','de':'Loja','remetente':'Loja <vendas@loja.com>','assunto':'Seu recibo'}
    regras=[{'campo':'dominio','valor':'loja.com','acao':'destacar'}]
    assert avaliar(m,regras)=='destacar'
    a=AlertasEmail(persistir=False)
    assert a.novos('conta',[],regras=regras)==[]
    assert a.novos('conta',[m],regras=regras)==[m]
    regras.append({'campo':'remetente','valor':'vendas@loja.com','acao':'ignorar'})
    assert avaliar(m,regras)=='ignorar'
    assert a.novos('conta',[dict(m,id='outro')],regras=regras)==[]
    assert avaliar(m,[{'campo':'assunto','valor':'recibo','acao':'avisar'}])=='avisar'


def test_alertas_sistema_cpu_sustentada_e_limites():
    a=AlertasSistema()
    assert a.conferir(Medidas(cpu=99),{},0)==[]
    assert a.conferir(Medidas(cpu=99),{},299)==[]
    assert [e[0] for e in a.conferir(Medidas(cpu=99),{},300)]==['cpu']
    assert a.conferir(Medidas(cpu=99),{},400)==[]
    assert {e[0] for e in a.conferir(Medidas(disco=95,bateria=12),{},401)}=={'disco','bateria'}
    assert a.conferir(Medidas(bateria=5,carregando=True),{},30000)==[]


def test_backup_criptografado_roundtrip_e_senha_errada(isolado):
    c=cfg()
    c['empresas']=[{'nome':'Pessoal','conectores':[{'tipo':'gmail','conta':'abc','credenciais':'/fora/cliente.json'}]}]
    config.gravar_atomico(config.TOKENS/'google-abc.json',json.dumps({'refresh_token':'segredo-token'}))
    arquivo=isolado/'backup.pixel'
    backup.exportar(arquivo,c,{'API_KEY':'segredo-api'},'senha longa teste 123',True)
    assert 'segredo' not in arquivo.read_text()
    restaurado,chaves,tokens=backup.importar(arquivo,'senha longa teste 123')
    assert tokens['abc']['refresh_token']=='segredo-token' and chaves['API_KEY']=='segredo-api'
    assert restaurado['empresas'][0]['conectores'][0]['credenciais']==''
    with pytest.raises(config.ConfigError):
        backup.importar(arquivo,'errada')
    # Importar só retorna dados para revisão, sem tocar nos arquivos reais.
    assert not config.ARQ_CONFIG.exists()


def test_backup_sem_segredos_e_sem_sobrescrever_arquivo(isolado):
    arquivo=isolado/'backup.json'
    c=cfg()
    c['empresas']=[{'nome':'Conta','conectores':[{'tipo':'slack','token':'segredo-direto'}]}]
    backup.exportar(arquivo,c,{'KEY':'segredo-env'})
    assert 'segredo' not in arquivo.read_text()
    _,chaves,tokens=backup.importar(arquivo)
    assert chaves=={} and tokens=={}
    with pytest.raises(config.ConfigError):
        backup.exportar(arquivo,c)
    with pytest.raises(config.ConfigError):
        backup.exportar(isolado/'outro',c,senha='curta',incluir_segredos=True)


def test_todos_os_modelos_desenham_sem_dados_e_com_metricas(monkeypatch):
    monkeypatch.setenv('SDL_VIDEODRIVER','dummy')
    import pygame
    from pixeldigest.ui.widget_modelos import desenhar
    pygame.init()
    motor=SimpleNamespace(cfg=cfg(),sistema=SimpleNamespace(medidas=Medidas()),clima=None,resumo=None)
    for tipo,_ in widgets.MODELOS:
        w=widgets.novo(tipo)
        assert desenhar(w,motor).get_size()==widgets.tamanho(w)
    motor.sistema.medidas=Medidas(cpu=90,ram=50,disco=60,bateria=70)
    for tipo,_ in widgets.MODELOS:
        w=widgets.novo(tipo)
        w['tamanho']='grande'
        assert desenhar(w,motor).get_size()==widgets.tamanho(w)
    pygame.quit()


def test_lembrete_agenda_deduplica_e_inclui_link(isolado,monkeypatch):
    from pixeldigest import core
    c=config.preparar(cfg())
    c['demo']=False
    c['notificacoes']={'discord':False,'celular':False,'desktop':False}
    monkeypatch.setattr(core.connectors,'montar',lambda c:([],[]))
    motor=core.Motor(c)
    agora=datetime.now(ZoneInfo(c['usuario']['fuso']))
    motor.resumo=Digest(agora,[Item('Pessoal','google_agenda','evento','Reunião',quando=agora+timedelta(minutes=10),id='1',url='https://meet.google.com/abc')])
    motor.conferir_avisos()
    motor.conferir_avisos()
    avisos=motor.central.listar()
    assert len(avisos)==1 and 'meet.google.com' in avisos[0]['payload']
    motor.encerrar()
    motor.notificador._pool.shutdown()


def test_compromisso_com_meet_abre_reuniao_diretamente():
    from pixeldigest.connectors.google import GmailConector
    con=GmailConector('Pessoal',{'conta':'teste'},cfg())
    inicio=datetime.now(ZoneInfo('America/Sao_Paulo'))+timedelta(hours=1)
    con._get=Mock(return_value={'items':[{'id':'1','summary':'Reunião','start':{'dateTime':inicio.isoformat()},
                                       'hangoutLink':'https://meet.google.com/abc','htmlLink':'https://calendar.google.com/event'}]})
    assert con.eventos()[0].url=='https://meet.google.com/abc'
