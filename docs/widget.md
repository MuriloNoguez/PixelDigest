# Widgets da área de trabalho

Abra **F10 > Widgets** para montar seu conjunto. Há nove modelos:

| Modelo | Conteúdo |
|---|---|
| Relógio pixel art | Horário no fuso configurado e data |
| CPU | Uso total do processador |
| Memória RAM | Uso percentual e memória em GiB |
| Disco | Espaço utilizado no volume da pasta pessoal |
| Bateria | Carga e alimentação, quando disponíveis |
| Clima | Temperatura, local e condição atual |
| Agenda | Até três próximos compromissos |
| E-mails importantes | Até três mensagens marcadas como importantes ou destacadas por regra |
| Painel completo | Relógio, clima, CPU, RAM, disco e primeiros itens do resumo |

Adicione quantas cópias precisar, até 20 instâncias. Clique numa instância para
escolher modelo, tema, tamanho, monitor e coordenadas. Você pode duplicar, ocultar,
remover ou travar a posição. Use **Salvar e aplicar** para ativar a configuração.
Adicionar o primeiro widget ativa a preferência de mantê-los funcionando ao fechar o painel.

- Arraste pela faixa superior para mover livremente dentro da tela escolhida.
- O botão direito oferece nove posições: cantos, centros das bordas e centro da tela.
- O mesmo menu abre o painel, a personalização dos widgets e **Encerrar PixelDigest**.
- **F8** abre o painel; **F10**, a personalização.
- **Ctrl+Q**, no painel, encerra o app e todos os widgets.

Cada instância guarda sua posição individualmente em `data/widgets-posicoes.json`.
As definições ficam em `config.yaml`, em `widgets.instancias`. Mudar explicitamente
as coordenadas nas configurações tem prioridade sobre um arraste salvo anteriormente.
Se o monitor configurado não existir na abertura, o widget usa a tela principal;
coordenadas fora dos limites são ajustadas para mantê-lo visível.

Os widgets continuam visíveis enquanto o painel está aberto. Todos compartilham o
mesmo motor e monitor de sistema; adicionar instâncias não duplica consultas de APIs.
O desenho dos widgets atualiza duas vezes por segundo; as métricas, a cada dois segundos.

## Integração com Linux

São superfícies da área de trabalho, atrás dos aplicativos, sem barra de título ou
entrada na barra de tarefas. Em Wayland, o compositor precisa oferecer layer-shell;
a integração usa GTK3 e a camada `BOTTOM`, sem reservar espaço. Em X11, usa janela do
tipo `DESKTOP`, mantida abaixo das outras. Isso segue o papel de um componente da
área de trabalho, como os [widgets do Plasma](https://docs.kde.org/stable_kf6/en/plasma-desktop/plasma-desktop/desktop.html).

No Ubuntu/Pop!_OS, prepare as dependências locais:

```bash
./tools/preparar-widget-linux.sh
```

O script extrai pacotes oficiais de gtk-layer-shell e notify-send em `.venv/native`,
sem sudo. GTK3/PyGObject e suas bibliotecas de sistema também precisam estar disponíveis;
a venv deve usar a mesma versão do Python da distribuição.

O painel permanece disponível se faltar suporte ao widget. Windows oferece backend Win32/SDL com bandeja; a fixação no desktop depende do Explorer.
macOS continua com o painel. Veja [os limites da versão 0.3.0](release-0.3.0.md).
COSMIC/Wayland foi validado com três instâncias simultâneas e com painel e widgets
abertos juntos. O comportamento X11 tem testes das propriedades da janela.

## Compatibilidade com a configuração anterior

`./run.sh --widget` continua funcionando. Sem um conjunto personalizado, abre o painel
completo na posição antiga de `data/widget-posicao.json`. Ao criar seu conjunto em
Widgets, a lista personalizada passa a ser usada, inclusive quando todas as instâncias
estiverem ocultas ou removidas. `--tema` aplica a paleta do painel; cada widget personalizado
mantém sua própria paleta.

## Métricas e alertas

CPU é o uso de todos os núcleos; disco é ocupação, não atividade de leitura/escrita.
A primeira amostra de CPU aguarda a próxima leitura. Falta de bateria é apresentada
como indisponibilidade, sem impedir as demais métricas.

As leituras de hardware permanecem locais. Se habilitar alertas do sistema, os avisos
com os percentuais podem ser enviados aos canais escolhidos (inclusive Discord/ntfy).
Configure os limites em **Notificações**: CPU acima de 90% por cinco minutos, disco
acima de 90% e bateria abaixo de 20% são os padrões. Cada tipo avisa no máximo uma vez
a cada seis horas. Não há gráficos históricos de hardware, GPU ou temperatura nesta versão.

Veja também [central, regras e backups](central-e-backup.md).
