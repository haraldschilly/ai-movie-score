"""Klangbrücke: lokales Studio (Weboberfläche) für die Filmmusik-Pipeline.

    uv run studio            # startet den Server und öffnet den Browser
    uv run studio --no-browser --port 8765

Das Studio beobachtet `songs/*.ly`, setzt bei jeder Änderung eine Vorschau
(SVG-Partitur + MIDI) nach `output/.studio/<name>/` und schickt Ereignisse per
WebSocket an die Oberfläche. Die MP3 entsteht weiterhin mit `uv run render`.
"""
