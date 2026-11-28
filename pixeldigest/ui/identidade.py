"""A mesma marca na janela pygame, widgets GTK e arquivos instalados."""
from pathlib import Path


def arquivo_icone():
    raiz=Path(__file__).resolve().parents[2]
    for caminho in (raiz/'pixeldigest.png',raiz/'packaging/assets/pixeldigest.png'):
        if caminho.is_file():
            return caminho
    return None


def aplicar_pygame():
    import pygame
    caminho=arquivo_icone()
    if caminho:
        pygame.display.set_icon(pygame.image.load(str(caminho)))
