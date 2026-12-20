#!/usr/bin/env bash
# Kopiuje na serwer (przez SSH) wszystkie pliki projektu, które nie są
# ignorowane przez .gitignore, a następnie uruchamia na serwerze jedną komendę.
#
# Użycie: ./deploy.sh
set -euo pipefail

# --- Konfiguracja -----------------------------------------------------------
SSH_HOST="01miru@s22.mydevil.net"          # użytkownik@host (lub alias z ~/.ssh/config)
SSH_PORT="22"                        # port SSH
REMOTE_DIR="/home/01miru/domains/track.zebratest.pl/public_python"            # katalog docelowy na serwerze
REMOTE_COMMAND="touch /home/01miru/domains/track.zebratest.pl/public_python/tmp/restart.txt && echo 'Deploy OK'"   # komenda uruchamiana po skopiowaniu
# ----------------------------------------------------------------------------

LOCAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$LOCAL_DIR"

SSH=(ssh -p "$SSH_PORT" "$SSH_HOST")

# Lista plików: śledzone + nieśledzone, ale nieignorowane (bez plików usuniętych z dysku).
list_files() {
    git ls-files -z --cached --others --exclude-standard |
        while IFS= read -r -d '' f; do
            [[ -e "$f" ]] && printf '%s\0' "$f"
        done
}

# macOS (bsdtar) – bez metadanych Apple (._*, xattr), które psują rozpakowanie na Linuksie.
TAR_FLAGS=()
if tar --version 2>/dev/null | grep -q bsdtar; then
    export COPYFILE_DISABLE=1
    TAR_FLAGS+=(--no-mac-metadata)
fi

echo "==> Kopiowanie plików do ${SSH_HOST}:${REMOTE_DIR}"
list_files |
    tar "${TAR_FLAGS[@]+"${TAR_FLAGS[@]}"}" --null -T - -czf - |
    "${SSH[@]}" "mkdir -p '$REMOTE_DIR' && tar -xzf - -C '$REMOTE_DIR'"

echo "==> Uruchamianie komendy na serwerze: $REMOTE_COMMAND"
"${SSH[@]}" "$REMOTE_COMMAND"

echo "==> Gotowe"
