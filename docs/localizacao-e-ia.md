# Localização, cenário e IA pelo OmniRoute

## CEP, endereço e clima

Na etapa **Clima** do primeiro acesso, ou em **F10 > Clima**, digite o CEP e clique
em **Buscar CEP**. O app consulta o [ViaCEP](https://viacep.com.br/) e preenche
logradouro, bairro, cidade e UF. O número da residência é opcional e precisa ser
informado por você: ele não vem no CEP.

O endereço é geocodificado pelo OpenStreetMap/Nominatim. A posição pode representar
o CEP/endereço sem número ou apenas o centro da cidade; a tela indica a precisão.
O número preenchido é guardado como parte do endereço e não torna a posição exata.
Se a busca no mapa falhar, o endereço do ViaCEP é preservado, e o clima ainda pode
ser consultado pela cidade. Também é possível buscar um endereço livremente ou
usar **Localização por IP**, que retorna uma aproximação da cidade do provedor,
não um endereço residencial. A detecção por IP ocorre ao clicar no botão.

O [Open-Meteo](https://open-meteo.com/en/docs) fornece clima, previsão e fuso sem
chave. Depois de escolher o local, o app tenta ajustar o fuso automaticamente.
O relógio e o agendamento diário respeitam o fuso configurado.

## Cenário automático

Ao selecionar uma posição de endereço, o app tenta consultar áreas que contêm
o ponto pelo [OpenStreetMap/Overpass](https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_QL#Query_for_areas_(is_in)).
Os atributos mapeados de uso do solo permitem uma **estimativa** de ambiente urbano,
floresta ou campo. Os três cenários têm desenhos diferentes e continuam recebendo
chuva, nuvens, dia e noite.

Isso não é reconhecimento por satélite. Se não houver cobertura no mapa, houver
classificações conflitantes, a API estiver indisponível ou a posição vier apenas
do centro de uma cidade/IP, o resultado é **não classificado**. Nesse caso o app usa
o cenário urbano como padrão visual. Você pode selecionar **Urbano**, **Floresta**
ou **Campo** manualmente, independentemente da estimativa. A paleta dos painéis
(Cidade, Floresta ou Ameixa) é uma escolha separada.

As consultas de CEP, geocodificação e ambiente são feitas sob demanda, não a cada
atualização do clima. O Nominatim tem cache em memória, identificação do aplicativo
e limitação de uma requisição por segundo, conforme sua
[política de uso](https://operations.osmfoundation.org/policies/nominatim/).

Os serviços públicos não exigem chave para esses recursos, mas têm limites de uso.
O endpoint gratuito do Open-Meteo é destinado a uso não comercial; consulte os
[termos e planos](https://open-meteo.com/en/pricing) se distribuir um produto comercial.

## Seu `.env` local

O app cria `.env` se ele ainda não existir, usando `.env.example` com chaves vazias.
Um arquivo existente nunca é substituído por esse processo. No Linux, o arquivo
novo tem permissão `600`; ao salvar chaves pela interface, essa permissão também
é aplicada. O `.env` está no `.gitignore`.

As APIs de endereço e clima não precisam ser cadastradas nesse arquivo. Para IA
e notificações, preencha os campos na tela ou edite o `.env` local. Não é necessário
colocar tokens de todos os provedores do OmniRoute no PixelDigest.

## Conectar o OmniRoute

A ponte segue a API OpenAI-compatible do
[OmniRoute](https://github.com/cheaper-inference/OmniRoute): catálogo em
`GET /v1/models`, inferência em `POST /v1/chat/completions` e autenticação Bearer.

1. Inicie sua instalação do OmniRoute e conecte os provedores no dashboard dele.
2. Gere uma chave em **API Keys** no OmniRoute.
3. No PixelDigest, abra **F10 > Chaves de API > Resumo com IA** (ou a etapa
   **Conectar serviços** do assistente) e escolha **OmniRoute**.
4. Informe a URL base da sua instalação, a chave do roteador e o modelo ou combo.
5. Clique em **Listar modelos**. A tela mostra os primeiros vinte IDs; selecione
   um deles ou digite outro ID disponível no seu dashboard.
6. Use **Testar conexão** para enviar uma mensagem curta pelo modelo escolhido.
7. Clique em **Salvar e aplicar**, ou **Concluir** no primeiro acesso.

O `.env` preparado contém:

```dotenv
OMNIROUTE_BASE_URL=http://localhost:20128/v1
OMNIROUTE_API_KEY=
OMNIROUTE_MODEL=auto
```

`auto` usa o roteamento configurado no OmniRoute; você pode substituí-lo pelo ID
de um modelo ou combo. Troque a URL se sua instalação usar outra porta ou um
endpoint hospedado. A URL pública do site `omniroute.online` não é a URL da sua API.
O provedor escolhido fica no `config.yaml`, em `ia.provedor: omniroute`.

O teste de conexão e os resumos fazem chamadas ao modelo escolhido e podem consumir
a cota/créditos daquele provedor. O texto dos e-mails é enviado ao OmniRoute e ao
provedor que ele selecionar. Um roteador local não significa que o modelo rode
localmente. Escolha **Sem IA** para manter o resumo simples, ou **Claude direto**
para usar sua chave Anthropic sem o roteador.

O retorno é validado antes de aparecer na tela. Em caso de erro, indisponibilidade
ou resposta fora do formato, o app apresenta o resumo simples. O cache leva em
conta o provedor, endpoint, modelo e conteúdo das mensagens; mudar a configuração
não reaproveita indevidamente um resumo de outro endpoint.

## Verificação desta implementação

Os testes automatizados simulam CEP, ambiente, catálogo e inferência, incluindo
falhas e respostas inválidas. Uma consulta real com o CEP público de exemplo do
ViaCEP preencheu o endereço e obteve previsão pelo Open-Meteo. A consulta real ao
Overpass atingiu o tempo limite e retornou corretamente como não classificado.
A inferência com suas contas do OmniRoute depende de um servidor ativo e da sua
chave do roteador; ela não foi exercitada com credenciais reais nesta implementação.
