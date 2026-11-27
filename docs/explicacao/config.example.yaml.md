# `config.example.yaml`

[Voltar ao índice](README.md) · [Ver o arquivo](../../config.example.yaml)

Exemplo de `config.yaml`. O arquivo real é gerado pela tela de Configurações; este exemplo mostra o formato para quem quiser entender ou montar à mão. Não contém nenhum segredo.

### Linhas 1 a 3

```yaml
# Exemplo do config.yaml. Você NÃO precisa editar este arquivo:
# abra o PixelDigest e use a tela de Configurações (botão Configurar ou F10).
# Ela grava o config.yaml (sem segredos) e as chaves no .env.
```

Comentários (no YAML começam com `#`): não é preciso editar, a tela grava sozinha, e as chaves vão para o `.env`.

### Linha 5

```yaml
demo: false
```

Modo demonstração desligado.

### Linhas 6 a 8

```yaml
usuario:
  nome: Felipe
  fuso: America/Sao_Paulo
```

Usuário: nome e fuso horário no padrão IANA. A indentação de dois espaços indica que `nome` e `fuso` pertencem a `usuario`.

### Linhas 9 a 12

```yaml
clima:
  local: Avenida Paulista, São Paulo
  lat: -23.5614
  lon: -46.6559
```

Local do clima: endereço mostrado e coordenadas (preenchidas pela busca de endereço).

### Linhas 13 a 15

```yaml
horarios:
  inicio_dia: '07:00'
  fim_dia: '18:00'
```

Horários: bom dia e fim do expediente. As aspas garantem que "07:00" seja lido como texto, não como número.

### Linhas 16 a 18

```yaml
notificacoes:
  discord: true
  celular: true
```

Notificações ligadas: Discord e celular.

### Linha 19

```yaml
empresas:
```

Lista de empresas. Cada item começa com `-`.

### Linhas 20 a 21

```yaml
- nome: Minha Empresa
  cor: '#3fa7ff'
```

Primeira empresa: nome e cor.

### Linha 22

```yaml
  conectores:
```

Lista de serviços da empresa.

### Linhas 23 a 27

```yaml
  - tipo: slack
    token_env: PD_MINHA_EMPRESA_SLACK_TOKEN    # o token fica no .env
    meu_id: U0123456789
    canais: [C0123ABCD]
    incluir_dms: false
```

Slack: só o NOME da variável do token (`token_env`), nunca o token. O comentário lembra que o valor fica no `.env`. Depois, o id do usuário, os canais e as DMs.

### Linhas 28 a 30

```yaml
  - tipo: clickup
    token_env: PD_MINHA_EMPRESA_CLICKUP_TOKEN
    equipe_id: '1234567'
```

ClickUp: nome da variável do token e o id do workspace.

### Linhas 31 a 34

```yaml
  - tipo: gmail
    credenciais: tokens/google-cliente-minha_empresa.json
    conta: minha_empresa
    agenda: true
```

Gmail: arquivo de credenciais (na pasta `tokens/`, fora do GitHub), nome da conta e agenda ligada.

### Linhas 35 a 36

```yaml
- nome: Pessoal
  cor: '#7ad67a'
```

Segunda "empresa", a conta pessoal, com outra cor.

### Linhas 37 a 41

```yaml
  conectores:
  - tipo: gmail
    credenciais: tokens/google-cliente-minha_empresa.json
    conta: pessoal
    agenda: true
```

Gmail pessoal: pode usar o mesmo arquivo de credenciais do Google, mas com outra conta (`conta: pessoal`), então cada login fica num arquivo separado em `tokens/`.
