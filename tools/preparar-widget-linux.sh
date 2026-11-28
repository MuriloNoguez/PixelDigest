#!/usr/bin/env bash
# Dependências oficiais da distribuição, extraídas na venv sem alterar o sistema.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
projeto="$PWD"
if ! command -v apt-get >/dev/null || ! command -v dpkg-deb >/dev/null; then
  echo 'Instale PyGObject, GTK3 e gtk-layer-shell pelos pacotes da sua distribuição.'
  exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  echo 'Execute ./run.sh primeiro para preparar a venv.'
  exit 1
fi
temporario="$(mktemp -d)"
trap 'rm -rf -- "$temporario"' EXIT
cd -- "$temporario"
apt-get download libgtk-layer-shell0 gir1.2-gtklayershell-0.1 libnotify-bin \
  gir1.2-ayatanaappindicator3-0.1 libayatana-appindicator3-1 libayatana-indicator3-7 \
  libayatana-ido3-0.4-0 gir1.2-dbusmenu-glib-0.4 libdbusmenu-glib4 libdbusmenu-gtk3-4
mkdir -p -- "$projeto/.venv/native"
for pacote in ./*.deb; do
  dpkg-deb -x "$pacote" "$projeto/.venv/native"
done
echo 'gtk-layer-shell e notify-send instalados localmente em .venv/native.'
