# Conexões e salvamento

Em **F10 > Conexões**, escolha **Gmail + Agenda**, **Slack** ou **ClickUp**.
Os botões criam uma conexão configurável, sem precisar cadastrar antes uma empresa.
Contas adicionais recebem identificadores próprios, preservando os logins anteriores.
Os grupos podem ser renomeados ou desligados em **Contas e serviços**.

Se já existir uma conexão pendente daquele serviço, o botão abre a pendência em
vez de criar outra cópia. Finalize essa conexão antes de adicionar outra conta do
mesmo serviço. A lista mostra todas as contas, mas apenas o formulário selecionado
fica aberto. **Remover do painel** pede um segundo clique de confirmação; os arquivos de login
existentes não são apagados pela consolidação de entradas vazias.

- **Google:** use **Entrar com Google**, autorize no navegador e depois **Testar conexão**.
  Gmail e Agenda usam a mesma autorização de leitura. Ative/desative a Agenda e o
  resumo com IA pelas opções da conta. Novas contas deixam IA desativada até você escolher usá-la.
- **Slack:** informe um token com as permissões necessárias, clique em **Conectar**
  para selecionar canais e use **Testar conexão**.
- **ClickUp:** informe seu token pessoal; **Conectar** lista os workspaces. Depois teste.
- **Discord e ntfy:** use o atalho **Canais de notificação** para abrir Notificações.
- **OmniRoute ou Claude:** abra **Inteligência artificial** e escolha o provedor.

## Identificação do aplicativo Google

O Google exige que o aplicativo se identifique por um cliente OAuth. Isso é diferente
da senha da pessoa e não pode ser substituído por um botão de login sem cliente
registrado. Uma vez configurada essa identificação pelo responsável pelo app, cada
pessoa pode autorizar sua própria conta pelo navegador.

O PixelDigest aceita:

1. Um JSON OAuth do tipo **Aplicativo para computador**, pelo botão **Importar JSON OAuth**.
2. `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET` no `.env` local ou nos campos
   **Configurar aplicativo** da conta Google.

No projeto Google Cloud, habilite Gmail API e Google Calendar API e configure a
tela de consentimento. Se o app estiver em modo de teste, adicione a conta como
usuária de teste. O fluxo segue o
[guia oficial do Gmail](https://developers.google.com/workspace/gmail/api/quickstart/python)
e o [guia do Calendar](https://developers.google.com/workspace/calendar/api/quickstart/python).
Contas de serviço e clientes Web não substituem a credencial desktop nessa integração.

O login abre um callback local e aguarda até três minutos pela autorização. O token
renovável fica em `tokens/google-<conta>.json`, gravado atomicamente com permissão
`600` no Linux. Nas próximas aberturas o app renova o acesso sem pedir login outra vez,
salvo se a autorização expirar ou for revogada. Adicionar Agenda a uma autorização
que só tinha Gmail exige autorizar os escopos novamente.

**Remover login local** apaga o token deste computador. Para revogar também a
autorização no Google, remova o acesso nas configurações de segurança da sua conta.

## O que fica salvo

O preenchimento das Configurações é guardado automaticamente em
`data/config-rascunho.json`, incluindo etapa, contas, preferências e campos de chave.
O rascunho tem permissão `600` no Linux e fica fora do Git. **Fechar** e fechar pelo
X preservam o preenchimento; o app o restaura na próxima abertura.

O rascunho pode conter dados incompletos. **Salvar e aplicar** ou **Concluir** valida
as escolhas, grava `config.yaml` e `.env`, remove o rascunho e reinicia a coleta com
a configuração aplicada. O YAML e os tokens usam gravação atômica para evitar
arquivos parcialmente escritos. Logins OAuth são guardados ao autorizar, mesmo que
você ainda não tenha aplicado o restante das preferências.

A posição do widget fica em `data/widget-posicao.json`, também gravada ao soltar
o arraste. Trocar entre painel e widget reaproveita o motor e as informações já
carregadas, sem depender da próxima consulta às APIs para reaparecerem.

## Leitura e prevenção de repetições

Formulários usam Noto Sans regular e negrito, com suavização, espaçamento entre
linhas e fundo uniforme. Silkscreen continua no relógio e na marca pixel art.
As fontes são incluídas no projeto com licença OFL, sem depender da instalação
de fontes no computador. A tela de configurações também usa escala suavizada
quando a janela é ampliada ou reduzida.

Os testes e logins em andamento são protegidos contra cliques repetidos. O resumo
e a fila de novidades urgentes removem repetições no mesmo lote, preservando itens
de contas/grupos diferentes. Erros ao aplicar respostas dos serviços aparecem na
tela sem encerrar as Configurações.

Consulte também [privacidade, alertas de e-mail e execução contínua](privacidade-e-alertas.md).
