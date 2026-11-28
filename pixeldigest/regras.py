"""Regras locais por endereço, domínio ou trecho do assunto, sem regex executável."""
from email.utils import parseaddr


def avaliar(mensagem, regras):
    endereco = parseaddr(mensagem.get('remetente', mensagem.get('de', '')))[1].casefold()
    assunto = mensagem.get('assunto', '').casefold()
    acao = None
    for regra in regras or []:
        if not regra.get('ativa', True):
            continue
        alvo = regra.get('valor', '').strip().casefold()
        if not alvo:
            continue
        campo = regra.get('campo', 'remetente')
        combina = (endereco == alvo if campo == 'remetente' else
                   endereco.rpartition('@')[2] == alvo.lstrip('@') if campo == 'dominio' else
                   alvo in assunto if campo == 'assunto' else False)
        if combina:
            if regra.get('acao') == 'ignorar':
                return 'ignorar'
            acao = regra.get('acao')
    return acao
