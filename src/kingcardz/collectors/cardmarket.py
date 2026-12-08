import json
from datetime import date
from pathlib import Path
from typing import Any
import requests

# Flux JSON public Price Guide MTG de Cardmarket (à vérifier lors du test Jalon 1)
CARDMARKET_PRICE_GUIDE_URL = (
    "https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_1.json"
)
HEADERS = {
    "User-Agent": "ObservatoirePrixMTG/1.0 (projet-data-mastere)",
    "Accept": "application/json",
}


def extract_cardmarket_ids(scryfall_cards: list[dict[str, Any]]) -> set[int]:
    """Récupère les cardmarket_id valides depuis le brut Scryfall (279 cartes)."""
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

    # Sauvegarde brute telle que reçue (exigence F1 / F2)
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
    with open("scryfall_raw_2026-12-08.json", "r", encoding="utf-8") as f:
        scryfall_data = json.load(f)

    ids = extract_cardmarket_ids(scryfall_data)
    filtered = fetch_cardmarket_prices(
        ids, Path(f"data/raw/cardmarket/cardmarket_raw_{today}.json")
    )
    print(f"{len(filtered)}/{len(ids)} cartes retrouvées sur Cardmarket.")
