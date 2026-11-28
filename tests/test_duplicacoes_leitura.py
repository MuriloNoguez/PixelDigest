from datetime import datetime
import copy
import json

import pytest

from pixeldigest import config, digest
from pixeldigest.models import Item, URGENTE


def grupo(nome, conta, **opcoes):
    return {"nome": nome, "ativa": True, "conectores": [
        {"tipo": "gmail", "conta": conta, "credenciais": "", "agenda": True, "resumo_ia": False, **opcoes}]}


def test_limpeza_consolida_vazios_sem_remover_logins_ou_credenciais(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "TOKENS", tmp_path)
    token = tmp_path / "google-preservar.json"
    token.write_text('{"refresh_token":"preservar"}')
    grupos = [grupo("Pessoal", "primeira", email="pessoa@example.invalid"),
              grupo("Pessoal 2", "vazia1"), grupo("Pessoal 3", "vazia2"),
              grupo("Pessoal 4", "com-json", credenciais="meu-cliente.json"),
              grupo("Nome escolhido", "personalizada"), grupo("Pessoal 5", "preservar")]
    antes = copy.deepcopy(grupos)
    limpo, removidas = config.limpar_conexoes_vazias({"empresas": grupos})
    assert removidas == 1 and len(limpo["empresas"]) == 5
    assert grupos == antes
    assert token.read_text() == '{"refresh_token":"preservar"}'
    assert limpo["empresas"][0]["conectores"][0]["email"] == "pessoa@example.invalid"


def test_resumos_nao_repetem_mesmo_item_e_preservam_outros_contextos():
    item = Item("A", "gmail", "email", "Assunto", id="1")
    outro = Item("B", "gmail", "email", "Assunto", id="1")
    itens = digest.ordenar([item, copy.deepcopy(item), outro])
    assert itens == [item, outro]


def test_itens_sem_id_com_detalhes_diferentes_nao_sao_confundidos():
    a = Item("A", "x", "tarefa", "Revisar", detalhe="Contrato")
    b = Item("A", "x", "tarefa", "Revisar", detalhe="Relatório")
    assert digest.ordenar([a, b]) == [a, b]


def test_alerta_urgente_repetido_no_lote_so_e_contado_uma_vez():
    item = Item("A", "slack", "mensagem", "Urgente", id="1", prioridade=URGENTE)
    vistos = digest.Vistos(persistir=False)
    assert vistos.novos([item, copy.deepcopy(item)]) == [item]
    assert vistos.novos([item]) == []


@pytest.mark.parametrize("texto", ["usuario: [", "- item", "empresas: errado", "empresas: [errado]"])
def test_configuracao_invalida_produz_erro_claro_sem_alterar_arquivo(monkeypatch, tmp_path, texto):
    p = tmp_path / "config.yaml"
    p.write_text(texto)
    monkeypatch.setattr(config, "ARQ_CONFIG", p)
    monkeypatch.setattr(config, "ARQ_ENV", tmp_path / ".env")
    with pytest.raises(config.ConfigError):
        config.carregar_bruto()
    assert p.read_text() == texto


def test_cache_antigo_repetido_e_lido_sem_duplicacoes(monkeypatch, tmp_path):
    monkeypatch.setattr(digest, "DATA", tmp_path)
    item = Item("A", "gmail", "email", "Assunto", id="1").to_dict()
    agora = datetime.now()
    (tmp_path / f"digest-{agora:%Y-%m-%d}.json").write_text(json.dumps({"gerado_em": agora.isoformat(), "itens": [item, item]}))
    assert len(digest.carregar_hoje().itens) == 1


def test_fontes_de_leitura_sao_suavizadas_e_incluidas_no_projeto():
    from pixeldigest.ui import font
    for nome in ("texto", "rotulo"):
        assert (font.PASTA / font.ARQUIVOS[nome]).is_file()
        superficie = font.render("Conexões · ação · informação", 2, (255, 255, 255), familia=nome)
        alphas = {superficie.get_at((x, y)).a for x in range(superficie.get_width()) for y in range(superficie.get_height())}
        assert any(0 < a < 255 for a in alphas)
    assert font.entrelinha(2) > font.altura(2)
