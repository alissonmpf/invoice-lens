"""The client's dictionary, read here so the spreadsheet uses the same words as the screens."""

import json
from pathlib import Path

_FILE = Path(__file__).parents[2] / "web" / "i18n" / "pt-BR.json"
_PT = json.loads(_FILE.read_text(encoding="utf-8"))


def translate(text: str, lang: str) -> str:
    return _PT.get(text, text) if lang == "pt-BR" else text
