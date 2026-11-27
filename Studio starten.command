#!/bin/bash
# Klangbrücke-Studio starten: Doppelklick im Finder. Beenden: dieses Fenster schließen.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
uv run studio || read -r -p "Etwas hat nicht geklappt. Enter drücken zum Schließen."
