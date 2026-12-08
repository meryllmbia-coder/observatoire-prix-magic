from datetime import date
import json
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


if __name__ == "__main__":
    today = date.today().isoformat()
    output_file = Path(f"data/raw/frankfurter/frankfurter_raw_{today}.json")
    result = fetch_usd_to_eur_rate(output_file)
    print(f"Frankfurter OK ({result['date_taux']}) : 1 USD = {result['taux_usd_eur']} EUR -> {output_file}")
