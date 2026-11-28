# Central de avisos, regras e backup

## Alertas e lembretes

Em **F10 > Notificações**, escolha lembretes de compromissos com 5, 15 ou 30 minutos
de antecedência; o padrão é 15 minutos. Cada compromisso gera um lembrete por horário
de início. A agenda é consultada em intervalos de até cinco minutos, dentro das verificações
de Google a cada dois minutos; não é uma integração por push. Lembretes que vencem
antes da entrega não são enviados depois que a reunião já começou.

O **horário de silêncio** é opcional, no fuso configurado do app. O intervalo padrão
é 22:00–07:00, inicialmente desligado. Você pode permitir exceções para avisos urgentes.
Horários iguais representam silêncio o dia inteiro. Avisos comuns aguardam a saída do
silêncio; as tentativas de reenvio de notificações antigas também respeitam a pausa.

Em **Central de avisos**, pesquise, filtre não vistos, marque como visto ou adie por dez
minutos, uma hora ou até as 09:00 do dia seguinte. **Abrir origem** leva à mensagem ou ao
compromisso quando há um link. São mostrados até 80 resultados por busca. O histórico
é local, em `data/notificacoes.sqlite3`, e conserva aproximadamente os 2.000 avisos finais
mais recentes; adiamentos e entregas pendentes são preservados.

Sem nenhum canal ativo, avisos novos ficam apenas no histórico. Ativar um canal depois
não dispara esse histórico inteiro; adiar um aviso é uma solicitação explícita para
recebê-lo novamente. Durante uma pausa de silêncio, avisos pendentes podem ser entregues
quando a pausa termina. O app precisa estar em execução, com sessão e conexão disponíveis.

As mudanças de visto e adiamento são imediatas. Preferências das Configurações precisam
de **Salvar e aplicar**. O modo demonstração mantém a central em memória, sem alterar a real.

## Regras pessoais de e-mail

Abra sua conta em **Conexões > Gmail + Agenda** e encontre **Regras pessoais**.
Compare endereço completo, domínio ou trecho do assunto. Ações disponíveis:

- **Sempre avisar:** avisa sobre uma mensagem nova correspondente, mesmo sem categoria automática.
- **Ignorar alertas:** impede avisos daquela mensagem; tem prioridade sobre as demais regras.
- **Destacar e avisar:** também mostra a mensagem com prioridade alta no resumo/widget.

As regras são locais e não modificam mensagens no Gmail. A primeira coleta continua
silenciosa. Elas respeitam o filtro de coleta: caixa de entrada das últimas 24 horas,
sem promoções e redes sociais por padrão. A classificação por assunto não confirma a
autenticidade de uma nota fiscal, compra ou remetente.

## Estado das conexões

A tela de cada conexão mostra a última sincronização, falhas e a próxima verificação.
No Google, **Entrar com Google** autoriza novamente; Slack e ClickUp mantêm seus botões
de conexão e teste. Uma verificação bem-sucedida limpa uma falha antiga mesmo quando
não há mensagens novas.

## Backup local

Em **Backup**, o formato padrão exporta configurações e posições dos widgets, sem chaves
ou tokens. Ele ainda contém dados pessoais, como nome, localização e identificação das contas.
O histórico de avisos e os resumos diários não são incluídos.

A opção **Incluir credenciais e logins Google** exige senha de pelo menos 12 caracteres.
Use uma frase longa e guarde-a separadamente. O arquivo usa criptografia autenticada
[Fernet](https://cryptography.io/en/latest/fernet/), com chave derivada da senha usando
[Scrypt](https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/#scrypt),
salt aleatório de 16 bytes e parâmetros fixos do formato (N=32768, r=8, p=1).
O app não consegue recuperar uma senha perdida. Não substitui um arquivo de backup
existente: escolha outro nome para gerar uma nova cópia.

Para restaurar, escolha o arquivo, informe a senha se necessário e clique em
**Importar para revisão**. O conteúdo passa para o rascunho; confira as abas e use
**Salvar e aplicar**. Os tokens importados só são gravados ao aplicar. Um backup sem
credenciais não apaga as credenciais já presentes. Senha errada ou arquivo alterado
não restaura conteúdo. Arquivos OAuth externos não são copiados; os tokens renováveis
incluídos no backup criptografado permitem continuar a conexão enquanto forem válidos.
Se precisar autorizar novamente, pode ser necessário importar o JSON OAuth original.

Os arquivos de trabalho normais continuam sem criptografia: o backup com senha não
criptografa `.env`, tokens ou o histórico em uso. Permissões de acesso e exclusão do Git
continuam sendo as proteções locais desses arquivos.
