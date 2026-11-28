# Privacidade, alertas e execução contínua

## Configurar uma conexão

Abra **F10 > Conexões**. A lista mostra um ícone, a conta e seu estado.
Clique para abrir a configuração daquele serviço; **Voltar às conexões** retorna à lista.
OmniRoute/Claude ficam em **Inteligência artificial** e Discord/ntfy em **Canais de notificação**.
**Salvar e aplicar** ativa as alterações. Os campos continuam sendo guardados como rascunho local.

## Alertas de e-mail

Na configuração da conta Gmail, escolha avisos para mensagens importantes, notas fiscais,
compras/pedidos e outros e-mails novos não lidos. A classificação de notas e compras usa
palavras no assunto, neste computador, sem IA; pode errar e não verifica autenticidade.
Uma mensagem que combina várias categorias gera apenas um aviso. Marcar uma mensagem
já conhecida como importante também pode gerar um aviso.

A primeira coleta de cada conta apenas estabelece a base, sem avisar sobre mensagens
antigas. IDs e categorias reconhecidos ficam em `data/alertas-email/`, sem corpo ou assunto,
para evitar repetições após reiniciar. Alertas desligados não são acumulados para depois.
Remover esse histórico faz a próxima leitura voltar a ser uma base silenciosa.

A consulta acontece a cada dois minutos, sujeita a rede e limites das APIs. São coletadas
até 50 mensagens recentes por consulta. A busca padrão considera a caixa de entrada das
últimas 24 horas e exclui promoções e redes sociais; mensagens fora desse filtro não são
monitoradas. O resumo com IA recebe no máximo dez mensagens. Desativar IA mantém um
resumo simples local na aba E-mails.

Os avisos enviam remetente e assunto aos canais ativados em **Notificações**. Evite
ativar Discord/ntfy se não quiser compartilhar essas informações com esses serviços.
Não foi enviado e-mail de teste a terceiros para validar esta implementação.

## Continuar ativo

No Linux, em **Início**, ative **Ao fechar o painel, continuar no widget da área de trabalho**.
O X passa para o widget nativo, atrás das outras janelas, preservando o mesmo motor.
Abra o painel pelo menu do widget. Para encerrar de verdade, use **Ctrl+Q** no painel
ou **Encerrar** no menu do widget. Caso o widget não esteja disponível, o app informa o erro
e retorna ao painel; a opção de continuar ao fechar é desativada naquela execução.

Ative também **Abrir automaticamente ao entrar na sessão** para iniciar após login.
Isso não é um serviço independente da sessão: logout, suspensão, computador desligado
ou encerramento do processo interrompem a coleta. Sem internet, não chegam novas mensagens.

O modo `./run.sh --headless` mantém coleta e notificações sem painel, até Ctrl+C.
Só uma instância pode executar por vez; feche esse modo antes de abrir o painel.

Para preparar o widget e notify-send sem sudo em Ubuntu/Pop!_OS, execute
`./tools/preparar-widget-linux.sh`. O script usa pacotes oficiais da distribuição e os
extrai em `.venv/native`; GTK3/PyGObject e bibliotecas do sistema continuam necessários.

## O que fica local e o que sai

Configurações, `.env`, tokens OAuth, rascunhos e resumos ficam no projeto e são ignorados
pelo Git. No Linux, as pastas `data` e `tokens` usam permissão 700; arquivos privados
novos usam 600. Os arquivos existentes deste ambiente também tiveram permissões ajustadas.
Essas permissões restringem outros usuários, mas não criptografam os arquivos nem protegem
contra programas executados pela mesma conta. Use também a proteção do seu sistema e backups.

Não há sincronização própria do PixelDigest com uma nuvem. Porém Gmail, Agenda, Slack,
ClickUp e clima consultam serviços externos. Com IA ativada, remetente, assunto e trechos
de e-mails vão ao provedor escolhido; um OmniRoute local pode encaminhar a provedores externos.
Discord e ntfy recebem os avisos quando habilitados. Portanto, não seria correto prometer
que nada sai do computador ou que o app é totalmente seguro.

## Revisão de segurança realizada

- Endpoints de autorização e renovação OAuth fixados nos servidores Google, inclusive
  quando um JSON importado ou token salvo contém outros endereços.
- Identificador da conta Google validado para impedir caminhos fora da pasta de tokens.
- Valores do `.env` escapados; nomes inválidos e valores com quebras de linha rejeitados.
  Valores são carregados literalmente, sem interpolação `${VAR}`.
- Respostas HTTP de erro não incluem corpos potencialmente sensíveis no erro exibido.
  Logs HTTP detalhados desativados na execução normal para evitar registrar URLs de webhooks.
- Resumos, cache de IA, histórico e fila de notificações gravados atomicamente e com acesso
  restrito. Fila protegida contra sobrescritas entre threads; canais desligados não reenviam.
- Auditoria das dependências instaladas com `pip-audit`: o pip antigo da venv foi atualizado
  para 26.3. A segunda execução não encontrou vulnerabilidades conhecidas (28/11/2026).

A auditoria automatizada verifica vulnerabilidades conhecidas de pacotes, sem provar ausência
de falhas no app. Não substitui uma auditoria independente nem garante segurança absoluta.

## Recursos adicionados

Lembretes de agenda, adiamentos, horário de silêncio, regras por remetente/domínio/assunto,
central pesquisável e backup com criptografia opcional estão disponíveis. Consulte
[central e backup](central-e-backup.md) e [múltiplos widgets](widget.md).
