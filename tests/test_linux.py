"""Provas da integração Linux sem alterar a sessão real ou enviar notificações."""
import subprocess

import pytest

from pixeldigest import config, desktop, notify


@pytest.fixture
def sessao(monkeypatch, tmp_path):
    monkeypatch.setattr(desktop.sys, "platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "dados"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    return tmp_path


def test_lancador_e_inicio_automatico(sessao, monkeypatch):
    from pixeldigest import assistente
    monkeypatch.setattr(desktop, "ROOT", sessao / "Projeto com espaços")
    monkeypatch.setattr(desktop.sys, "executable", str(sessao / "Projeto com espaços/.venv/bin/python"))
    destino = desktop.instalar()
    texto = destino.read_text()
    assert 'Exec="' in texto and '" "-m" "pixeldigest"' in texto
    assert f"Path={sessao}/Projeto com espaços\n" in texto
    assert not assistente.inicia_com_sistema()
    assistente.definir_inicio_com_sistema(True)
    assert assistente.inicia_com_sistema()
    assistente.definir_inicio_com_sistema(False)
    assert not desktop.atalho(True).exists()
    assert destino.exists()


def test_desktop_escapa_caracteres_especiais():
    assert desktop._argumento('a%F"$`\\b') == '"a%%F\\\\"\\\\$\\\\`\\\\\\\\b"'


def test_notificacao_local_sem_shell(sessao, monkeypatch):
    monkeypatch.setattr(desktop.shutil, "which", lambda nome: "/usr/bin/notify-send")
    chamadas = []
    monkeypatch.setattr(desktop.subprocess, "run", lambda args, **kw: chamadas.append((args, kw)))
    desktop.notificar("-Título", "<b>mensagem</b> $(comando)", prioridade=4)
    args, kw = chamadas[0]
    assert args[-3:] == ["--", "-Título", "&lt;b&gt;mensagem&lt;/b&gt; $(comando)"]
    assert "--urgency=critical" in args
    assert kw["timeout"] == 10 and kw["check"]
    assert "shell" not in kw


def test_somente_desktop_e_falha_sem_reenvio(sessao, monkeypatch):
    monkeypatch.setattr(desktop, "disponivel", lambda: True)
    cfg = config._mesclar(config.PADRAO, {"notificacoes": {"discord": False, "celular": False}})
    pendentes = sessao / "pendentes.json"
    monkeypatch.setattr(notify, "PENDENTES", pendentes)
    recebidos = []
    monkeypatch.setattr(desktop, "notificar", lambda **kw: recebidos.append(kw))
    n = notify.Notificador(cfg)
    try:
        assert n.ativo()
        assert n.enviar("Olá", "Resumo", campos=[("Empresa", "Urgente")]) == {"desktop": True}
        assert "Empresa\nUrgente" in recebidos[0]["texto"]

        def falhar(**kw):
            raise subprocess.TimeoutExpired("notify-send", 10)
        monkeypatch.setattr(desktop, "notificar", falhar)
        assert n.enviar("Olá", "Resumo") == {"desktop": False}
        assert not pendentes.exists()
    finally:
        n._pool.shutdown()


def test_desktop_indisponivel_nao_desativa_celular(sessao, monkeypatch):
    monkeypatch.setattr(desktop, "disponivel", lambda: False)
    monkeypatch.setenv("NTFY_TOPIC", "teste")
    cfg = config._mesclar(config.PADRAO, {"notificacoes": {"discord": False}})
    n = notify.Notificador(cfg)
    try:
        assert n.ativo() and not n.desktop
    finally:
        n._pool.shutdown()


def test_remover_lancador_preserva_dados(sessao, monkeypatch):
    from pixeldigest.__main__ import main
    desktop.instalar()
    desktop.definir_inicio_automatico(True)
    dados = sessao / "config.yaml"
    dados.write_text("usuario: teste")
    monkeypatch.setattr(desktop.sys, "argv", ["pixeldigest", "remover-desktop"])
    main()
    assert not desktop.atalho().exists() and not desktop.atalho(True).exists()
    assert dados.read_text() == "usuario: teste"
