# Instaladores do PixelDigest

Os instaladores incluem Python e as bibliotecas do app. Não incluem `.env`,
`config.yaml`, tokens, rascunhos ou mensagens do ambiente de desenvolvimento.
A marca está em `packaging/assets`: SVG, PNG em vários tamanhos e ICO multirresolução.

## Instalar

- **Ubuntu/Pop!_OS 24.04 x64:** abra `pixeldigest_0.3.0_amd64.deb` no instalador de
  aplicativos. Pelo terminal: `sudo apt install ./pixeldigest_0.3.0_amd64.deb`.
  O pacote declara as dependências de GTK, layer-shell e notificações.
- **Linux portátil:** dê permissão de execução a `PixelDigest-0.3.0-x86_64.AppImage`
  e abra-o. Esta compilação usa glibc 2.39: exige uma distribuição compatível com
  Ubuntu 24.04 ou mais recente, não qualquer Linux. Se faltar FUSE, a opção
  `--appimage-extract-and-run` do runtime permite executar sem montagem FUSE.
- **Windows 10/11 x64:** execute `PixelDigest-Setup-0.3.0-x64.exe`. A instalação é
  por usuário, sem exigir administrador, com atalhos e início automático opcionais.
  Windows inclui bandeja, avisos nativos e widgets Win32; a fixação depende do host oferecido pelo Explorer.

Os arquivos não possuem assinatura de distribuição comercial. Windows pode exibir
aviso de editor desconhecido. Compare o SHA-256 com `dist/SHA256SUMS` para conferir
se o download corresponde ao arquivo gerado.

O pacote Linux, o desenho da interface e o carregamento de GTK são verificados neste
ambiente Linux. O build Windows também pode ser gerado e exercitado em Wine; isso não
substitui testar instalação, interface e desinstalação em um Windows real.

## Dados pessoais e atualização

No executável instalado:

| Sistema | Configurações e tokens | Histórico e resumos |
|---|---|---|
| Linux | `$XDG_CONFIG_HOME/pixeldigest` ou `~/.config/pixeldigest` | `$XDG_DATA_HOME/pixeldigest` ou `~/.local/share/pixeldigest` |
| Windows | `%LOCALAPPDATA%\PixelDigest` | `%LOCALAPPDATA%\PixelDigest\data` |

Atualizar ou desinstalar o aplicativo preserva essas pastas. O desinstalador remove
os arquivos do programa e seus atalhos, sem apagar contas e dados pessoais.
`PIXELDIGEST_HOME` permite escolher um perfil separado para testes.

O checkout continua usando `.env`, `config.yaml`, `tokens/` e `data/` nesta pasta:
o empacotamento não move ou apaga seus arquivos existentes.

Para copiar a configuração aplicada de uma pasta antiga para um perfil instalado
**ainda vazio**, execute o novo aplicativo com:

```bash
PixelDigest --importar-dados /caminho/da/pasta/PixelDigest
```

A origem permanece intacta. A importação preserva a configuração aplicada, tokens e
histórico, copia bancos SQLite com snapshot e não migra rascunhos incompletos. Não
sobrescreve um perfil ocupado. Nesse caso, use a exportação/importação pela aba
**Backup** para revisar as configurações antes de aplicá-las.

## Gerar novamente

### Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-build.txt
./tools/preparar-widget-linux.sh
.venv/bin/python tools/build.py --format deb
.venv/bin/python tools/smoke_bundle.py dist/bundle/linux/PixelDigest/PixelDigest
```

GTK3/PyGObject precisam estar disponíveis no sistema, usando a mesma versão menor
do Python da distribuição. O `.spec` isola esses bindings dos demais pacotes Python
do sistema e inclui tipologias e bibliotecas do widget.

Para AppImage, obtenha o `appimagetool` oficial e confira seu hash. Depois:

```bash
APPIMAGE_EXTRACT_AND_RUN=1 .venv/bin/python tools/build.py --format appimage \
  --skip-bundle --appimagetool /caminho/appimagetool.AppImage
```

### Windows

Instale Python 3.13 x64 e Inno Setup. Em PowerShell:

```powershell
python -m pip install -r requirements-build.txt
python tools/build.py --format windows --iscc "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
python tools/smoke_bundle.py dist/bundle/windows/PixelDigest/PixelDigest.exe
```

Ajuste o caminho do ISCC se usar Inno Setup 7. Builds de Windows usam Python e
bibliotecas Windows; não são executáveis Linux renomeados para `.exe`.

`.github/workflows/build-installers.yml` prepara builds separados nos runners
Linux/Windows e guarda os instaladores como artefatos. Roda manualmente ou ao criar
uma tag `v*`; não publica releases automaticamente. O workflow só fica disponível
no GitHub após o código ser enviado ao repositório.

## Diagnóstico e verificação

`PixelDigest --diagnostico` exibe suporte de fontes/widgets e caminhos do perfil,
sem consultar contas ou imprimir tokens. No Windows GUI, prefira o log em
`%LOCALAPPDATA%\PixelDigest\data\pixeldigest.log`, pois o executável não abre console.

Os testes de build usam um perfil temporário, demonstração e clima fixo. O verificador
recusa arquivos pessoais no bundle. Fontes, licenças de fontes e ícone são recursos
públicos explicitamente incluídos; nunca é copiada a pasta inteira do projeto.

Veja as [novidades e limites da versão 0.3.0](release-0.3.0.md).
