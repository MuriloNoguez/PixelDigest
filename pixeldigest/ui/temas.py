"""Paletas dos painéis; o cenário continua respondendo à hora e ao clima."""
TEMAS = {
    "original": {"nome": "Cidade", "fundo": (10, 12, 22), "destaque": (120, 190, 255),
                 "texto": (240, 242, 248), "suave": (186, 201, 222), "ativo": (34, 42, 66)},
    "floresta": {"nome": "Floresta", "fundo": (12, 29, 24), "destaque": (151, 221, 156),
                 "texto": (235, 248, 229), "suave": (186, 211, 189), "ativo": (30, 63, 46)},
    "ameixa": {"nome": "Ameixa", "fundo": (31, 17, 35), "destaque": (233, 172, 220),
               "texto": (251, 237, 248), "suave": (219, 192, 215), "ativo": (64, 35, 65)},
}
OPCOES = [(chave, tema["nome"]) for chave, tema in TEMAS.items()]


def obter(nome):
    return TEMAS.get(nome, TEMAS["original"])
