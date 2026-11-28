from types import SimpleNamespace
from unittest.mock import Mock

from pixeldigest import config
from pixeldigest.ui import widget_area


def test_widget_wayland_fica_atras_das_janelas_sem_reservar_espaco():
    janela, layer = Mock(), Mock()
    layer.Layer = SimpleNamespace(BOTTOM=1)
    layer.Edge = SimpleNamespace(TOP=0, LEFT=2)
    layer.KeyboardMode = SimpleNamespace(ON_DEMAND=2)
    widget_area.configurar_camada(janela, None, layer, 40, 90)
    layer.set_layer.assert_called_once_with(janela, 1)
    layer.set_exclusive_zone.assert_called_once_with(janela, 0)
    janela.set_decorated.assert_called_once_with(False)
    janela.set_skip_taskbar_hint.assert_called_once_with(True)


def test_widget_x11_usa_tipo_desktop_e_fica_abaixo():
    janela = Mock()
    gdk = SimpleNamespace(WindowTypeHint=SimpleNamespace(DESKTOP=7))
    widget_area.configurar_camada(janela, gdk, None, 20, 80)
    janela.set_type_hint.assert_called_once_with(7)
    janela.set_keep_below.assert_called_once_with(True)
    janela.move.assert_called_once_with(20, 80)


def test_posicao_do_widget_e_guardada_e_restaurada(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DATA", tmp_path)
    assert widget_area.carregar_posicao() == (32, 80)
    widget_area.salvar_posicao(90, 140)
    assert widget_area.carregar_posicao() == (90, 140)


def test_fechar_configuracao_pelo_x_guarda_preenchimento(monkeypatch):
    import pygame
    from pixeldigest.ui.app import App
    app = App.__new__(App)
    app.config_tela = Mock()
    app.rodando = True
    app.tratar(pygame.event.Event(pygame.QUIT))
    app.config_tela.guardar_rascunho.assert_called_once_with(forcar=True)
    assert not app.rodando


def test_modo_widget_nativo_solicita_troca_sem_criar_janela_flutuante():
    from pixeldigest.ui.app import App
    app = App.__new__(App)
    app.widget_nativo = True
    app.janela_fixa = False
    app.rodando = True
    app.proximo_modo = None
    app._criar_janela = Mock()
    app.alternar_widget()
    assert app.proximo_modo is True and not app.rodando
    app._criar_janela.assert_not_called()


def test_widget_entrega_conexoes_ao_painel_com_mesmo_motor(monkeypatch, tmp_path):
    import pygame
    from pixeldigest import __main__, core
    from pixeldigest.ui import app as modulo_app
    monkeypatch.setattr(config, "ARQ_CONFIG", tmp_path / "config.yaml")
    monkeypatch.setattr(config, "ARQ_ENV", tmp_path / ".env")
    monkeypatch.setattr(config, "DATA", tmp_path)
    motor, painel = Mock(), Mock()
    painel.motor = motor
    painel.proximo_modo = None
    painel.cfg = config._mesclar(config.PADRAO, {})
    fabrica = Mock(return_value=painel)
    widget = Mock(return_value=(True, 5))
    monkeypatch.setattr(core, "Motor", lambda cfg: motor)
    monkeypatch.setattr(modulo_app, "App", fabrica)
    monkeypatch.setattr(widget_area, "rodar", widget)
    monkeypatch.setattr(__main__, "ja_esta_aberto", lambda: False)
    monkeypatch.setattr(pygame, "init", lambda: None)
    monkeypatch.setattr(pygame, "quit", lambda: None)
    monkeypatch.setattr("sys.argv", ["pixeldigest", "--demo", "--widget"])
    __main__.main()
    assert widget.call_count == 1
    assert widget.call_args.args[1] is motor
    assert fabrica.call_args.args[1] is motor
    assert fabrica.call_args.kwargs["widget_nativo"] is True
    assert not fabrica.call_args.args[0]["tela"]["widget"]
    painel.abrir_config.assert_called_once_with(aba=5)
    motor.start.assert_called_once()
