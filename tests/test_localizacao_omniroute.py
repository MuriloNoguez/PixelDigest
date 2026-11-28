import json
import os
from types import SimpleNamespace

import httpx
import pytest
from dotenv import dotenv_values

from pixeldigest import config, core, ia_gateway, localizacao, net, resumo_email


def cliente(funcao):
    return httpx.Client(transport=httpx.MockTransport(funcao))


def test_cep_preenche_endereco_e_coordenadas_sem_chave(monkeypatch):
    monkeypatch.setattr(localizacao, "nominatim", lambda *a, **kw: [{"lat": "-23.55", "lon": "-46.63", "type": "square"}])
    with cliente(lambda r: httpx.Response(200, json={"cep": "01001-000", "logradouro": "Praça da Sé", "bairro": "Sé", "localidade": "São Paulo", "uf": "SP"})) as c:
        r = localizacao.buscar_cep("01001-000", client=c)
    assert r["endereco"]["cidade"] == "São Paulo"
    assert r["endereco"]["logradouro"] == "Praça da Sé"
    assert r["lat"] == -23.55 and r["endereco"]["numero"] == ""
    assert r["origem"] == "cep" and "sem número" in r["precisao"]


@pytest.mark.parametrize("cep", ["123", "123456789", "0100A000", "01001/000"])
def test_cep_invalido_nao_faz_requisicao(cep):
    with cliente(lambda r: pytest.fail("não deveria consultar API")) as c:
        with pytest.raises(net.ApiError, match="8 números"):
            localizacao.buscar_cep(cep, client=c)


def test_cep_inexistente_e_falha_de_geocoding(monkeypatch):
    with cliente(lambda r: httpx.Response(200, json={"erro": True})) as c:
        with pytest.raises(net.ApiError, match="não encontrado"):
            localizacao.buscar_cep("99999999", client=c)
    def indisponivel(*a, **kw):
        raise net.ApiError("OSM", "indisponível")
    monkeypatch.setattr(localizacao, "nominatim", indisponivel)
    with cliente(lambda r: httpx.Response(200, json={"localidade": "Cidade", "uf": "SP"})) as c:
        r = localizacao.buscar_cep("01001000", client=c)
    assert r["endereco"]["cidade"] == "Cidade" and r["lat"] is None


def test_classificacao_sem_inventar_certeza():
    assert localizacao.classificar([{"landuse": "forest"}]) == "floresta"
    assert localizacao.classificar([{"landuse": "residential"}]) == "urbano"
    assert localizacao.classificar([{"natural": "grassland"}]) == "campo"
    assert localizacao.classificar([]) == "desconhecido"
    assert localizacao.classificar([{"landuse": "forest"}, {"landuse": "residential"}]) == "desconhecido"


def test_ip_nao_classifica_terreno_da_pessoa(monkeypatch):
    monkeypatch.setattr(localizacao, "detectar_ambiente", lambda *a: pytest.fail("IP não é terreno exato"))
    r = localizacao.enriquecer({"lat": -23.5, "lon": -46.6, "origem": "ip", "fuso": "America/Sao_Paulo"})
    assert r["ambiente_detectado"] == "desconhecido"


def test_overpass_consulta_area_contendo_ponto_e_falha_sem_impedir_endereco():
    def resposta(r):
        assert "is_in%28-23.5%2C-46.6%29" in r.content.decode()
        return httpx.Response(200, json={"elements": [{"tags": {"natural": "wood"}}]})
    with cliente(resposta) as c:
        assert localizacao.detectar_ambiente(-23.5, -46.6, client=c) == "floresta"
    with cliente(lambda r: httpx.Response(504)) as c:
        assert localizacao.detectar_ambiente(-23.5, -46.6, client=c) == "desconhecido"


def test_omniroute_catalogo_e_inferencia_usam_apenas_chave_do_roteador():
    def resposta(r):
        assert r.headers["Authorization"] == "Bearer chave-local"
        if r.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "meu-combo"}, {"id": "auto"}]})
        payload = json.loads(r.content)
        assert payload["model"] == "meu-combo" and not payload["stream"]
        return httpx.Response(200, json={"choices": [{"message": {"content": "OK"}}]})
    with cliente(resposta) as c:
        assert ia_gateway.modelos("http://localhost:20128/v1/", "chave-local", c) == ["auto", "meu-combo"]
        assert ia_gateway.completar("http://localhost:20128/v1", "chave-local", "meu-combo", [], c) == "OK"


def test_omniroute_rejeita_html_e_respostas_invalidas():
    with cliente(lambda r: httpx.Response(200, text="<html>dashboard</html>")) as c:
        with pytest.raises(net.ApiError, match="URL base"):
            ia_gateway.modelos("http://localhost:20128", client=c)
    with pytest.raises(net.ApiError):
        ia_gateway.url_base("https://chave@exemplo.test/v1")
    with pytest.raises(net.ApiError):
        ia_gateway.validar_resumo('{"resumo":"ok","pontos":[{"titulo":"sem campos"}]}')


@pytest.mark.parametrize("url", ["http://[", "http://localhost:porta/v1", "file:///tmp/modelos.json"])
def test_url_omniroute_invalida_vira_erro_claro(url):
    with pytest.raises(net.ApiError):
        ia_gateway.url_base(url)


def test_resumo_omniroute_cache_por_endpoint_modelo_e_conteudo(monkeypatch, tmp_path):
    monkeypatch.setattr(resumo_email, "CACHE", tmp_path / "cache.json")
    chamadas = []
    def completar(*args):
        chamadas.append(args)
        return '```json\n{"resumo":"Tudo certo","pontos":[]}\n```'
    monkeypatch.setattr(ia_gateway, "completar", completar)
    mensagens = [{"id": "1", "de": "Pessoa", "assunto": "Assunto", "texto": "Texto", "quando": 1}]
    def resumir(base="http://localhost:20128/v1"):
        return resumo_email.resumir("conta", mensagens, "chave", "auto", provedor="omniroute", base_url=base)
    assert resumir()["fonte"] == "ia"
    resumir()
    assert len(chamadas) == 1
    resumir("http://localhost:3000/v1")
    assert len(chamadas) == 2
    mensagens[0]["texto"] = "Texto novo com o mesmo ID"
    resumir("http://localhost:3000/v1")
    assert len(chamadas) == 3


def test_modelo_sem_json_cai_para_resumo_simples(monkeypatch, tmp_path):
    monkeypatch.setattr(resumo_email, "CACHE", tmp_path / "cache.json")
    monkeypatch.setattr(ia_gateway, "completar", lambda *a: "não sou JSON")
    r = resumo_email.resumir("conta", [{"id": "1", "de": "Pessoa", "assunto": "Olá", "texto": "texto"}],
                             "chave", "auto", provedor="omniroute", base_url="http://localhost:20128/v1")
    assert r["fonte"] == "simples"
    assert not resumo_email.CACHE.exists()


def test_env_local_e_criado_sem_sobrescrever_chaves(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ARQ_ENV", tmp_path / ".env")
    assert config.inicializar_env()
    assert dotenv_values(config.ARQ_ENV)["ANTHROPIC_API_KEY"] == ""
    assert dotenv_values(config.ARQ_ENV)["OMNIROUTE_MODEL"] == "auto"
    if os.name == "posix":
        assert config.ARQ_ENV.stat().st_mode & 0o777 == 0o600
    config.ARQ_ENV.write_text("OMNIROUTE_API_KEY=chave-preservada\n")
    assert not config.inicializar_env()
    assert dotenv_values(config.ARQ_ENV)["OMNIROUTE_API_KEY"] == "chave-preservada"


def test_fuso_invalido_e_json_invalido_viram_erros_claros():
    cfg = config._mesclar(config.PADRAO, {"usuario": {"fuso": "Não/Existe"}})
    with pytest.raises(config.ConfigError, match="fuso horário"):
        config.preparar(cfg)
    with cliente(lambda r: httpx.Response(200, text="HTML")) as c:
        with pytest.raises(net.ApiError, match="JSON inválida"):
            net.get_json("Teste", "https://exemplo.test", client=c)


def test_motor_encaminha_emails_ao_provedor_e_modelo_escolhidos(monkeypatch, tmp_path):
    monkeypatch.setattr(core, "DATA", tmp_path)
    monkeypatch.setenv("OMNIROUTE_BASE_URL", "http://localhost:20128/v1")
    monkeypatch.setenv("OMNIROUTE_API_KEY", "chave-do-router")
    monkeypatch.setenv("OMNIROUTE_MODEL", "meu-combo")
    cfg = config.preparar(config._mesclar(config.PADRAO, {"ia": {"provedor": "omniroute"}}))
    recebidos = []
    def resumir(*a, **kw):
        recebidos.append((a, kw))
        return {"resumo": "OK", "pontos": []}
    monkeypatch.setattr(resumo_email, "resumir", resumir)
    m = core.Motor(cfg)
    try:
        m.resumir_emails(SimpleNamespace(email="conta", empresa="Empresa", mensagens=[{"id": "1"}]))
        evento, dados = m.eventos.get(timeout=2)
        assert evento == "emails"
        args, kw = recebidos[0]
        assert args[2:] == ("chave-do-router", "meu-combo")
        assert kw == {"provedor": "omniroute", "base_url": "http://localhost:20128/v1"}
    finally:
        m.notificador._pool.shutdown()


def test_resposta_de_local_antigo_nao_sobrescreve_nova_escolha():
    from pixeldigest.ui.settings import TelaConfig
    tela = TelaConfig.__new__(TelaConfig)
    tela.cfg = config._mesclar(config.PADRAO, {})
    tela.dados = {}
    tarefas = []
    tela.rodar = lambda *a, **kw: tarefas.append(kw["depois"])
    tela.escolher_local({"local": "Primeiro", "lat": 1, "lon": 2})
    tela.escolher_local({"local": "Segundo", "lat": 3, "lon": 4})
    tarefas[0]({"fuso": "Europe/London", "ambiente_detectado": "floresta"})
    assert tela.cfg["clima"]["local"] == "Segundo"
    assert tela.cfg["usuario"]["fuso"] == "America/Sao_Paulo"
    tarefas[1]({"fuso": "America/Manaus", "ambiente_detectado": "campo"})
    assert tela.cfg["usuario"]["fuso"] == "America/Manaus"
    assert tela.cfg["clima"]["ambiente_detectado"] == "campo"


def test_nao_salva_configuracao_enquanto_consulta_local_esta_pendente():
    from pixeldigest.ui.settings import TelaConfig
    tela = TelaConfig.__new__(TelaConfig)
    tela.pendentes = 1
    tela.salvar()
    assert "Aguarde" in tela.erro_salvar


def test_cenarios_renderizam_distintos_com_chuva(monkeypatch):
    import pygame
    from datetime import datetime
    from pixeldigest.ui.scene import Cena
    hashes = set()
    for ambiente in ("urbano", "floresta", "campo"):
        c = Cena(180, 320)
        c.ambiente = ambiente
        c.definir_clima(preset="chuva")
        c.vis = dict(c.alvo)
        quadro = c.draw(datetime(2026, 11, 27, 15))
        assert quadro.get_size() == (180, 320)
        hashes.add(hash(pygame.image.tobytes(quadro, "RGB")))
    assert len(hashes) == 3
