# Celular: notificações

O PixelDigest usa o **ntfy**, um serviço gratuito de notificações. Ele funciona por "tópicos": quem publica num tópico faz o aviso chegar em todo mundo que assinou.

O programa publica no tópico `NTFY_TOPIC` (PC → celular): resumo do dia, urgentes e fim do expediente.

Os tópicos do ntfy.sh são públicos para quem souber o nome. Por isso, escolha um nome difícil de adivinhar (ex.: `pixeldigest-felipe-8f3k2q`), ou clique em **Gerar** na aba Notificações. Se quiser mais segurança, use um servidor ntfy próprio com `NTFY_TOKEN`.

## Receber as notificações

1. Instale o app **ntfy** (Play Store, F-Droid ou App Store).
2. Toque em **+** e assine o tópico que aparece em **Configurações > Notificações** (ou leia o QR code com a câmera).
3. No PC, clique em **Testar celular** ou rode `python -m pixeldigest testar`. A notificação chega no celular e no Discord.
