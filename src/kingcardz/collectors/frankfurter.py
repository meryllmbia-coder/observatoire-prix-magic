import json
from datetime import date
from pathlib import Path
from typing import Any
import requests

FRANKFURTER_URL = "https://api.frankfurter.dev/v1/latest"


def fetch_usd_to_eur_rate(raw_output_path: Path) -> dict[str, Any]:
    """Récupère le taux de change officiel USD -> EUR du jour via Frankfurter."""
    params = {"base": "USD", "symbols": "EUR"}
    response = requests.get(FRANKFURTER_URL, params=params, timeout=15)
    response.raise_for_status()
    payload = response.json()

    raw_output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(raw_output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    return {
        "date_taux": payload["date"],
        "taux_usd_eur": float(payload["rates"]["EUR"]),
    }
