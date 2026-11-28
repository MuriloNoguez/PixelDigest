import json
import os
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from pixeldigest import config, net
from pixeldigest.connectors import google


@pytest.fixture
def ambiente(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ARQ_CONFIG", tmp_path / "config.yaml")
    monkeypatch.setattr(config, "ARQ_ENV", tmp_path / ".env")
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(config, "TOKENS", tmp_path / "tokens")
    monkeypatch.setattr(google, "TOKENS", tmp_path / "tokens")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "")
    return tmp_path


@pytest.fixture
def tela(ambiente, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    import pygame
    from pixeldigest.ui.settings import TelaConfig
    from pixeldigest.ui import font
    pygame.init()
    monkeypatch.setattr("pixeldigest.assistente.inicia_com_sistema", lambda: False)
    monkeypatch.setattr("pixeldigest.assistente.definir_inicio_com_sistema", lambda v: None)
    t = TelaConfig(SimpleNamespace(rodando=True, recarregar=Mock()), primeira_vez=True)
    yield t
    font._fontes.clear()
    font._cache.clear()
    pygame.quit()


def test_rascunho_recupera_campos_contas_etapa_e_chaves_ao_reabrir(tela):
    from pixeldigest.ui.settings import TelaConfig
    tela.cfg["usuario"]["nome"] = "Pessoa"
    tela.chaves["OMNIROUTE_API_KEY"] = "chave-rascunho"
    tela.adicionar_conexao("gmail")
    conta = tela.cfg["empresas"][0]["conectores"][0]["conta"]
    tela.etapa = 4
    tela.fechar()
    nova = TelaConfig(tela.app, primeira_vez=True)
    assert nova.restaurado and nova.etapa == 4
    assert nova.cfg["usuario"]["nome"] == "Pessoa"
    assert nova.chaves["OMNIROUTE_API_KEY"] == "chave-rascunho"
    assert nova.cfg["empresas"][0]["conectores"][0]["conta"] == conta
    assert not config.ARQ_CONFIG.exists()
    if os.name == "posix":
        assert (config.DATA / "config-rascunho.json").stat().st_mode & 0o777 == 0o600


def test_concluir_remove_rascunho_e_persistencia_sobrevive_nova_leitura(tela):
    from pixeldigest.ui.settings import ETAPAS
    tela.cfg["usuario"]["nome"] = "Pessoa"
    tela.adicionar_conexao("clickup")
    tela.chaves["OMNIROUTE_MODEL"] = "meu-combo"
    tela.guardar_rascunho(forcar=True)
    tela.etapa = len(ETAPAS) - 1
    tela.salvar()
    assert config.carregar_rascunho() is None
    salvo = config.carregar_bruto()
    assert salvo["configuracao_concluida"] and len(salvo["empresas"]) == 1
    from dotenv import dotenv_values
    assert dotenv_values(config.ARQ_ENV)["OMNIROUTE_MODEL"] == "meu-combo"


def test_varias_conexoes_nao_substituem_login_anterior(tela):
    tela.adicionar_conexao("gmail")
    tela.cfg["empresas"][0]["conectores"][0]["email"] = "primeira@example.invalid"
    for tipo in ("gmail", "slack", "clickup"):
        tela.adicionar_conexao(tipo)
    empresas = tela.cfg["empresas"]
    assert len(empresas) == 4
    contas = [c["conta"] for e in empresas for c in e["conectores"] if c["tipo"] == "gmail"]
    assert len(set(contas)) == 2
    assert all(c["agenda"] and not c["resumo_ia"] for e in empresas for c in e["conectores"] if c["tipo"] == "gmail")


def test_cliques_repetidos_reutilizam_conexao_google_pendente(tela):
    for _ in range(6):
        tela.adicionar_conexao("gmail")
    assert len(tela.cfg["empresas"]) == 1
    assert len(tela.cfg["empresas"][0]["conectores"]) == 1


def test_conexoes_mostram_apenas_um_formulario_por_vez(tela, monkeypatch):
    import pygame
    tela.adicionar_conexao("gmail")
    tela.cfg["empresas"][0]["conectores"][0]["email"] = "primeira@example.invalid"
    tela.adicionar_conexao("gmail")
    formulario = Mock(return_value=500)
    monkeypatch.setattr(tela, "_chaves_gmail", formulario)
    tela.primeira_vez = False
    tela.aba = 5
    tela.desenhar(pygame.Surface((320, 180)))
    formulario.assert_called_once()
    assert formulario.call_args.args[2] is tela.cfg["empresas"][1]["conectores"][0]


def test_conta_desligada_nao_bloqueia_nova_conexao(tela):
    tela.adicionar_conexao("gmail")
    tela.cfg["empresas"][0]["ativa"] = False
    tela.adicionar_conexao("gmail")
    assert len(tela.cfg["empresas"]) == 2


def test_ids_dos_campos_sao_estaveis_ao_remover_outra_conta(tela):
    tela.adicionar_conexao("gmail")
    tela.cfg["empresas"][0]["conectores"][0]["email"] = "primeira@example.invalid"
    tela.adicionar_conexao("gmail")
    primeira, segunda = tela.cfg["empresas"]
    id_segunda = tela.id_conexao(segunda["conectores"][0])
    tela.remover_conexao(primeira, primeira["conectores"][0])
    assert tela.id_conexao(segunda["conectores"][0]) == id_segunda


def test_cliques_repetidos_nao_iniciam_varios_logins(tela):
    import threading
    entrou, liberar = threading.Event(), threading.Event()
    chamadas = []
    def login():
        chamadas.append(True)
        entrou.set()
        liberar.wait(2)
        return "OK"
    try:
        tela.rodar("login", login)
        assert entrou.wait(1)
        assert tela.rodar("login", login) is False
        assert tela.pendentes == 1 and len(chamadas) == 1
    finally:
        liberar.set()
    resultado = tela.fila.get(timeout=1)
    tela.fila.put(resultado)
    tela._resultados()
    assert tela.pendentes == 0 and not tela.em_execucao


def test_erro_na_aplicacao_da_resposta_nao_fecha_tela(tela):
    def falhar(r):
        raise ValueError("resposta incompleta")
    tela.pendentes = 1
    tela.em_execucao.add("servico")
    tela.fila.put(("servico", True, {}, falhar))
    tela._resultados()
    assert tela.aberta and tela.pendentes == 0 and not tela.em_execucao
    assert "não pôde ser aplicada" in tela.mensagens["servico"][0]


def test_demo_nao_carrega_nem_sobrescreve_rascunho_real(tela):
    from pixeldigest.ui.settings import TelaConfig
    tela.cfg["usuario"]["nome"] = "Pessoa real"
    tela.guardar_rascunho(forcar=True)
    antes = (config.DATA / "config-rascunho.json").read_text()
    demo = TelaConfig(SimpleNamespace(demo=True, demo_forcado=True))
    assert not demo.restaurado
    demo.cfg["usuario"]["nome"] = "Demonstração"
    demo.guardar_rascunho(forcar=True)
    assert (config.DATA / "config-rascunho.json").read_text() == antes


def test_gravacao_atomica_preserva_arquivo_se_substituicao_falhar(ambiente, monkeypatch):
    p = ambiente / "arquivo.json"
    p.write_text("original")
    def falhar(*a):
        raise OSError("erro simulado")
    monkeypatch.setattr(config.os, "replace", falhar)
    with pytest.raises(OSError):
        config.gravar_atomico(p, "novo")
    assert p.read_text() == "original"
    assert list(ambiente.iterdir()) == [p]


def test_rascunho_de_outro_config_nao_e_aplicado(ambiente, monkeypatch):
    config.salvar_rascunho({"cfg": config.PADRAO, "chaves": {}})
    monkeypatch.setattr(config, "ARQ_CONFIG", ambiente / "outro-config.yaml")
    assert config.carregar_rascunho() is None


def test_cliente_google_aceita_env_ou_json_desktop(ambiente, monkeypatch):
    with pytest.raises(config.ConfigError, match="identificação OAuth"):
        google.cliente_oauth()
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cliente.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "segredo")
    assert google.cliente_oauth()["installed"]["client_id"].endswith("googleusercontent.com")
    p = ambiente / "oauth.json"
    p.write_text(json.dumps({"installed": {"client_id": "outro", "client_secret": "segredo"}}))
    assert google.cliente_oauth(str(p))["installed"]["client_id"] == "outro"
    p.write_text('{"type":"service_account"}')
    with pytest.raises(config.ConfigError, match="Aplicativo para computador"):
        google.cliente_oauth(str(p))


def test_login_google_salva_token_e_reabertura_renova_sem_novo_login(ambiente, monkeypatch):
    from google_auth_oauthlib.flow import InstalledAppFlow
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cliente")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "segredo")
    token = {"client_id": "cliente", "client_secret": "segredo", "refresh_token": "renovacao", "scopes": google.SCOPES, "token": "acesso"}
    creds = SimpleNamespace(refresh_token="renovacao", token="acesso", to_json=lambda: json.dumps(token))
    flow = Mock()
    flow.run_local_server.return_value = creds
    fabrica = Mock(return_value=flow)
    monkeypatch.setattr(InstalledAppFlow, "from_client_config", fabrica)
    cfg = config.preparar(config._mesclar(config.PADRAO, {}))
    con = google.GmailConector("Pessoal", {"conta": "minha-conta", "agenda": True}, cfg)
    monkeypatch.setattr(con, "_get", lambda *a, **kw: {"emailAddress": "pessoa@example.invalid"})
    assert con.login() == "pessoa@example.invalid"
    assert not con.precisa_login()
    assert flow.run_local_server.call_args.kwargs["timeout_seconds"] == 180
    assert fabrica.call_args.args[1] == google.SCOPES
    if os.name == "posix":
        assert con.arquivo_token.stat().st_mode & 0o777 == 0o600
    nova = google.GmailConector("Pessoal", {"conta": "minha-conta", "agenda": True}, cfg)
    nova.client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"access_token": "renovado", "expires_in": 3600})))
    try:
        assert not nova.precisa_login()
        assert nova._token() == "renovado"
    finally:
        nova.client.close()
    assert fabrica.call_count == 1


def test_gmail_continua_disponivel_se_agenda_falha(ambiente, monkeypatch):
    cfg = config.preparar(config._mesclar(config.PADRAO, {}))
    con = google.GmailConector("Pessoal", {"conta": "teste", "agenda": True}, cfg)
    monkeypatch.setattr(con, "emails", lambda: ["email preservado"])
    def falhar():
        raise net.ApiError("Google", "Calendar API não habilitada", 403)
    monkeypatch.setattr(con, "eventos", falhar)
    assert con.coletar() == ["email preservado"]
    assert "Agenda" in con.avisos[0]


def test_acesso_sem_escopo_agenda_pede_autorizacao_novamente(ambiente):
    cfg = config.preparar(config._mesclar(config.PADRAO, {}))
    con = google.GmailConector("Pessoal", {"conta": "teste", "agenda": True}, cfg)
    config.gravar_atomico(con.arquivo_token, json.dumps({"client_id": "c", "client_secret": "s", "refresh_token": "r", "scopes": google.SCOPES[:1]}))
    assert con.precisa_login()


def test_lista_de_conexoes_nao_abre_formulario_e_voltar_retorna_a_lista(tela, monkeypatch):
    import pygame
    tela.adicionar_conexao("gmail")
    con = tela.cfg["empresas"][0]["conectores"][0]
    tela.primeira_vez, tela.aba = False, 5
    formulario = Mock(return_value=500)
    monkeypatch.setattr(tela, "_chaves_gmail", formulario)
    tela.abrir_conexao(None)
    tela.desenhar(pygame.Surface((1280, 720)))
    formulario.assert_not_called()
    tela.abrir_conexao(tela.id_conexao(con))
    tela.desenhar(pygame.Surface((1280, 720)))
    formulario.assert_called_once()
    tela.form.clique = (310, 110)
    tela.desenhar(pygame.Surface((1280, 720)))
    assert tela.conexao_selecionada is None
    formulario.assert_called_once()


def test_widgets_multiplos_preservam_ids_e_posicoes_no_rascunho(tela):
    from pixeldigest.ui.settings import TelaConfig
    tela.adicionar_widget('relogio')
    tela.adicionar_widget('cpu')
    tela.adicionar_widget('cpu')
    lista=tela.cfg['widgets']['instancias']
    lista[1]['x'],lista[1]['y']=500,200
    ids=[w['id'] for w in lista]
    assert len(set(ids))==3 and tela.cfg['tela']['manter_ativo']
    tela.guardar_rascunho(forcar=True)
    nova=TelaConfig(tela.app,primeira_vez=True)
    assert [w['id'] for w in nova.cfg['widgets']['instancias']]==ids
    assert nova.cfg['widgets']['instancias'][1]['x']==500


def test_ctrl_a_substitui_texto_do_campo(tela):
    import pygame
    f=tela.form
    f.foco='teste'
    f.evento(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_a,mod=pygame.KMOD_CTRL))
    f.evento(pygame.event.Event(pygame.TEXTINPUT,text='novo'))
    assert f.campo('teste',0,0,300,'antigo')=='novo'


def test_restauracao_de_tokens_so_acontece_ao_salvar(tela):
    from pixeldigest import config
    tela.primeira_vez=False
    tela.cfg['usuario']['nome']='Pessoa'
    tela.tokens_importados={'backup':{'refresh_token':'recuperado'}}
    tela.backup_importado=True
    tela.guardar_rascunho(forcar=True)
    arquivo=config.TOKENS/'google-backup.json'
    assert not arquivo.exists()
    tela.salvar()
    assert json.loads(arquivo.read_text())['refresh_token']=='recuperado'
    assert config.carregar_rascunho() is None
