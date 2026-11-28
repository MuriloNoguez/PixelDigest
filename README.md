# PixelDigest

Resumo diário do trabalho em **pixel art animado**. O programa junta numa tela só tudo o que importa do trabalho e da vida pessoal: Slack, ClickUp, Gmail e Google Agenda (várias contas), além do clima. Os e-mails são resumidos por IA, e os avisos podem ir para o **Linux, celular e Discord ao mesmo tempo**.

![Tela com chuva](docs/img/tela-chuva.png)

Funciona na **horizontal e na vertical**, em várias resoluções, com as informações separadas em abas (Início, Resumo do dia, E-mails e Agenda) numa barra de navegação fixa embaixo.

> **Explicação do código linha por linha:** cada arquivo do projeto tem uma página em [docs/explicacao/](docs/explicacao/README.md) com todos os trechos de código e o que cada linha faz. São 34 arquivos e 5.300 linhas, sem nenhuma linha de código de fora (o script `tools/gerar_explicacao.py` confere).

Instaladores: [instalação e geração para Windows/Linux](docs/instaladores.md).

Novidades: [versão 0.3.0 — bandeja, Todoist, Telegram, presets e atualização guiada](docs/release-0.3.0.md).

## 1. Sobre o projeto e problema resolvido

No trabalho eu uso Slack, ClickUp e Gmail, e ainda tenho o meu Gmail pessoal. Todo dia eu abria várias ferramentas para descobrir o que era urgente, e mesmo assim ainda perdia menções e prazos.

Veja também [conexões, privacidade e alertas de e-mail](docs/privacidade-e-alertas.md), [widgets personalizáveis](docs/widget.md) e [central de avisos e backup](docs/central-e-backup.md).

O PixelDigest resolve isso:

* **Resumo dos e-mails com IA:** os 10 e-mails mais recentes de cada conta (ex.: trabalho e pessoal) viram os pontos importantes, com o que você precisa fazer.
* **Sem requisições repetidas:** busca tudo ao abrir; depois cada fonte só baixa de novo quando há novidade (o Gmail confere com uma chamada barata, o Slack só pega mensagens novas).
* **Às 07:00** monta o resumo do dia de todas as empresas, mostra na tela com uma animação e manda para o celular e para o Discord.
* **Ao longo do dia** avisa quando encontra algo urgente nas consultas periódicas: menção no Slack, mensagem direta, tarefa atrasada no ClickUp (Slack a cada 10 minutos; ClickUp a cada 15).
* **Às 18:00** encerra o expediente e mostra o que ficou para amanhã.
* **O clima de verdade** controla o cenário: quanto mais chuva, mais escura a tela e mais fechadas as nuvens.

Ganho prático: um lugar só para ver tudo, nenhuma menção ou tarefa atrasada perdida e os e-mails lidos em segundos.

## 2. Arquitetura e fluxo de funcionamento

```mermaid
flowchart LR
    subgraph Gatilhos
        A1[07:00 e 18:00]
        A2[Novidade numa fonte<br/>Gmail 2 min, Slack 10 min,<br/>ClickUp 15 min, Clima 30 min]
        A3[Botão Atualizar]
    end
    subgraph Coleta[Coleta via HTTPS / OAuth]
        B1[Slack API]
        B2[ClickUp API]
        B3[Gmail + Google Agenda]
        B6[Open-Meteo]
    end
    subgraph Processamento
        C1[Converte JSON de cada API<br/>para o mesmo formato Item]
        C2[Prioriza: menção, atrasada,<br/>DM, importante]
        C5[Claude resume os<br/>10 e-mails de cada conta]
        C4[Chuva → escuridão da tela]
    end
    subgraph Saídas
        D1[Tela pixel art animada]
        D2[Discord webhook]
        D3[Celular via ntfy]
        D4[data/digest-AAAA-MM-DD.json]
    end
    Gatilhos --> Coleta --> Processamento --> Saídas
```

Caminho dos dados:

1. **Gatilho**: o `Motor` (`core.py`) roda em segundo plano com um agendador (`scheduler.py`). Ao abrir, faz uma busca completa; depois cada fonte é conferida no seu ritmo e só baixa de novo quando tem novidade. Também atende a fila de comandos da tela (Atualizar, Limpar).
2. **Coleta**: cada conector (`connectors/`) chama a API da sua ferramenta pelo cliente HTTP resiliente (`net.py`) e converte o JSON para objetos `Item`.
3. **Processamento**: `digest.py` junta e ordena tudo. Se uma fonte falhar, o resumo sai mesmo assim. `resumo_email.py` manda os e-mails novos para o Claude e recebe os pontos importantes em JSON.
4. **Saída**: a tela (`ui/`) desenha o cenário e as animações, e `notify.py` manda o mesmo aviso para Discord e celular em paralelo. Cada resumo é salvo em JSON.

A tela nunca chama APIs diretamente: ela conversa com o Motor por duas filas, uma de comandos e outra de eventos. Assim a animação não trava enquanto espera a internet.

## 3. Tecnologias e APIs utilizadas

| Camada | Tecnologia |
|---|---|
| Linguagem | Python 3.12+ |
| Interface e animações | pygame-ce (cenário e ícones pixel art), Noto Sans para textos e controles e Silkscreen para relógio/marca (licença OFL em `pixeldigest/ui/fontes/`) |
| HTTP | httpx (timeout, retry com backoff, tratamento de 4xx/5xx) |
| Configuração | YAML (`config.yaml`) + variáveis de ambiente (`.env`, python-dotenv) |
| Slack | Web API: `auth.test`, `users.conversations`, `conversations.history`, `conversations.info`, `users.info` (Bearer Token de usuário, paginação por cursor) |
| ClickUp | API v2: `/team/{id}/task`, `/user` (token pessoal) |
| Google | Gmail API + Calendar API (OAuth 2.0, várias contas; renovação do token por POST simples) |
| IA | Claude (SDK `anthropic`, saída em JSON com schema) para o resumo dos e-mails |
| Clima | Open-Meteo (geocoding + forecast, sem chave) |
| Notificações | Discord Webhook (embed JSON) + ntfy (push no Android) |
| Testes | pytest + httpx.MockTransport (APIs simuladas, sem internet) |

## 4. Pré-requisitos e como executar

**Pré-requisitos:** Windows, macOS ou Linux com Python 3.12 ou mais novo.

**Linux:** consulte o [guia de instalação, início automático e notificações](docs/linux.md).
Para experimentar: `./run.sh --demo`. Para adicionar ao menu de aplicativos:
`./run.sh instalar-desktop`. Em Configurações > Início, ative **Abrir automaticamente
ao entrar na sessão**; em Notificações, teste os avisos neste computador.

```bash
git clone https://github.com/Numenone/PixelDigest.git
cd PixelDigest
python -m venv .venv
.venv\Scripts\activate          # no macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

No Windows, dá para pular esses passos: dê dois cliques em **`run.bat`**, que cria tudo sozinho.

**Testar sem nenhuma conta (modo demonstração):**

```bash
python -m pixeldigest --demo
```

Atalhos da demonstração:

| Tecla | Ação |
|---|---|
| F1 | Bom dia (07:00) |
| F2 | Fim do expediente (18:00) |
| F6 | Troca o clima |
| F7 | Avança 3 horas |
| F10 | Abre as Configurações |

**Usar com as suas contas: tudo pela tela de Configurações**

Não precisa editar arquivo nenhum. Na primeira abertura, o **assistente de configuração**
guia você por seis etapas: nome e aparência, clima, horários, contas, conexão dos
serviços e notificações. Só o nome é obrigatório; é possível começar com o monitor
do computador e conectar as contas depois. Clique em **Concluir** para salvar e
abrir seu painel. Depois, use o botão **Configurar** (ou F10).
O preenchimento é salvo automaticamente em um rascunho local protegido, incluindo
contas e etapa atual. Fechar não perde o rascunho; **Concluir/Salvar e aplicar**
ativa as escolhas. Ao reabrir, um rascunho pendente volta à tela de configuração.

O uso normal começa sem e-mails, tarefas ou agenda de exemplo. A demonstração é
opcional (`--demo`) e mantém seus exemplos em memória, sem misturar com os resumos
reais nem enviar avisos automáticos aos canais configurados.

**Localização e IA:** há busca por CEP com preenchimento de endereço (ViaCEP),
localização aproximada por IP, clima Open-Meteo sem chave e cenários urbano,
floresta ou campo com estimativa do OpenStreetMap e escolha manual. Para usar as
contas de IA do seu OmniRoute, selecione esse provedor em Conexões e preencha
URL, chave do roteador e modelo. Veja o [guia de localização e OmniRoute](docs/localizacao-e-ia.md).

| Aba | O que tem |
|---|---|
| Início | seu nome, modo demonstração, início automático no Windows/Linux, **tela** (orientação automática/horizontal/vertical, tamanho da janela, tela cheia) e fuso horário |
| Clima | busca por **endereço, bairro ou cidade** (OpenStreetMap), botão "Minha localização" e "Ver o clima agora" |
| Horários | bom dia, fim do expediente e horário de trabalho |
| Notificações | avisos locais no Linux (notify-send), Discord (com botão Testar) e celular com **QR code** para assinar no app ntfy |
| Contas e serviços | adicionar/remover/desligar grupos de contas, cores e serviços |
| Conexões | adicionar Google, Slack e ClickUp diretamente, conectar, testar e configurar a IA; atalho para Discord/ntfy |

![Configurações](docs/img/config-5.png)

Alguns detalhes:

* **Slack:** ao clicar em Conectar, a tela lista os canais do workspace para você marcar.
* **ClickUp:** ao clicar em Conectar, a tela acha o workspace sozinha.
* **Google:** em Conexões, adicione Gmail + Agenda e clique em **Entrar com Google**. A identificação OAuth do app pode vir de JSON desktop ou `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET`; uma autorização conecta as duas APIs com acesso de leitura. O login é salvo localmente e renovado nas próximas aberturas.

O passo a passo para conseguir cada chave está em [docs/conectores.md](docs/conectores.md), e o do celular em [docs/celular.md](docs/celular.md).

Outros modos (opcionais):

* `./run.sh --widget` (Linux): widget integrado à área de trabalho, atrás das janelas, com relógio, CPU, RAM, disco, bateria e contagem de urgências.
* **F8** alterna entre widget e painel; **F10** abre as Configurações. Em Início > Tela, escolha iniciar como widget e a paleta **Cidade**, **Floresta** ou **Ameixa**.
* `python -m pixeldigest --headless`: roda sem tela, por exemplo num servidor ou num Raspberry Pi.
* `python -m pixeldigest resumo`: gera e envia o resumo na hora.

O monitor lê o hardware local a cada dois segundos, sem transmitir as métricas.
No COSMIC/Wayland o widget usa a camada inferior do desktop; em X11 usa o tipo desktop.
Arraste a faixa PixelDigest para movê-lo; a posição é lembrada. O painel segue
disponível nos demais sistemas, mas o widget nativo ainda não foi implementado neles.
Veja os detalhes no [guia do widget e monitor](docs/widget.md).

**Rodar os testes:**

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

### Segurança das credenciais

* Nenhum token fica no código nem no `config.yaml`. O `.env` local é criado com chaves vazias se faltar, sem sobrescrever um existente; no Linux é criado com permissão `600`. A tela de Configurações grava as chaves nele, e o YAML só guarda o **nome** da variável (`token_env: PD_MINHA_EMPRESA_SLACK_TOKEN`).
* Na tela, as chaves aparecem mascaradas (`••••••abcd`) e só são mostradas se você clicar em "ver".
* `.env`, `config.yaml`, `tokens/` (logins OAuth) e `data/` (resumos) estão no `.gitignore`.
* O Google usa OAuth com permissões só de leitura: o app só lê o que você mesmo poderia ler, e o token pode ser revogado a qualquer momento.
* O modo `--demo` usa empresas fictícias, para mostrar o projeto sem expor dados reais.

## 5. Demonstração (resultados)

| | |
|---|---|
| ![Início](docs/img/tela-inicio.png) Aba Início com céu limpo | ![Chuva](docs/img/tela-chuva.png) Chuva: céu cinza, nuvens fechando, sem sol |
| ![Resumo](docs/img/tela-resumo.png) Aba Resumo do dia | ![E-mails](docs/img/tela-emails.png) Aba E-mails (uma aba por conta) |
| ![Agenda](docs/img/tela-agenda.png) Aba Agenda (Google Agenda) | ![Noite](docs/img/tela-noite.png) Tempestade à noite com relâmpagos |
| ![Vertical](docs/img/vertical-inicio.png) Layout vertical | ![Configurações na vertical](docs/img/config-vertical.png) Configurações na vertical |
| ![Bom dia](docs/img/anim-bom-dia.png) 07:00 bom dia | ![Fim do expediente](docs/img/anim-fim.png) 18:00 fim do expediente |
| ![Animação](docs/img/demo.gif) Clima mudando ao vivo | |

Exemplo do JSON salvo em `data/digest-2026-11-06.json`:

```json
{
  "gerado_em": "2026-11-06T07:00:02",
  "clima": {"cidade": "São Paulo", "temperatura": 20.0, "descricao": "garoa fraca", "nuvens": 99, "intensidade_chuva": 0.2},
  "erros": [],
  "itens": [
    {"empresa": "Acme Ltda", "fonte": "clickup", "tipo": "tarefa", "titulo": "Enviar proposta", "detalhe": "ATRASADA", "prioridade": 3}
  ]
}
```

## 6. Melhorias futuras (roadmap)

1. **Resumo do dia inteiro escrito por IA**: hoje a IA resume só os e-mails; a ideia é transformar também o Slack, o ClickUp e a agenda num parágrafo único com as prioridades do dia.
2. **Outlook e Teams** pelo Microsoft Graph. Ficou de fora desta versão porque exige registrar o app no Microsoft Entra ID da empresa, o que só o TI pode autorizar.
3. **Painel web** com o histórico dos resumos (os JSON diários já estão salvos) e gráfico de quantas tarefas e menções por semana.

## Estrutura do código

```
pixeldigest/
  __main__.py        linha de comando (tela, demo, headless, login, testar)
  config.py          lê, valida e salva config.yaml + .env
  assistente.py      funções dos botões das Configurações (buscar endereço, conectar, testar)
  resumo_email.py    resumo dos e-mails com o Claude (JSON com schema e cache)
  net.py             HTTP com timeout, novas tentativas e erros claros
  models.py          Item, Clima, Digest (o formato comum)
  core.py            Motor: liga gatilhos a ações, em segundo plano
  scheduler.py       tarefas diárias (07:00, 18:00) e por intervalo
  digest.py          junta, ordena, formata e salva o resumo
  notify.py          Discord + ntfy em paralelo, com fila de reenvio
  connectors/        slack, clickup, google, weather, demo
  ui/                scene (cenário), effects (animações), app (abas e navegação), tela (orientação e escala), font,
                     settings (Configurações) e widgets (campos, botões, QR code)
tests/               testes com APIs simuladas e integração Linux isolada
tools/               gerar_gif.py (GIF do README) e gerar_explicacao.py (explicação linha por linha)
docs/                guias, imagens e explicacao/ (o código explicado linha por linha)
```

## Explicação do código linha por linha

A pasta [docs/explicacao/](docs/explicacao/README.md) tem uma página para cada arquivo, com o código em trechos numerados e a explicação de cada linha logo abaixo. O índice sugere uma ordem de leitura, começando por onde o programa inicia (`__main__.py`) e terminando na interface e nos testes.

As páginas são geradas pelo `tools/gerar_explicacao.py` a partir das notas em `docs/explicacao/_notas/`. O código mostrado nas páginas é copiado direto dos arquivos, então nunca fica diferente do código real, e o script avisa se alguma linha de código ficou sem explicação.
