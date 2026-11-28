from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from pixeldigest import config, core, digest, notify, resumo_email, scheduler


@pytest.fixture
def ambiente(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ARQ_CONFIG", tmp_path / "config.yaml")
    monkeypatch.setattr(config, "ARQ_ENV", tmp_path / ".env")
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(config, "TOKENS", tmp_path / "tokens")
    monkeypatch.setattr(core, "DATA", tmp_path)
    monkeypatch.setattr(digest, "DATA", tmp_path)
    monkeypatch.setattr(scheduler, "ESTADO", tmp_path / "agenda.json")
    monkeypatch.setattr(notify, "PENDENTES", tmp_path / "pendentes.json")
    monkeypatch.setattr(resumo_email, "CACHE", tmp_path / "emails.json")
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "")
    monkeypatch.setenv("NTFY_TOPIC", "")
    return tmp_path


def test_primeiro_acesso_e_compatibilidade_com_config_antigo(ambiente):
    assert config.precisa_configurar(config.carregar())
    assert not config.precisa_configurar(config.carregar(demo=True))
    config.ARQ_CONFIG.write_text("usuario: {nome: Pessoa}\n")
    assert not config.precisa_configurar(config.carregar())


@pytest.fixture
def assistente(ambiente, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    import pygame
    from pixeldigest.ui.settings import TelaConfig
    pygame.init()
    chamadas = []
    app = SimpleNamespace(rodando=True, recarregar=lambda: chamadas.append("recarregar"))
    monkeypatch.setattr("pixeldigest.assistente.inicia_com_sistema", lambda: False)
    monkeypatch.setattr("pixeldigest.assistente.definir_inicio_com_sistema", lambda ligar: None)
    tela = TelaConfig(app, primeira_vez=True)
    yield tela, chamadas
    from pixeldigest.ui import font
    font._fontes.clear()
    font._cache.clear()
    pygame.quit()


def test_assistente_exige_nome_e_so_grava_ao_concluir(assistente):
    tela, chamadas = assistente
    tela.avancar()
    assert tela.etapa == 0 and "nome" in tela.erro_salvar
    tela.salvar()
    assert not config.ARQ_CONFIG.exists()
    tela.cfg["usuario"]["nome"] = "Pessoa"
    for etapa in range(5):
        tela.avancar()
        assert tela.etapa == etapa + 1
        assert not config.ARQ_CONFIG.exists()
    tela.voltar()
    assert tela.etapa == 4 and tela.cfg["usuario"]["nome"] == "Pessoa"
    tela.avancar()
    tela.avancar()
    cfg = config.carregar()
    assert not config.precisa_configurar(cfg)
    assert cfg["empresas"] == [] and not cfg["demo"]
    assert cfg["clima"]["local"] == ""
    assert chamadas == ["recarregar"] and not tela.aberta


def test_sair_sem_concluir_reabre_assistente(assistente):
    tela, chamadas = assistente
    tela.cfg["usuario"]["nome"] = "Pessoa"
    tela.avancar()
    tela.fechar()
    assert not tela.app.rodando and not chamadas
    assert not config.ARQ_CONFIG.exists()
    assert config.precisa_configurar(config.carregar())


@pytest.mark.parametrize("vertical", [False, True])
def test_voltar_permite_continuar_com_empresa_ainda_sem_nome(assistente, vertical):
    import pygame
    from pixeldigest.ui.settings import ETAPAS
    tela, _ = assistente
    tela.vertical = vertical
    tela.superficie = pygame.Surface((960, 1280) if vertical else (1280, 720))
    tela.form.tela = tela.superficie
    tela.cfg["usuario"]["nome"] = "Pessoa"
    tela.cfg["empresas"] = [{"nome": "", "conectores": []}]
    tela.etapa, tela.aba = 3, ETAPAS[3][0]
    fundo = pygame.Surface((320, 180))

    def clicar(botao):
        x = tela.superficie.get_width() - (350 if botao == "voltar" else 150)
        pos = (x, tela.superficie.get_height() - 48)
        tela.evento(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
        tela.desenhar(fundo)

    clicar("voltar")
    assert tela.etapa == 2
    clicar("continuar")
    assert tela.etapa == 3
    assert tela.cfg["empresas"][0]["nome"] == ""
    clicar("continuar")
    assert tela.etapa == 3 and "empresa" in tela.erro_salvar
    tela.cfg["empresas"][0]["nome"] = "Minha empresa"
    clicar("continuar")
    assert tela.etapa == 4
    assert not config.ARQ_CONFIG.exists()


def test_concluir_ainda_valida_configuracao_completa(assistente):
    from pixeldigest.ui.settings import ETAPAS
    tela, chamadas = assistente
    tela.cfg["usuario"]["nome"] = "Pessoa"
    tela.cfg["empresas"] = [{"nome": "", "conectores": []}]
    tela.etapa = len(ETAPAS) - 1
    tela.avancar()
    assert "empresa" in tela.erro_salvar
    assert tela.aberta and not chamadas
    assert not config.ARQ_CONFIG.exists()


def test_todas_as_etapas_renderizam_nas_duas_orientacoes(assistente):
    import pygame
    from pixeldigest.ui.settings import ETAPAS
    tela, _ = assistente
    fundo = pygame.Surface((320, 180))
    for vertical in (False, True):
        tela.vertical = vertical
        tela.superficie = pygame.Surface((960, 1280) if vertical else (1280, 720))
        tela.form.tela = tela.superficie
        for i, (aba, _, _) in enumerate(ETAPAS):
            tela.etapa, tela.aba = i, aba
            tela.desenhar(fundo)
    assert tela.cfg["empresas"] == []
    assert not config.ARQ_CONFIG.exists()


def test_demo_nao_le_cache_real_nem_grava_dados(ambiente, monkeypatch):
    sentinela = ambiente / f"digest-{datetime.now():%Y-%m-%d}.json"
    sentinela.write_text('{"origem": "real-preservada"}')
    chamadas = []
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-que-demo-nao-deve-usar")
    monkeypatch.setattr(resumo_email, "resumir", lambda conta, msgs, chave, modelo: (
        chamadas.append(chave) or {"fonte": "simples", "pontos": []}))
    monkeypatch.setattr(digest, "carregar_hoje", lambda: pytest.fail("demo leu cache real"))
    monkeypatch.setattr(core.Motor, "atualizar_clima", lambda self: None)
    m = core.Motor(config.carregar(demo=True))
    try:
        m.parar.set()
        m.run()
        assert m.resumo.itens
        m.limpar()
        agora = datetime.now().astimezone()
        for tarefa in m.agenda.tarefas:
            if isinstance(tarefa, scheduler.Diario):
                tarefa.marcar(agora)
        m.avisar("Exemplo", "Texto")
        assert sentinela.read_text() == '{"origem": "real-preservada"}'
        assert not (ambiente / "vistos.json").exists()
        assert not (ambiente / "limpos.json").exists()
        assert not scheduler.ESTADO.exists()
        assert not resumo_email.CACHE.exists()
        assert all(chave == "" for chave in chamadas)
        assert not any(t.nome == "pendentes" for t in m.agenda.tarefas)
    finally:
        m.notificador._pool.shutdown()


def test_sem_local_nao_busca_clima_de_cidade_padrao(ambiente, monkeypatch):
    monkeypatch.setattr(core.weather, "buscar", lambda *a: pytest.fail("buscou clima sem local"))
    m = core.Motor(config.carregar())
    try:
        m.atualizar_clima()
        assert m.clima is None
    finally:
        m.notificador._pool.shutdown()


def test_abertura_com_widget_passa_pelo_assistente_antes_de_iniciar_motor(ambiente, monkeypatch):
    import pygame
    from pixeldigest import __main__
    from pixeldigest.ui import app as modulo_app
    motor = Mock()
    app = Mock()
    app.motor = motor
    monkeypatch.setattr(core, "Motor", lambda cfg: motor)
    monkeypatch.setattr(modulo_app, "App", lambda *a, **kw: app)
    monkeypatch.setattr(__main__, "ja_esta_aberto", lambda: False)
    monkeypatch.setattr(pygame, "init", lambda: None)
    monkeypatch.setattr(pygame, "quit", lambda: None)
    monkeypatch.setattr("sys.argv", ["pixeldigest", "--widget"])
    __main__.main()
    app.abrir_config.assert_called_once_with(primeira_vez=True)
    motor.start.assert_not_called()
    app.rodar.assert_called_once()
