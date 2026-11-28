import copy
import json
import os
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from dotenv import dotenv_values

from pixeldigest import config, net
from pixeldigest.alertas_email import AlertasEmail, categorias
from pixeldigest.connectors import google


def mensagem(id_, assunto="Olá", **opcoes):
    return {"id": id_, "assunto": assunto, "nao_lido": True, **opcoes}


def test_base_silenciosa_novidades_sem_repeticao_e_reinicio(tmp_path):
    a = AlertasEmail(pasta=tmp_path)
    antigo = mensagem("antigo", "Sua nota fiscal")
    assert a.novos("conta", [antigo]) == []
    novo = mensagem("novo", "Compra aprovada")
    assert a.novos("conta", [novo, novo, antigo]) == [novo]
    assert AlertasEmail(pasta=tmp_path).novos("conta", [novo, antigo]) == []
    assert a.novos("outra", [novo]) == []
    if os.name == "posix":
        assert next(tmp_path.iterdir()).stat().st_mode & 0o777 == 0o600
    assert "Compra aprovada" not in next(tmp_path.iterdir()).read_text()


def test_marca_importante_atualizada_e_opcoes():
    a = AlertasEmail(persistir=False)
    m = mensagem("a")
    assert a.novos("c", [m]) == []
    assert a.novos("c", [dict(m, importante=True)]) == [dict(m, importante=True)]
    assert a.novos("c", [dict(m, importante=True)]) == []
    assert a.novos("c", [mensagem("b", "Nota fiscal")], {"notas_fiscais": False}) == []
    assert a.novos("c", [mensagem("b", "Nota fiscal")]) == []
    assert a.novos("c", [mensagem("c")]) == []
    assert a.novos("c", [mensagem("d")], {"novos": True}) == [mensagem("d")]


@pytest.mark.parametrize("assunto,categoria", [("NF-e disponível", "notas_fiscais"), ("Sua NFS-e", "notas_fiscais"),
                                               ("Seu pedido chegou", "compras"), ("Pagamento aprovado", "compras")])
def test_classificacao_assunto_portugues(assunto, categoria):
    assert categoria in categorias(mensagem("x", assunto))


def test_nao_classifica_conteudo_do_corpo_como_compra():
    assert categorias(mensagem("x", texto="Compra aprovada")) == {"novos"}


def test_env_preserva_caracteres_especiais_e_bloqueia_injecao(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ARQ_ENV", tmp_path / ".env")
    monkeypatch.setattr(config, "ARQ_CONFIG", tmp_path / "config.yaml")
    valor = "key # com ' aspas ${PATH}"
    config.salvar({}, {"MINHA_CHAVE": valor})
    assert dotenv_values(config.ARQ_ENV, interpolate=False)["MINHA_CHAVE"] == valor
    antes = config.ARQ_ENV.read_bytes()
    for segredo in ({"MINHA_CHAVE": "abc\nOUTRA=ataque"}, {"OUTRA=ataque": "valor"}):
        with pytest.raises(config.ConfigError):
            config.salvar({}, segredo)
        assert config.ARQ_ENV.read_bytes() == antes


def test_json_oauth_importado_nao_pode_mudar_endpoints(tmp_path):
    p = tmp_path / "cliente.json"
    p.write_text(json.dumps({"installed": {"client_id": "id", "client_secret": "segredo",
                                           "auth_uri": "https://exemplo.invalid", "token_uri": "https://exemplo.invalid"}}))
    dados = google.cliente_oauth(str(p))["installed"]
    assert dados["token_uri"] == "https://oauth2.googleapis.com/token"
    assert dados["auth_uri"].startswith("https://accounts.google.com/")


def test_resposta_de_erro_nao_expoe_segredo_refletido():
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(400, text="token=segredo"))) as client:
        with pytest.raises(net.ApiError) as exc:
            net.request("Teste", "GET", "https://exemplo.invalid", client=client)
    assert "segredo" not in str(exc.value)


def test_gmail_atualiza_marcacoes_sem_baixar_corpo_novamente():
    c = google.GmailConector("Pessoal", {"conta": "teste", "agenda": False}, config.preparar(copy.deepcopy(config.PADRAO)))
    c.mensagens = [mensagem("id", quando=0, de="Pessoa", texto="conteúdo", importante=False)]
    c._historico = "1"
    c._get = Mock(side_effect=[{"historyId": "2"}, {"messages": [{"id": "id"}]}, {"labelIds": ["IMPORTANT"]}])
    resultado = c.ler_emails()
    assert resultado[0]["importante"] and not resultado[0]["nao_lido"]
    assert resultado[0]["texto"] == "conteúdo"
    assert c._get.call_args.kwargs["format"] == "minimal"


def test_fila_de_notificacoes_preserva_envios_concorrentes(monkeypatch, tmp_path):
    from pixeldigest import notify
    monkeypatch.setattr(notify, "PENDENTES", tmp_path / "pendentes.json")
    n = notify.Notificador({"notificacoes": {"discord": False, "celular": False, "desktop": False}})
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda i: n._guardar("discord", {"i": i}), range(40)))
    assert len(n._ler_pendentes()) == 40
    n._pool.shutdown()


def test_fechar_painel_mantem_motor_e_ctrl_q_encerra():
    import pygame
    from pixeldigest.ui.app import App
    app = App.__new__(App)
    app.cfg = config._mesclar(config.PADRAO, {"configuracao_concluida": True, "tela": {"manter_ativo": True}})
    app.widget_nativo, app.demo, app.rodando = True, False, True
    app.config_tela = None
    app.motor = Mock()
    app.tratar(pygame.event.Event(pygame.QUIT))
    assert app.proximo_modo is True and not app.rodando
    app.motor.encerrar.assert_not_called()
    app.tratar(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=pygame.KMOD_CTRL))
    assert app.proximo_modo is None


def test_motor_alerta_novidade_e_mostra_resumo_sem_usar_ia(monkeypatch, tmp_path):
    from pixeldigest import core
    cfg = config._mesclar(config.PADRAO, {"empresas": [], "demo": False})
    cfg["horarios"] = {"inicio_dia": __import__('datetime').time(7), "fim_dia": __import__('datetime').time(18)}
    cfg["notificacoes"] = {"discord": False, "celular": False, "desktop": False}
    monkeypatch.setattr(core.connectors, "montar", lambda cfg: ([], []))
    motor = core.Motor(cfg)
    motor.alertas_email = AlertasEmail(pasta=tmp_path)
    motor.avisar = Mock()
    motor.resumir_emails = Mock()
    c = SimpleNamespace(tipo="gmail", opcoes={"resumo_ia": False}, conta="c", email="voce@example.invalid", empresa="Pessoal",
                        nome="Google", mensagens=[dict(mensagem("a"), de="Loja", texto="Texto")], coletar=lambda: [])
    fonte = core.Fonte(c)
    motor.atualizar_fonte(fonte, forcar=True)
    motor.avisar.assert_not_called()
    c.mensagens.append(dict(mensagem("b", "Sua nota fiscal"), de="Loja", texto="Texto"))
    motor.atualizar_fonte(fonte, forcar=True)
    motor.avisar.assert_called_once()
    motor.resumir_emails.assert_not_called()
    assert motor.resumos_email[c.email]["fonte"] == "simples"
    motor.atualizar_fonte(fonte, forcar=True)
    motor.avisar.assert_called_once()
    motor.notificador._pool.shutdown()


def test_renovacao_de_token_usa_apenas_endpoint_google(tmp_path):
    c = google.GmailConector("Pessoal", {"conta": "teste", "agenda": False},
                             config._mesclar(config.PADRAO, {}))
    c.arquivo_token = tmp_path / "token.json"
    c.arquivo_token.write_text(json.dumps({"client_id": "id", "client_secret": "segredo", "refresh_token": "refresh",
                                         "token_uri": "https://exemplo.invalid/roubar"}))
    urls = []
    def responder(r):
        urls.append(str(r.url))
        return httpx.Response(200, json={"access_token": "renovado"})
    with httpx.Client(transport=httpx.MockTransport(responder)) as c.client:
        assert c._token() == "renovado"
    assert urls == ["https://oauth2.googleapis.com/token"]
