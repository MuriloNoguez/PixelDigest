"""Leitura visual das mesmas métricas no painel e no widget."""
import pygame

from . import font


def desenhar(superficie, rect, medidas, tema, compacto=False):
    pygame.draw.rect(superficie, tema["fundo"], rect)
    dados = [("CPU", medidas.cpu), ("RAM", medidas.ram), ("Disco", medidas.disco)]
    for i, (nome, valor) in enumerate(dados):
        if compacto:
            w = rect.w // 3
            x, y, largura = rect.x + i * w + 12, rect.y + 8, w - 24
        else:
            x, y, largura = rect.x + 16, rect.y + 12 + i * 58, rect.w - 32
        superficie.blit(font.render(nome, 1, tema["suave"]), (x, y))
        texto = "…" if valor is None else f"{valor:.0f}%"
        cor = (255, 192, 113) if valor is not None and valor >= 85 else tema["destaque"]
        numero = font.render(texto, 2, cor)
        superficie.blit(numero, (x + largura - numero.get_width(), y - 2))
        barra = pygame.Rect(x, y + 27, largura, 5)
        pygame.draw.rect(superficie, tema["ativo"], barra)
        if valor is not None:
            pygame.draw.rect(superficie, cor, (barra.x, barra.y, int(largura * max(0, min(100, valor)) / 100), barra.h))
    if not compacto:
        detalhe = (f"RAM {medidas.ram_usada / 2**30:.1f} / {medidas.ram_total / 2**30:.1f} GiB"
                   if medidas.ram is not None else "Aguardando leitura da memória")
        superficie.blit(font.render(detalhe, 1, tema["suave"]), (rect.x + 16, rect.y + 184))
