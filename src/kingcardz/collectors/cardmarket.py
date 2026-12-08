from datetime import date
import json
from pathlib import Path
from typing import Any
import requests

CARDMARKET_PRICE_GUIDE_URL = (
    "https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_1.json"
)
HEADERS = {
    "User-Agent": "ObservatoirePrixMTG/1.0 (projet-data-mastere)",
    "Accept": "application/json",
}


def find_latest_scryfall_file(samples_dir: Path = Path("docs/samples")) -> Path:
    """Trouve le fichier JSON Scryfall le plus récent dans docs/samples/."""
    candidates = sorted(samples_dir.glob("*scryfall*.json"))
    if not candidates:
        candidates = sorted(
            p
            for p in samples_dir.glob("*.json")
            if not p.name.startswith(("cardmarket", "frankfurter"))
        )
    if not candidates:
        raise FileNotFoundError(f"Aucun fichier JSON Scryfall trouvé dans {samples_dir}")
    return candidates[-1]


def extract_cardmarket_ids(scryfall_cards: list[dict[str, Any]]) -> set[int]:
    """Récupère les cardmarket_id valides depuis le brut Scryfall."""
    return {
        int(card["cardmarket_id"])
        for card in scryfall_cards
        if card.get("cardmarket_id") is not None
    }


def fetch_cardmarket_prices(
    target_ids: set[int], raw_output_path: Path
) -> list[dict[str, Any]]:
    """Télécharge le guide de prix Cardmarket, archive le brut et filtre nos cartes."""
    response = requests.get(
        CARDMARKET_PRICE_GUIDE_URL, headers=HEADERS, timeout=30
    )
    response.raise_for_status()
    payload = response.json()

    raw_output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(raw_output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)

    price_guides = payload.get("priceGuides", [])
    return [
        entry
        for entry in price_guides
        if entry.get("idProduct") in target_ids
    ]


if __name__ == "__main__":
    today = date.today().isoformat()
    scryfall_file = find_latest_scryfall_file()
    print(f"Lecture du fichier Scryfall : {scryfall_file}")

    with open(scryfall_file, "r", encoding="utf-8") as f:
        scryfall_data = json.load(f)

    ids = extract_cardmarket_ids(scryfall_data)
    output_file = Path(f"data/raw/cardmarket/cardmarket_raw_{today}.json")
    filtered = fetch_cardmarket_prices(ids, output_file)
    print(f"Cardmarket OK : {len(filtered)}/{len(ids)} cartes retrouvées -> {output_file}")
