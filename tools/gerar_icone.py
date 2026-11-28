"""Exporta a marca na grade 32x32 como SVG, PNGs e ICO multirresolução."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
import pygame

PASTA=Path(__file__).resolve().parents[1]/'packaging/assets'
TAMANHOS=(16,24,32,48,64,128,256)


def gerar():
    # Formas mantidas na grade 32x32; cada retângulo é descrito no mesmo SVG.
    # A rasterização reproduz a geometria vetorial, sem dependências extras.
    pygame.init()
    s=pygame.Surface((32,32),pygame.SRCALPHA)
    s.fill((0,0,0,0))
    pygame.draw.polygon(s,'#263b55',[(6,2),(25,2),(25,4),(27,4),(27,6),(29,6),(29,25),(27,25),(27,27),(25,27),(25,29),(6,29),(6,27),(4,27),(4,25),(2,25),(2,6),(4,6),(4,4),(6,4)])
    pygame.draw.polygon(s,'#101c2d',[(6,4),(25,4),(25,6),(27,6),(27,25),(25,25),(25,27),(6,27),(6,25),(4,25),(4,6),(6,6)])
    for rect in [(8,8,4,18),(12,8,8,4),(20,10,4,8),(12,16,8,4)]:
        pygame.draw.rect(s,'#80c7ff',rect)
    pygame.draw.rect(s,'#e4f4ff',(8,8,12,2))
    pygame.draw.rect(s,'#101c2d',(22,2,8,8))
    pygame.draw.rect(s,'#ffc761',(24,4,4,4))
    # SVG e bitmaps saem da mesma grade: nenhuma variante possui desenho diferente.
    svg=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','width':'512','height':'512',
                         'viewBox':'0 0 32 32','shape-rendering':'crispEdges','role':'img','aria-label':'PixelDigest'})
    for y in range(32):
        x=0
        while x<32:
            cor=s.get_at((x,y))
            inicio=x
            while x<32 and s.get_at((x,y))==cor:
                x+=1
            if cor.a:
                ET.SubElement(svg,'rect',{'x':str(inicio),'y':str(y),'width':str(x-inicio),'height':'1',
                                         'fill':'#%02x%02x%02x'%(cor.r,cor.g,cor.b)})
    ET.indent(svg)
    (PASTA/'pixeldigest.svg').write_text(ET.tostring(svg,encoding='unicode')+'\n')
    blocos=[]
    for tamanho in TAMANHOS:
        img=pygame.transform.scale(s,(tamanho,tamanho))
        arquivo=PASTA/f'pixeldigest-{tamanho}.png'
        pygame.image.save(img,arquivo)
        blocos.append((tamanho,arquivo.read_bytes()))
    pygame.image.save(pygame.transform.scale(s,(512,512)),PASTA/'pixeldigest.png')
    inicio=6+16*len(blocos)
    diretorio=[]
    imagens=[]
    for tamanho,png in blocos:
        dimensao=0 if tamanho==256 else tamanho
        diretorio.append(struct.pack('<BBBBHHII',dimensao,dimensao,0,0,1,32,len(png),inicio))
        imagens.append(png)
        inicio+=len(png)
    (PASTA/'pixeldigest.ico').write_bytes(struct.pack('<HHH',0,1,len(blocos))+b''.join(diretorio)+b''.join(imagens))
    pygame.quit()


if __name__=='__main__':
    gerar()
