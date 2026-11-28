"""CEP e classificação aproximada do entorno; chamadas somente por ação do usuário."""
import re
import threading
import time

from . import net

UA = {"User-Agent": "PixelDigest/1.0 (https://github.com/Numenone/PixelDigest)"}
_trava = threading.Lock()
_ultima = 0.0
_cache = {}


def nominatim(caminho, *, client=None, **params):
    """Cache em memória e no máximo uma chamada por segundo ao serviço público."""
    global _ultima
    chave = (caminho, tuple(sorted(params.items())))
    with _trava:
        if chave in _cache:
            return _cache[chave]
        time.sleep(max(0, 1.05 - (time.monotonic() - _ultima)))
        try:
            dados = net.get_json("OpenStreetMap", "https://nominatim.openstreetmap.org/" + caminho,
                                 params=params, headers=UA, retries=1, client=client)
        finally:
            _ultima = time.monotonic()
        _cache[chave] = dados
        return dados


def buscar_cep(texto, client=None):
    texto = texto.strip()
    if not re.fullmatch(r"[0-9]{5}-?[0-9]{3}", texto):
        raise net.ApiError("CEP", "digite 8 números, no formato 00000-000")
    cep = texto.replace("-", "")
    d = net.get_json("ViaCEP", f"https://viacep.com.br/ws/{cep}/json/", client=client)
    if d.get("erro") or not d.get("localidade"):
        raise net.ApiError("CEP", "CEP não encontrado")
    endereco = {"cep": d.get("cep", cep), "logradouro": d.get("logradouro", ""),
                "bairro": d.get("bairro", ""), "cidade": d["localidade"], "uf": d.get("uf", ""),
                "numero": "", "complemento": ""}
    local = ", ".join(v for v in (endereco["logradouro"], endereco["bairro"], endereco["cidade"], endereco["uf"], "Brasil") if v)
    resultado = {"local": local, "cidade": endereco["cidade"], "endereco": endereco,
                 "lat": None, "lon": None, "origem": "cep", "precisao": "sem coordenadas"}
    try:
        for consulta, precisao in ((local, "CEP/endereço, sem número"),
                                   (f"{endereco['cidade']}, {endereco['uf']}, Brasil", "cidade")):
            achados = nominatim("search", client=client, q=consulta, format="jsonv2", limit=1, countrycodes="br")
            if achados:
                if not endereco["logradouro"] or achados[0].get("type") in {"city", "town", "village", "administrative"}:
                    precisao = "cidade"
                resultado.update(lat=round(float(achados[0]["lat"]), 5), lon=round(float(achados[0]["lon"]), 5), precisao=precisao)
                break
    except net.ApiError:
        pass  # o endereço continua útil quando o geocodificador está indisponível
    return resultado


def classificar(tags):
    encontrados = set()
    for t in tags:
        if t.get("landuse") == "forest" or t.get("natural") == "wood":
            encontrados.add("floresta")
        elif t.get("landuse") in {"residential", "commercial", "industrial", "retail"}:
            encontrados.add("urbano")
        elif t.get("landuse") in {"farmland", "farmyard", "meadow", "orchard", "vineyard"} or t.get("natural") in {"grassland", "scrub", "heath"}:
            encontrados.add("campo")
    # Sobreposições ou ausência de mapeamento não dão uma classificação confiável.
    return encontrados.pop() if len(encontrados) == 1 else "desconhecido"


def detectar_ambiente(lat, lon, client=None):
    lat, lon = float(lat), float(lon)
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise net.ApiError("Ambiente", "coordenadas inválidas")
    query = (f'[out:json][timeout:10];is_in({lat},{lon})->.a;'
             '(area.a["landuse"];area.a["natural"];);out tags;')
    try:
        d = net.request("OpenStreetMap/Overpass", "POST", "https://overpass-api.de/api/interpreter",
                        data={"data": query}, headers=UA, client=client, retries=1, timeout=15).json()
        return classificar(e.get("tags", {}) for e in d.get("elements", []))
    except (net.ApiError, ValueError):
        return "desconhecido"


def enriquecer(local):
    from .assistente import fuso_do_local
    r = dict(local)
    if r.get("lat") is None or r.get("lon") is None:
        return r
    if not r.get("fuso"):
        try:
            r["fuso"] = fuso_do_local(r["lat"], r["lon"])
        except net.ApiError:
            pass
    # O centro da cidade (IP/fallback) não representa o terreno da pessoa.
    if r.get("precisao") == "cidade" or r.get("origem") == "ip":
        r["ambiente_detectado"] = "desconhecido"
    else:
        r["ambiente_detectado"] = detectar_ambiente(r["lat"], r["lon"])
    return r
