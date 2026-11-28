"""Métricas e troca de modo sem depender do hardware ou de APIs externas."""
import queue
from types import SimpleNamespace

import pytest

from pixeldigest import config, sistema


def test_metricas_descartam_primeira_cpu_e_leem_ram_disponivel(monkeypatch):
    monkeypatch.setattr(sistema.psutil, "cpu_percent", lambda interval: 37.5)
    monkeypatch.setattr(sistema.psutil, "virtual_memory", lambda: SimpleNamespace(
        percent=60, total=10 * 2**30, available=4 * 2**30))
    monkeypatch.setattr(sistema.psutil, "disk_usage", lambda path: SimpleNamespace(percent=72))
    monkeypatch.setattr(sistema.psutil, "sensors_battery", lambda: None)
    assert sistema.coletar(cpu_pronta=False).cpu is None
    m = sistema.coletar()
    assert m.cpu == 37.5 and m.ram == 60 and m.disco == 72
    assert m.ram_usada == 6 * 2**30 and m.ram_total == 10 * 2**30
    assert m.bateria is None and not m.erro


def test_falha_no_disco_preserva_cpu_memoria_e_bateria(monkeypatch):
    monkeypatch.setattr(sistema.psutil, "cpu_percent", lambda interval: 12)
    monkeypatch.setattr(sistema.psutil, "virtual_memory", lambda: SimpleNamespace(percent=50, total=100, available=50))
    monkeypatch.setattr(sistema.psutil, "sensors_battery", lambda: SimpleNamespace(percent=43, power_plugged=False))

    def falhar(path):
        raise PermissionError("sem permissão")
    monkeypatch.setattr(sistema.psutil, "disk_usage", falhar)
    m = sistema.coletar()
    assert m.cpu == 12 and m.ram == 50 and m.bateria == 43
    assert m.disco is None and m.erro == "Sem leitura: disco"


def test_monitor_encerrado_nao_continua_coletando(monkeypatch):
    chamadas = []
    monkeypatch.setattr(sistema, "coletar", lambda **kw: chamadas.append(kw) or sistema.Medidas())
    monitor = sistema.MonitorSistema()
    monitor.parar.set()
    monitor.start()
    monitor.join(timeout=1)
    assert not monitor.is_alive()
    assert chamadas == [{"cpu_pronta": False}]


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    monkeypatch.setattr(config, "ARQ_CONFIG", tmp_path / "config.yaml")
    monkeypatch.setattr(config, "ARQ_ENV", tmp_path / ".env")
    monkeypatch.setattr(config, "DATA", tmp_path)
    import pygame
    from pixeldigest.ui.app import App
    monkeypatch.setattr(sistema.MonitorSistema, "start", lambda self: None)
    pygame.init()
    cfg = config._mesclar(config.PADRAO, {"demo": True, "tela": {"widget": True, "tema": "floresta"}})
    motor = SimpleNamespace(eventos=queue.Queue(), comandos=queue.Queue(),
                            notificador=SimpleNamespace(desktop=False), encerrar=lambda: None)
    a = App(cfg, motor)
    yield a
    a.monitor.parar.set()
    from pixeldigest.ui import font
    font._fontes.clear()
    font._cache.clear()
    pygame.quit()


def test_widget_volta_ao_painel_sem_reiniciar_monitor_ou_motor(app):
    import pygame
    monitor, motor = app.monitor, app.motor
    assert app.widget and app.janela.get_size() == (420, 520)
    app.quadro(0.1)
    app.tecla(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F8))
    assert not app.widget and app.janela.get_size() == (1280, 720)
    app.quadro(0.1)
    app.alternar_widget()
    assert app.widget and app.tela.get_size() == (420, 520)
    assert app.motor is motor and app.monitor is monitor


def test_temas_e_configuracoes_acessiveis_pelo_widget(app):
    from pixeldigest.ui import temas
    app.proximo_tema()
    assert app.tema == temas.TEMAS["ameixa"]
    app.proximo_tema()
    assert app.tema == temas.TEMAS["original"]
    assert temas.obter("tema-antigo") == temas.TEMAS["original"]
    app.abrir_config()
    assert not app.widget and app.config_tela is not None


def test_tema_persiste_sem_apagar_outras_preferencias(app):
    bruto = config._mesclar(config.PADRAO, {"usuario": {"nome": "Pessoa"}, "tela": {"widget": True}})
    config.salvar(bruto, {"CHAVE_TESTE_WIDGET": "segredo"})
    app.demo = False
    app.proximo_tema()
    salvo = config.carregar_bruto()
    assert salvo["tela"]["tema"] == "ameixa"
    assert salvo["tela"]["widget"] and salvo["usuario"]["nome"] == "Pessoa"
    from dotenv import dotenv_values
    assert dotenv_values(config.ARQ_ENV)["CHAVE_TESTE_WIDGET"] == "segredo"


def test_widget_funciona_sem_suporte_a_sempre_no_topo(app, monkeypatch):
    import pygame
    def indisponivel():
        raise pygame.error("não suportado")
    monkeypatch.setattr(pygame, "Window", SimpleNamespace(from_display_module=indisponivel))
    app.cfg["tela"]["sempre_no_topo"] = True
    janela = app._criar_janela()
    assert janela.get_size() == (420, 520)
    assert "não permite" in app.aviso_janela


def test_cli_rejeita_widget_sem_interface(monkeypatch):
    from pixeldigest import __main__
    monkeypatch.setattr("sys.argv", ["pixeldigest", "--widget", "--headless"])
    with pytest.raises(SystemExit) as exc:
        __main__.main()
    assert exc.value.code == 2
