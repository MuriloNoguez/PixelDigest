# PixelDigest 0.3.0

Esta versão reúne bandeja, novas integrações, atualização guiada e novos widgets.

## Bandeja e avisos

O menu da bandeja abre o painel, personaliza widgets, pausa avisos por uma hora,
retoma e encerra o app. Quando a bandeja está disponível, fechar o painel mantém
coleta e notificações em execução; Ctrl+Q encerra. A opção de continuar somente
nos widgets continua disponível. Linux usa Ayatana AppIndicator; Windows usa
Shell NotifyIcon por pystray, inclusive para avisos nativos.

No Linux sem suporte de bandeja na sessão, o app conserva painel/widgets e registra
a indisponibilidade. O script de preparação local e os pacotes de instalação
incluem as dependências necessárias.

## Todoist e Telegram

Em **Conexões > Todoist**, informe o token pessoal e, opcionalmente, o ID de um projeto.
A integração usa a [API oficial v1](https://developer.todoist.com/api/v1/) apenas
para leitura, coleta tarefas paginadas a cada cinco minutos e destaca vencimentos.

Em **Notificações > Telegram**, ative o canal, informe um token de bot dedicado do
BotFather, envie `/start` ao bot e encontre/escolha seu chat privado. Salve e aplique.
Novos avisos incluem botões de visto e adiamento de dez minutos. As ações só são
aceitas do chat privado configurado. O app consulta ações a cada 30 segundos enquanto
estiver em execução; não abre um servidor público. Use um bot dedicado, sem webhook
ativo em outro serviço. O funcionamento segue a [Bot API oficial](https://core.telegram.org/bots/api).

Tokens e IDs ficam no `.env` local. Os avisos enviados ao Telegram passam pelo serviço
Telegram; não representam processamento inteiramente local. Os testes automatizados
não conectam contas reais de Todoist ou Telegram.

## Widgets e presets

**Widgets** oferece Trabalho, Monitoramento e Minimalista, com prévia usando dados já
carregados. Aplicar adiciona widgets ao conjunto atual; marque explicitamente a opção
de substituir se quiser trocar o conjunto. Nada muda na área de trabalho antes de
salvar e aplicar. O widget **Meu dia** reúne próximo compromisso, tarefas vencendo
ou atrasadas e e-mails importantes.

Windows ganhou backend Win32/SDL, superfícies sem borda ou botão na barra de tarefas,
movimento, posicionamento, menu e persistência por instância. Usa o host de desktop
WorkerW quando o Explorer já o oferece; caso contrário, usa superfícies utilitárias
abaixo dos aplicativos. O comportamento do desktop depende da versão/configuração
do Explorer e merece validação visual na máquina de destino. Linux conserva a
integração layer-shell/X11.

## Atualização guiada

Na aba **Atualizações**, consulte releases do fork, veja novidades e baixe o instalador
correto. A consulta é iniciada por clique, sem enviar dados de contas. Downloads ficam
em `data/downloads` no perfil e são conferidos contra o SHA-256 publicado na release.
Arquivos com hash divergente são descartados. O hash verifica correspondência com
a release, não é uma assinatura digital independente.

O app não executa automaticamente o instalador nem pede permissões administrativas
em segundo plano. Depois de baixar, abra a pasta, feche o PixelDigest e execute o
instalador. Configurações e tokens permanecem fora da pasta do programa. Faça um
backup opcional antes de atualizar. Esta versão oferece builds x64 de Windows e
Ubuntu/Pop!_OS 24.04, além de AppImage compatível com glibc 2.39 ou mais recente.

## Validação

Testes cobrem paginação Todoist, ações Telegram autorizadas, histórico/adiamento,
versões e hashes, presets e pausa global. Os scripts de smoke test exercitam widgets,
bandeja e movimento no Windows e instalação/desinstalação com perfil descartável.
Nenhuma credencial ou mensagem real integra os instaladores ou os exemplos.
