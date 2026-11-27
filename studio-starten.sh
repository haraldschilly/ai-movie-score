#!/bin/bash
# Klangbrücke-Studio starten (Linux). Beenden: Strg+C oder Fenster schließen.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:$PATH"
uv run studio || read -r -p "Etwas hat nicht geklappt. Enter drücken zum Schließen."
