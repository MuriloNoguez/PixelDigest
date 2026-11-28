# PixelDigest no Linux

O PixelDigest já é um aplicativo Python com janela própria (pygame-ce). Não precisa
de Docker, servidor web ou banco de dados. A integração Linux acrescenta um lançador
no menu, início automático ao entrar na sessão e avisos na área de trabalho.
Há também um [widget compacto com monitor de CPU, memória e disco](widget.md).

## Instalar e experimentar

Requisitos: Python 3.12+, módulo venv, pip, acesso à internet para a instalação e
uma sessão gráfica para a janela. O desenvolvimento desta adaptação foi validado
com Python 3.12.3 no ambiente Pop!_OS 24.04.

No Ubuntu/Pop!_OS com Python 3.12 padrão:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip libnotify-bin
cd /caminho/para/PixelDigest
./run.sh --demo
```

O `run.sh` cria `.venv`, instala `requirements.txt` na primeira execução e quando
esse arquivo mudar, e inicia o app. Se a criação do ambiente falhar, confira se o
pacote venv correspondente à sua versão do Python está instalado. Não use sudo
para executar o aplicativo.

Alternativa manual:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pixeldigest --demo
```

As dependências são pygame-ce (janela), httpx (rede), PyYAML e python-dotenv
(configuração), psutil (métricas locais), google-auth e google-auth-oauthlib (login Google), tzdata (fusos),
qrcode (assinatura no celular) e anthropic (IA opcional). pytest e Pillow estão em
`requirements-dev.txt` e só são necessários para testes e ferramentas de imagens.

## Usar como aplicativo

```bash
./run.sh instalar-desktop
```

Procure **PixelDigest** no menu de aplicativos. O lançador usa o Python da `.venv`
e a pasta atual do projeto; mantenha essa pasta no mesmo lugar. Se mover o projeto,
recrie a `.venv` e instale o lançador novamente.

Para abrir com suas contas, execute `./run.sh` sem `--demo`. A primeira execução
abre o assistente em seis etapas, inclusive se você pedir `--widget`. Só o nome é
obrigatório, e a coleta das contas começa depois de **Concluir**. Você pode continuar
sem contas e usar apenas o monitor do computador; e-mails e agenda ficam vazios.
Depois, use F10 para abrir as Configurações completas.

1. Em **Início**, preencha seu nome e desative o modo demonstração para uso real.
2. Em **Clima**, escolha o local. O clima não exige chave de API.
3. Em **Horários**, escolha o resumo da manhã e o fim do expediente.
4. Em **Empresas** e **Chaves de API**, habilite apenas os serviços desejados.
5. Em **Notificações**, ative e teste os canais que pretende usar.
6. Clique em **Salvar e aplicar**.

Nenhuma integração é obrigatória para experimentar a interface:

| Recurso | O que configurar |
|---|---|
| Avisos neste computador | `notify-send`, servidor de notificações e sessão gráfica com D-Bus; sem conta externa |
| Slack | Token e permissões do workspace, canais e seu ID; DMs exigem permissões próprias |
| ClickUp | Token pessoal e workspace, descoberto pelo botão Conectar |
| Gmail/Agenda | APIs habilitadas no Google Cloud, credencial OAuth de aplicativo para computador e login pelo app |
| Resumo com IA | Chave da API Anthropic e modelo disponível para sua conta; consome a API e envia o texto dos e-mails ao serviço |
| Discord | URL de webhook de um canal |
| Celular | App ntfy, servidor e tópico; token se o servidor exigir |

Sem chave Anthropic, os e-mails usam resumo simples. O botão Testar Claude verifica
a combinação de chave e modelo; os testes automatizados simulam essa API e não
comprovam acesso real aos modelos oferecidos na tela. Os passos de obtenção de
credenciais estão em [conectores](conectores.md) e [celular](celular.md); prefira os
botões de configuração do app para salvar os campos.

## Início automático e notificações

Em **Configurações > Início**, ative **Abrir automaticamente ao entrar na sessão**
e salve. O app cria `~/.config/autostart/pixeldigest.desktop` (ou o equivalente
em `XDG_CONFIG_HOME`). Isso abre a janela depois do login gráfico, sem precisar
de terminal. Desative a mesma opção para remover o início automático.

Em **Notificações**, use **Testar neste computador**. O canal local funciona junto
com Discord e ntfy. Se faltar `notify-send`, a tela mostra a instrução de instalação;
reabra o app depois de instalá-lo. O modo Não perturbe e as permissões da sessão
podem impedir a exibição mesmo quando o comando termina sem erro. Em ambientes
mínimos com gerenciador de janelas, é necessário também um servidor de notificações.

O lançador segue a [especificação Desktop Entry](https://specifications.freedesktop.org/desktop-entry/latest-single/)
e o início automático segue a [especificação XDG Autostart](https://specifications.freedesktop.org/autostart/latest/).
Os avisos usam [libnotify/notify-send](https://gnome.pages.gitlab.gnome.org/libnotify/).

**Comportamento atual:** fechar a janela encerra o monitoramento. Minimizar mantém
o app funcionando. Ainda não há ícone de bandeja nem execução persistente depois
de fechar. O início automático é ao fazer login, não um serviço de sistema.
Sem internet, as fontes externas não atualizam; envios com falha para Discord/ntfy
ficam na fila de reenvio. Falhas de avisos locais vão para o log sem guardar alertas
antigos para aparecerem mais tarde.

```bash
./run.sh testar          # envia teste para os canais ativos
./run.sh resumo          # gera e envia o resumo agora
./run.sh --headless      # monitoramento sem janela; Ctrl+C encerra
./run.sh remover-desktop # remove menu e autostart; preserva dados e credenciais
```

O modo headless continua exigindo um processo ativo. Notificações locais precisam
de uma sessão gráfica acessível mesmo nesse modo. Não execute a janela e o headless
ao mesmo tempo: a proteção de instância única impede duas cópias de monitoramento.

## Limites e melhorias prioritárias

1. **Continuar ativo ao fechar:** bandeja com Abrir, Atualizar, Pausar e Sair, e
   opção explícita de fechar para a bandeja. É a próxima melhoria para o uso diário.
2. **Status por integração:** o relógio e o agendador já respeitam o fuso configurado.
   Mostrar a última consulta e falhas específicas por serviço é a próxima melhoria
   para saber quais informações estão atualizadas.
3. **Avisos e status mais claros:** Gmail é conferido a cada 2 minutos, Slack a
   cada 10, ClickUp a cada 15 e clima a cada 30. A agenda é relida em torno de 30
   minutos. Mostrar a última sincronização por fonte e erros de autenticação
   facilitaria saber se os dados estão atualizados. Não é recebimento em tempo real.
4. **Lembretes e controle de ruído:** antecedência para reuniões, adiar um aviso,
   horário silencioso e filtros por empresa/prioridade deixariam os alertas mais úteis.
5. **Distribuição:** hoje o app depende desta pasta e da `.venv`. Empacotar e testar
   atualizações, usar diretórios XDG para os dados e um chaveiro de credenciais
   tornaria a instalação mais portátil. Atualmente `.env`, `tokens/`, `config.yaml`
   e `data/` ficam no projeto; estar no `.gitignore` não criptografa esses arquivos.
6. **Reprodutibilidade:** as dependências têm apenas versão mínima. Registrar um
   conjunto de versões testado e adicionar CI Linux reduziria surpresas em instalações futuras.

Para deixar a experiência mais agradável, priorizaria ampliar para a aba de e-mails
os links que já existem no resumo e na agenda, além de um histórico pesquisável dos
resumos. Os JSON diários já oferecem uma base para o histórico.

## Verificação e diagnóstico

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

Os testes usam APIs simuladas; o envio real depende das suas credenciais e rede.
Consulte `data/pixeldigest.log` para erros. Para erro de vídeo, execute numa sessão
gráfica; `--headless` serve para ambientes sem tela. Se aparecer “já está aberto”,
procure a instância existente antes de tentar abrir outra.
