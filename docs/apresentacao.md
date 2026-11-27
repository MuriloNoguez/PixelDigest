# Roteiro da apresentação (5 minutos)

## Antes de começar

* Abra o programa com as contas reais **ou** com `python -m pixeldigest --demo` (não mostra dados das empresas).
* Deixe o celular com o app ntfy aberto e o Discord visível.
* Tenha uma aba com o repositório no GitHub.
* Teste antes: `python -m pixeldigest testar`.

## 1. O problema (1 min)

"No trabalho eu uso Slack, ClickUp e Gmail, e ainda tenho o meu Gmail pessoal. Todo dia eu abria várias ferramentas para saber o que era urgente e mesmo assim perdia menções e prazos. Automatizei isso: um resumo único, com os e-mails resumidos por IA, e avisos no celular e no Discord ao mesmo tempo."

## 2. A arquitetura (1 min)

Mostre o diagrama do README e fale o caminho:

1. **Gatilhos:** horário (07:00, 18:00) e consultas periódicas de cada fonte (só baixa de novo quando há novidade).
2. **Coleta:** cada API devolve JSON (Slack, ClickUp, Gmail, Google Agenda, Open-Meteo). Cada conector converte para o mesmo formato `Item`.
3. **Processamento:** prioriza (menção, atrasada, DM), ordena tudo e manda os e-mails para o Claude resumir em JSON.
4. **Saída:** tela animada, Discord e celular ao mesmo tempo, JSON do dia salvo.

## 3. Demonstração ao vivo (2 min)

0. **F10**: mostre rapidinho a tela de Configurações (abas, busca de endereço, chaves mascaradas, QR code do celular).
1. **F6** algumas vezes: o clima muda de sol para tempestade, as nuvens fecham e a tela escurece.
2. **F1**: animação do bom dia, e o resumo chega no celular e no Discord.
3. Passe pelas abas **Resumo**, **E-mails** e **Agenda** (setas do teclado): urgentes primeiro, e-mails resumidos e compromissos de hoje e amanhã.
4. **F2**: fim do expediente, as janelas dos prédios acendem e o aviso chega no celular e no Discord.
5. Gatilho real: num terminal, rode `python -m pixeldigest resumo` e mostre a notificação chegando no celular e no Discord.

## 4. Perguntas prováveis (1 min)

**Onde ficam as senhas?**
A tela de Configurações grava as chaves no `.env`, que está no `.gitignore`. O `config.yaml` só guarda o nome da variável (`config.salvar()`). O Google usa OAuth: o token fica em `tokens/` e é renovado sozinho.

**E se uma API cair?**
`net.py` tenta de novo até 3 vezes com espera crescente em timeout, 429 e 5xx. Erro 401/403 vira mensagem clara de "confira o token". No resumo, cada fonte é independente: se o Slack cair, o resto aparece, junto com o aviso "1 fonte com problema". Notificação que falha vai para `data/pendentes.json` e é reenviada a cada 5 minutos.

**Como o Gmail sabe se tem e-mail novo sem baixar tudo?**
`tem_novidade()` em `connectors/google.py` faz uma chamada barata que só devolve o histórico da caixa. Se nada mudou, o programa não baixa os e-mails de novo.

**Como funciona o resumo com IA?**
`resumo_email.py` manda os 10 e-mails mais recentes da conta para o Claude com um schema JSON obrigatório. A resposta já vem no formato do schema (resumo e pontos, cada um com a sua prioridade), então o programa não precisa adivinhar onde está cada informação.

**Por que a tela não trava esperando a internet?**
As chamadas rodam no `Motor` (uma thread). A tela só lê uma fila de eventos e manda comandos por outra fila.

**Como a chuva vira escuridão?**
`intensidade()` em `weather.py` transforma o código do tempo e os milímetros de chuva num número de 0 a 1. A cena usa esse número para a quantidade de gotas, o tamanho e a altura das nuvens e a camada escura por cima.

**Próximos passos?**
Resumo do dia inteiro escrito por IA, Teams e Outlook (precisa de autorização do TI da empresa) e painel web com o histórico.

## Ajustes ao vivo que o professor pode pedir

| Pedido | Onde mexer |
|---|---|
| Mudar o horário do bom dia | `config.yaml` → `horarios.inicio_dia` |
| Mudar o horário do fim do expediente | `config.yaml` → `horarios.fim_dia` |
| Mudar a cidade do clima | `config.yaml` → `clima.local` (ou Configurações > Clima) |
| Conferir o Gmail com mais ou menos frequência | `core.py` → `INTERVALOS` |
| Cor de uma empresa | `config.yaml` → `cor` |
| Mudar quantas tentativas na rede | `net.py` → `retries=3` |
| Deixar a chuva mais escura | `ui/scene.py` → `escuro` (o 0.62) |
