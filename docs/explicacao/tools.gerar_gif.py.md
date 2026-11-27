# `tools/gerar_gif.py`

[Voltar ao índice](README.md) · [Ver o arquivo](../../tools/gerar_gif.py)

Script auxiliar que gera o GIF animado do README (`docs/img/demo.gif`): o clima passando de sol para tempestade e terminando com a animação do fim do expediente. Usa o modo demonstração, então nenhum dado real aparece.

### Linhas 1 a 4

```python
"""Gera docs/img/demo.gif: o clima mudando de sol para tempestade e o fim do expediente.

Rodar: python tools/gerar_gif.py   (precisa do Pillow: pip install -r requirements-dev.txt)
"""
```

Docstring: o que o script faz e como rodar (precisa do Pillow, que está em `requirements-dev.txt`).

### Linhas 5 a 8

```python
import os
import sys
from datetime import datetime
from pathlib import Path
```

Imports: `os`, `sys`, `datetime` e `Path`.

### Linha 10

```python
os.environ["SDL_VIDEODRIVER"] = "dummy"
```

Driver de vídeo falso: o pygame desenha na memória, sem abrir janela.

### Linha 11

```python
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
```

Coloca a raiz do projeto no começo do caminho de busca de módulos, para o `import pixeldigest` funcionar rodando o script da pasta `tools/`.

### Linhas 13 a 19

```python
import pygame  # noqa: E402
from PIL import Image  # noqa: E402

from pixeldigest import config  # noqa: E402
from pixeldigest.core import Motor  # noqa: E402
from pixeldigest.ui import effects  # noqa: E402
from pixeldigest.ui.app import App  # noqa: E402
```

Imports que precisam vir depois das duas linhas acima. O comentário `noqa: E402` avisa ao verificador de estilo que os imports fora do topo são de propósito.

### Linhas 21 a 22

```python
pygame.init()
tela = pygame.display.set_mode((1280, 720))
```

Inicia o pygame e cria a "janela" falsa de 1280x720.

### Linha 23

```python
cfg = config.carregar(demo=True)
```

Configuração em modo demonstração.

### Linhas 24 a 25

```python
motor = Motor(cfg)
motor.atualizar_resumo(avisar_urgentes=False)
```

Cria o motor e monta o resumo de exemplo.

### Linhas 26 a 27

```python
app = App(cfg, motor, tela)
app.receber()
```

Cria a tela e recebe os eventos do motor.

### Linhas 28 a 29

```python
alvo = datetime.now().astimezone().replace(hour=14, minute=20)
app.desloc_horas = (alvo - datetime.now().astimezone()).total_seconds() / 3600
```

Adianta o relógio do cenário para 14:20 (dia claro), calculando a diferença em horas.

### Linha 31

```python
quadros = []
```

Lista de quadros capturados.

### Linha 32

```python
roteiro = [("sol", 30), ("nublado", 40), ("chuva", 45), ("tempestade", 60)]
```

Roteiro: cada clima e quantos quadros ele dura.

### Linhas 33 a 35

```python
for preset, n in roteiro:
    app.preset = preset
    app.cena.definir_clima(preset=preset)
```

Para cada clima, força o preset no cenário.

### Linhas 36 a 39

```python
    for i in range(n):
        app.quadro(1 / 15)
        if i % 2 == 0:
            quadros.append(pygame.image.tobytes(tela, "RGB"))
```

Desenha os quadros (a 15 por segundo) e guarda um a cada dois, como bytes RGB.

### Linhas 40 a 41

```python
app.cena.acender_janelas()
app.efeitos.append(effects.FimDia())
```

Acende as janelas dos prédios e começa a animação do fim do expediente.

### Linhas 42 a 45

```python
for i in range(70):
    app.quadro(1 / 15)
    if i % 2 == 0:
        quadros.append(pygame.image.tobytes(tela, "RGB"))
```

Desenha mais 70 quadros dessa animação, guardando um a cada dois.

### Linha 47

```python
imgs = [Image.frombytes("RGB", (1280, 720), q).resize((640, 360), Image.NEAREST) for q in quadros]
```

Converte cada quadro numa imagem do Pillow e reduz pela metade sem suavizar (`NEAREST`, mantém o pixel art).

### Linha 48

```python
saida = Path(__file__).resolve().parent.parent / "docs" / "img" / "demo.gif"
```

Caminho de saída.

### Linha 49

```python
imgs[0].save(saida, save_all=True, append_images=imgs[1:], duration=133, loop=0, optimize=True)
```

Salva como GIF animado: todas as imagens, 133 ms por quadro, repetindo para sempre (`loop=0`) e otimizado.

### Linha 50

```python
print("salvo", saida, f"{saida.stat().st_size / 1024:.0f} KB", len(imgs), "quadros")
```

Mostra o tamanho do arquivo e quantos quadros ele tem.
