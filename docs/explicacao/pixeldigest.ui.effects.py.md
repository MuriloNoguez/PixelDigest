# `pixeldigest/ui/effects.py`

[Voltar ao índice](README.md) · [Ver o arquivo](../../pixeldigest/ui/effects.py)

Animações que aparecem por cima da tela: bom dia, fim do expediente e avisos rápidos (toasts).

### Linhas 1 a 8

```python
"""Animações que aparecem por cima da tela.

Cada efeito tem um tempo de vida (dur) e dois desenhos opcionais:
- draw_baixa(surf): desenha no cenário pequeno (320x180), vira pixel grande;
- draw(tela): desenha na tela grande (1280x720), para textos e cartões.

Efeitos: BomDia (07:00), FimDia (18:00) e Toast (aviso rápido).
"""
```

Docstring: cada efeito tem uma duração e dois desenhos opcionais, um no cenário pequeno (que vira pixel grande ao ampliar) e outro na tela grande (textos e cartões).

### Linha 9

```python
import math
```

Importa `math` (seno e cosseno para os movimentos).

### Linha 10

```python
import random
```

Importa `random` (posição das estrelas do fim do expediente).

### Linha 12

```python
import pygame
```

Importa o pygame.

### Linha 14

```python
from . import font
```

Importa as fontes.

### Linhas 16 a 19

```python
# Centro horizontal e altura do texto grande; a tela principal ajusta conforme a orientação
CX = 640
BANNER_Y = 250
LARGURA_TELA = 1280
```

Centro horizontal, altura do texto grande e largura da tela. A tela principal muda esses valores quando troca de orientação (na vertical o centro é 360, não 640).

### Linha 22

```python
def ease_out_back(t):
```

Função de suavização (easing) "ease out back".

### Linha 23

```python
    """Passa um pouco do ponto e volta (efeito 'mola')."""
```

Docstring: passa um pouco do ponto e volta, como uma mola.

### Linhas 24 a 26

```python
    c = 1.7
    t -= 1
    return 1 + (c + 1) * t ** 3 + c * t ** 2
```

Fórmula clássica: recebe o progresso de 0 a 1 e devolve um valor que passa de 1 perto do fim e volta para 1. O `c` controla o quanto passa.

### Linha 29

```python
def centro(tela, surf, y, cx=None):
```

Desenha uma imagem centralizada na horizontal.

### Linha 30

```python
    cx = CX if cx is None else cx          # CX muda com a orientação: lê o valor na hora
```

Lê o `CX` na hora da chamada (o comentário explica por quê: ele muda com a orientação; se fosse valor padrão do parâmetro, ficaria congelado no valor inicial).

### Linha 31

```python
    tela.blit(surf, (cx - surf.get_width() // 2, y))
```

Desenha com o centro em `cx`.

### Linha 34

```python
class Efeito:
```

Classe base dos efeitos.

### Linha 35

```python
    dur = 3.0
```

Duração padrão de 3 segundos.

### Linhas 37 a 39

```python
    def __init__(self):
        self.t = 0.0
        self.vivo = True
```

Tempo decorrido e se está vivo.

### Linhas 41 a 44

```python
    def update(self, dt):
        self.t += dt
        if self.t >= self.dur:
            self.vivo = False
```

A cada quadro soma o tempo; quando passa da duração, o efeito morre (`vivo = False`) e a tela tira ele da lista.

### Linhas 46 a 50

```python
    def draw_baixa(self, surf):
        pass

    def draw(self, tela):
        pass
```

Desenhos vazios; cada efeito sobrescreve o que precisar.

### Linhas 53 a 54

```python
class Banner(Efeito):
    """Texto grande com as letras caindo uma a uma."""
```

Texto grande com as letras caindo uma por uma.

### Linhas 56 a 59

```python
    def __init__(self, texto, sub="", cor=(255, 255, 255), dur=4.5, y=None):
        super().__init__()
        self.texto, self.sub, self.cor, self.dur = texto.upper(), sub, cor, dur
        self.y = BANNER_Y if y is None else y
```

Guarda texto (em maiúsculas), subtítulo, cor, duração e altura.

### Linhas 61 a 62

```python
    def alpha(self):
        return max(0, min(255, int(255 * (self.dur - self.t) / 0.6)))
```

Transparência: some nos últimos 0,6 segundo (de 255 a 0), limitada entre 0 e 255.

### Linha 64

```python
    def draw(self, tela):
```

Desenha.

### Linhas 65 a 66

```python
        # o maior tamanho que cabe na largura da tela (vertical é mais estreita)
        escala = next((e for e in (6, 5, 4, 3) if font.largura(self.texto, e, "titulo") <= LARGURA_TELA - 60), 3)
```

Escolhe o maior tamanho de letra que cabe na largura da tela (o layout vertical é mais estreito).

### Linhas 67 a 68

```python
        largura = font.largura(self.texto, escala, "titulo")
        x0 = CX - largura // 2
```

Largura total e posição inicial para centralizar.

### Linha 69

```python
        a = self.alpha()
```

Transparência atual.

### Linha 70

```python
        for i, ch in enumerate(self.texto):
```

Para cada letra.

### Linha 71

```python
            t = max(0.0, min(1.0, (self.t - i * 0.05) / 0.5))
```

Progresso desta letra: cada uma começa 0,05 segundo depois da anterior e leva 0,5 segundo para cair.

### Linhas 72 a 73

```python
            if t <= 0 or ch == " ":
                continue
```

Pula letras que ainda não começaram e os espaços.

### Linha 74

```python
            y = self.y - 220 * (1 - ease_out_back(t))
```

Altura: começa 220 pixels acima e cai até o lugar com o efeito de mola.

### Linhas 75 a 76

```python
            letra = font.render(ch, escala, self.cor, shadow=(20, 20, 30), familia="titulo").copy()
            letra.set_alpha(a)
```

Desenha a letra com sombra. O `.copy()` é necessário porque a imagem vem do cache e a transparência não pode alterar a original.

### Linhas 77 a 78

```python
            # cada letra cai no lugar dela: a posição é a largura do texto antes dela
            tela.blit(letra, (x0 + font.largura(self.texto[:i], escala, "titulo"), int(y)))
```

Coloca cada letra na posição certa, medindo a largura do texto antes dela.

### Linhas 79 a 82

```python
        if self.sub and self.t > 0.8:
            s = font.render(self.sub, 3, (240, 240, 240), shadow=(20, 20, 30)).copy()
            s.set_alpha(a)
            centro(tela, s, self.y + 80)
```

Depois de 0,8 segundo, mostra o subtítulo centralizado embaixo.

### Linhas 85 a 86

```python
class BomDia(Efeito):
    """07:00: o sol nasce rápido, a tela ganha um brilho quente e aparece o 'BOM DIA'."""
```

Bom dia (07:00): o sol nasce rápido, a tela ganha um brilho quente e aparece o "BOM DIA".

### Linha 87

```python
    dur = 6.5
```

Duração de 6,5 segundos.

### Linhas 89 a 91

```python
    def __init__(self, nome, n_itens):
        super().__init__()
        self.banner = Banner(f"BOM DIA, {nome}!", f"{n_itens} itens no seu resumo de hoje", (255, 214, 90), self.dur)
```

Cria o banner com o nome e quantos itens há no resumo.

### Linhas 93 a 95

```python
    def update(self, dt):
        super().update(dt)
        self.banner.update(dt)
```

Atualiza o efeito e o banner.

### Linha 97

```python
    def draw_baixa(self, surf):
```

Desenho no cenário pequeno.

### Linha 98

```python
        p = min(1.0, self.t / 2.5)
```

Progresso do nascer do sol nos primeiros 2,5 segundos.

### Linha 99

```python
        y = int(175 - 110 * math.sin(p * math.pi / 2))
```

Altura do sol: sobe seguindo um seno (rápido no começo e devagar no fim).

### Linhas 100 a 102

```python
        brilho = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        brilho.fill((255, 170, 80, int(110 * (1 - self.t / self.dur))))
        surf.blit(brilho, (0, 0))
```

Camada laranja transparente que vai sumindo ao longo do efeito.

### Linhas 103 a 106

```python
        for i in range(12):                  # raios girando
            ang = self.t * 0.8 + i * math.pi / 6
            x2, y2 = CX // 4 + math.cos(ang) * 34, y + math.sin(ang) * 34
            pygame.draw.line(surf, (255, 226, 120), (CX // 4, y), (int(x2), int(y2)))
```

Doze raios girando em volta do sol, calculados com cosseno e seno. `CX // 4` converte o centro para o cenário pequeno (que tem um quarto do tamanho).

### Linhas 107 a 108

```python
        pygame.draw.circle(surf, (255, 200, 80), (CX // 4, y), 18)
        pygame.draw.circle(surf, (255, 236, 130), (CX // 4, y), 13)
```

Dois círculos para o sol (borda e centro mais claro).

### Linhas 110 a 111

```python
    def draw(self, tela):
        self.banner.draw(tela)
```

Desenho na tela grande: o banner.

### Linhas 114 a 115

```python
class FimDia(Efeito):
    """18:00: a lua sobe, as janelas da cidade acendem e aparece 'FIM DO EXPEDIENTE'."""
```

Fim do expediente (18:00): a lua sobe, as janelas acendem e aparece o texto.

### Linha 116

```python
    dur = 6.5
```

Duração.

### Linhas 118 a 121

```python
    def __init__(self):
        super().__init__()
        self.banner = Banner("FIM DO EXPEDIENTE", "bom descanso!", (190, 170, 255), self.dur)
        self.estrelas = [(random.randint(0, 319), random.randint(0, 90), random.random() * 3) for _ in range(40)]
```

Cria o banner e 40 estrelas em posições aleatórias, cada uma com um atraso para aparecer.

### Linhas 123 a 125

```python
    def update(self, dt):
        super().update(dt)
        self.banner.update(dt)
```

Atualiza.

### Linha 127

```python
    def draw_baixa(self, surf):
```

Desenho no cenário pequeno.

### Linha 128

```python
        p = min(1.0, self.t / 2.5)
```

Progresso.

### Linhas 129 a 131

```python
        noite = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        noite.fill((20, 10, 60, int(120 * p * (1 - max(0, self.t - 5) / 1.5))))
        surf.blit(noite, (0, 0))
```

Camada roxa de noite que aparece e some no final.

### Linha 132

```python
        y = int(170 - 120 * math.sin(p * math.pi / 2))
```

Altura da lua.

### Linha 133

```python
        cor_ceu = surf.get_at((150, max(0, y - 20)))[:3]
```

Lê a cor do céu acima da lua.

### Linhas 134 a 135

```python
        pygame.draw.circle(surf, (236, 236, 214), (150, y), 14)
        pygame.draw.circle(surf, cor_ceu, (156, y - 4), 12)      # recorte com a cor do céu = lua crescente
```

Desenha a lua e, por cima, um círculo com a cor do céu deslocado: o que sobra é uma lua crescente.

### Linhas 136 a 138

```python
        for x, ys, atraso in self.estrelas:
            if self.t > atraso and int((self.t + atraso) * 4) % 3:
                surf.set_at((x, ys), (255, 255, 220))
```

Cada estrela aparece depois do seu atraso e pisca (aparece em 2 de cada 3 momentos).

### Linhas 140 a 141

```python
    def draw(self, tela):
        self.banner.draw(tela)
```

Banner.

### Linhas 144 a 145

```python
class Toast(Efeito):
    """Aviso rápido que desliza do topo."""
```

Aviso rápido que desliza do topo.

### Linha 146

```python
    dur = 6.0
```

Duração.

### Linha 147

```python
    topo_base = 140           # a tela muda para baixo quando o resumo dos e-mails está aberto
```

Altura do primeiro aviso; a tela muda conforme o layout.

### Linhas 149 a 151

```python
    def __init__(self, titulo, texto, cor=(90, 170, 255)):
        super().__init__()
        self.titulo, self.texto, self.cor = titulo, texto, cor
```

Guarda título, texto e cor.

### Linha 153

```python
    def draw(self, tela, indice=0):
```

Desenha; `indice` empilha vários avisos.

### Linhas 154 a 156

```python
        entrada = min(1.0, self.t / 0.35)
        saida = min(1.0, max(0.0, (self.dur - self.t) / 0.35))
        p = min(entrada, saida)
```

Progresso de entrada (0,35 s) e de saída (0,35 s); usa o menor dos dois.

### Linhas 157 a 158

```python
        largura, altura = 620, 80
        x = CX - largura // 2
```

Tamanho e posição centralizada.

### Linha 159

```python
        topo = Toast.topo_base + indice * (altura + 10)          # logo abaixo da barra do topo
```

Altura: cada aviso fica embaixo do anterior.

### Linha 160

```python
        y = int(topo - 40 * (1 - ease_out_back(p)))
```

Desliza 40 pixels com efeito de mola.

### Linha 161

```python
        caixa_alpha = int(255 * p)
```

Transparência acompanha o progresso.

### Linhas 162 a 164

```python
        caixa = pygame.Surface((largura, altura), pygame.SRCALPHA)
        caixa.fill((14, 16, 28, 225))
        caixa.fill(self.cor, (0, 0, 8, altura))
```

Caixa escura com uma faixa colorida à esquerda (cor da empresa).

### Linha 165

```python
        caixa.blit(font.render(font.cortar(self.titulo, largura - 40), 2, self.cor), (22, 8))
```

Título cortado para caber.

### Linhas 166 a 168

```python
        linhas = font.wrap(self.texto, largura - 40, 1)
        if len(linhas) > 2:
            linhas = [linhas[0], font.cortar(" ".join(linhas[1:]), largura - 40, 1)]
```

Texto em até duas linhas; se passar, a segunda linha é cortada com reticências.

### Linhas 169 a 170

```python
        for i, l in enumerate(linhas[:2]):
            caixa.blit(font.render(l, 1, (235, 235, 240)), (22, 36 + i * 19))
```

Desenha as linhas.

### Linhas 171 a 172

```python
        caixa.set_alpha(caixa_alpha)
        tela.blit(caixa, (x, y))
```

Aplica a transparência e desenha.
