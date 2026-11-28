"""Carrega, valida e salva a configuração.

Tudo é configurado pela tela de Configurações do próprio app. Ela grava em dois arquivos:
- config.yaml: o que monitorar (empresas, serviços, horários, local do clima). Sem segredos.
- .env: as chaves de API e tokens (requisito 4). Nunca vai para o GitHub (.gitignore).

No config.yaml cada chave aparece só pelo NOME da variável (ex.: token_env: PD_MINHA_EMPRESA_SLACK_TOKEN).
O valor de verdade só existe no .env.
"""
import copy
import os
import re
import json
import tempfile
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from dotenv import load_dotenv, set_key

ROOT = Path(__file__).resolve().parent.parent  # recursos distribuídos, somente leitura
from .paths import diretorios
CONFIG_DIR, DATA = diretorios()
TOKENS = CONFIG_DIR / "tokens"
ARQ_CONFIG = CONFIG_DIR / "config.yaml"
ARQ_ENV = CONFIG_DIR / ".env"

TIPOS = {"slack", "clickup", "gmail", "todoist"}

PADRAO = {
    "configuracao_concluida": False,
    "demo": False,
    "usuario": {"nome": "", "fuso": "America/Sao_Paulo"},
    "clima": {"local": "", "lat": None, "lon": None, "ambiente": "automatico", "ambiente_detectado": "desconhecido"},
    "horarios": {"inicio_dia": "07:00", "fim_dia": "18:00"},
    "notificacoes": {"discord": True, "celular": True, "desktop": True, "telegram": False},
    "ia": {"provedor": "anthropic", "modelo": "claude-opus-5-5"},
    "tela": {"orientacao": "automatica", "resolucao": "1280x720", "tela_cheia": False,
             "widget": False, "sempre_no_topo": False, "tema": "original", "bandeja_ao_fechar": True},
    "widgets": {"configurado": False, "instancias": []},
    "lembretes": {"antecedencia": 15},
    "alertas_sistema": {"ativo": True, "cpu": 90, "cpu_segundos": 300, "disco": 90, "bateria": 20},
    "empresas": [],
}


class ConfigError(Exception):
    pass


def env(nome, obrigatorio=True):
    """Lê uma variável do .env com mensagem clara quando falta."""
    valor = os.getenv(nome, "").strip()
    if obrigatorio and not valor:
        raise ConfigError(f"falta a chave {nome} (preencha em Configurações > Conexões)")
    return valor


def existe():
    """True se o usuário já salvou as configurações alguma vez."""
    return ARQ_CONFIG.exists()


def precisa_configurar(cfg):
    return not cfg.get("demo") and not cfg.get("configuracao_concluida", True)


def _mesclar(base, novo):
    """Completa o que faltar em 'novo' com os valores padrão."""
    saida = copy.deepcopy(base)
    for k, v in (novo or {}).items():
        saida[k] = _mesclar(saida[k], v) if isinstance(v, dict) and isinstance(saida.get(k), dict) else v
    return saida


def carregar_bruto(caminho=None):
    """config.yaml do jeito que está no arquivo (horários como texto), já com os padrões."""
    load_dotenv(ARQ_ENV, override=True, interpolate=False)
    caminho = Path(caminho) if caminho else ARQ_CONFIG
    dados = {}
    if caminho.exists():
        try:
            with open(caminho, encoding="utf-8") as f:
                dados = yaml.safe_load(f) or {}
        except (OSError, yaml.YAMLError) as exc:
            raise ConfigError("Não foi possível ler a configuração YAML. O arquivo foi preservado; corrija sua estrutura antes de salvar.") from exc
        if not isinstance(dados, dict):
            raise ConfigError("A configuração deve ser um mapa YAML de opções, não uma lista ou texto.")
        # Configurações anteriores ao assistente continuam válidas.
        dados.setdefault("configuracao_concluida", True)
    # compatibilidade com a versão antiga, que usava "cidade"
    if "cidade" in dados and "clima" not in dados:
        dados["clima"] = {"local": dados.pop("cidade")}
    return limpar_conexoes_vazias(_mesclar(PADRAO, dados))[0]


def limpar_conexoes_vazias(bruto, segredos=None):
    """Consolida rascunhos automáticos vazios; nunca remove login/credencial preenchida."""
    saida = copy.deepcopy(bruto)
    vistos, grupos, removidas = set(), [], 0
    nomes = {"gmail": "Pessoal", "slack": "Slack", "clickup": "ClickUp"}
    empresas = saida.get("empresas", [])
    if not isinstance(empresas, list):
        raise ConfigError("empresas deve ser uma lista de contas na configuração")
    for emp in empresas:
        if not isinstance(emp, dict) or not isinstance(emp.get("conectores", []), list):
            raise ConfigError("cada conta deve ser um mapa com uma lista de conectores")
        conectores = emp.get("conectores", [])
        unicos = []
        for con in conectores:
            if not isinstance(con, dict):
                raise ConfigError("cada conector deve ser um mapa com seu tipo e suas opções")
            if con not in unicos:
                unicos.append(con)
            else:
                removidas += 1
        emp["conectores"] = unicos
        candidato = len(unicos) == 1 and emp.get("ativa", True)
        con = unicos[0] if candidato else {}
        tipo = con.get("tipo")
        nome = nomes.get(tipo)
        automatico = nome and re.fullmatch(re.escape(nome) + r"(?: [0-9]+)?", emp.get("nome", ""))
        campos = {"tipo", "conta", "credenciais", "agenda", "resumo_ia"} if tipo == "gmail" else (
            {"tipo", "token_env", "meu_id", "canais", "incluir_dms"} if tipo == "slack" else {"tipo", "token_env", "equipe_id"})
        token = (segredos or {}).get(con.get("token_env"), os.getenv(con.get("token_env", ""), ""))
        preenchido = (con.get("email") or con.get("credenciais") or token or con.get("meu_id") or
                      con.get("canais") or con.get("equipe_id") or
                      (tipo == "gmail" and (TOKENS / f"google-{con.get('conta', 'padrao')}.json").exists()))
        if candidato and automatico and not preenchido and set(con).issubset(campos):
            identidade = json.dumps({k: v for k, v in con.items() if k not in {"conta", "token_env"}}, sort_keys=True)
            if identidade in vistos:
                removidas += 1
                continue
            vistos.add(identidade)
        grupos.append(emp)
    saida["empresas"] = grupos
    return saida, removidas


def _hora(texto, campo):
    try:
        h, m = str(texto).split(":")
        return time(int(h), int(m))
    except ValueError:
        raise ConfigError(f"horário inválido em '{campo}': {texto} (use HH:MM)") from None


def preparar(bruto, demo=False):
    """Converte o config bruto no formato usado pelo programa e valida."""
    cfg = copy.deepcopy(bruto)
    u = cfg["usuario"]
    u["nome"] = u.get("nome") or "você"
    try:
        ZoneInfo(u["fuso"])
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        raise ConfigError("fuso horário inválido; escolha um fuso nas Configurações") from None
    h = cfg["horarios"]
    h["inicio_dia"] = _hora(h["inicio_dia"], "início do dia")
    h["fim_dia"] = _hora(h["fim_dia"], "fim do dia")
    for emp in cfg["empresas"]:
        if not emp.get("nome"):
            raise ConfigError("toda empresa precisa de um nome")
        emp.setdefault("cor", "#5ab0ff")
        emp.setdefault("ativa", True)            # empresa desligada = nenhum serviço dela roda
        for con in emp.setdefault("conectores", []):
            if con.get("tipo") not in TIPOS:
                raise ConfigError(f"{emp['nome']}: serviço '{con.get('tipo')}' não existe")
            regras = con.get("regras", [])
            if not isinstance(regras, list) or len(regras) > 30 or any(
                    not isinstance(r, dict) or r.get("campo") not in {"remetente","dominio","assunto"}
                    or r.get("acao") not in {"avisar","ignorar","destacar"}
                    or not isinstance(r.get("valor"), str) or len(r["valor"]) > 300 for r in regras):
                raise ConfigError("Regras de e-mail inválidas; revise remetente, domínio ou assunto")
    silencio = cfg.get("notificacoes", {}).get("silencio", {})
    for campo in ("inicio", "fim"):
        _hora(silencio.get(campo, "22:00" if campo == "inicio" else "07:00"), "horário de silêncio")
    if cfg.get("lembretes", {}).get("antecedencia", 15) not in (0, 5, 15, 30):
        raise ConfigError("Escolha um lembrete de 5, 15 ou 30 minutos, ou desative")
    from .widgets_desktop import validar as validar_widgets
    validar_widgets(cfg.get("widgets", {}))
    cfg["demo"] = bool(demo or cfg.get("demo"))
    DATA.mkdir(parents=True, exist_ok=True)
    TOKENS.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        DATA.chmod(0o700)
        TOKENS.chmod(0o700)
    return cfg


def carregar(caminho=None, demo=False):
    """Atalho: lê o config.yaml + .env e devolve pronto para usar."""
    return preparar(carregar_bruto(caminho), demo)


def nome_segredo(*partes):
    """('Minha Empresa', 'slack', 'token') -> 'PD_MINHA_EMPRESA_SLACK_TOKEN'."""
    texto = "_".join(partes)
    return "PD_" + re.sub(r"[^A-Z0-9]+", "_", texto.upper()).strip("_")


def salvar(bruto, segredos):
    """Grava o config.yaml (sem segredos) e as chaves no .env.

    segredos: {NOME_DA_VARIAVEL: valor}. Valor vazio apaga a chave.
    """
    for nome, valor in segredos.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nome):
            raise ConfigError("Nome de variável de ambiente inválido")
        if any(c in str(valor or "") for c in ("\n", "\r", "\x00")):
            raise ConfigError("Credenciais devem ocupar uma única linha; confira o valor colado")
    ARQ_ENV.parent.mkdir(parents=True, exist_ok=True)
    ARQ_ENV.touch(exist_ok=True)
    if os.name == "posix":
        ARQ_ENV.chmod(0o600)
    for nome, valor in segredos.items():
        valor = (valor or "").strip()
        set_key(str(ARQ_ENV), nome, valor, quote_mode="always")
        os.environ[nome] = valor
    if os.name == "posix":
        ARQ_ENV.chmod(0o600)
    gravar_atomico(ARQ_CONFIG, "# Gerado pelo PixelDigest. As chaves ficam no .env.\n" +
                   yaml.safe_dump(bruto, allow_unicode=True, sort_keys=False))


def gravar_atomico(caminho, texto):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=caminho.parent, delete=False) as f:
            temporario = Path(f.name)
            if os.name == "posix":
                os.fchmod(f.fileno(), 0o600)
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporario, caminho)
    finally:
        if temporario:
            temporario.unlink(missing_ok=True)


def salvar_rascunho(dados):
    dados = {**dados, "config_path": str(ARQ_CONFIG.resolve())}
    gravar_atomico(DATA / "config-rascunho.json", json.dumps(dados, ensure_ascii=False))


def carregar_rascunho():
    try:
        dados = json.loads((DATA / "config-rascunho.json").read_text(encoding="utf-8"))
        if (isinstance(dados, dict) and dados.get("config_path") == str(ARQ_CONFIG.resolve())
                and isinstance(dados.get("cfg"), dict) and isinstance(dados.get("chaves"), dict)):
            return dados
    except (OSError, ValueError):
        pass
    return None


def apagar_rascunho():
    (DATA / "config-rascunho.json").unlink(missing_ok=True)


def inicializar_env():
    """Cria somente se faltar; nunca substitui chaves já preenchidas."""
    ARQ_ENV.parent.mkdir(parents=True, exist_ok=True)
    modelo = ROOT / ".env.example"
    try:
        fd = os.open(ARQ_ENV, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(modelo.read_text(encoding="utf-8"))
    return True


def cor_rgb(hexa):
    """'#3fa7ff' vira (63, 167, 255)."""
    hexa = hexa.lstrip("#")
    return tuple(int(hexa[i:i + 2], 16) for i in (0, 2, 4))
