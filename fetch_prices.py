import csv
import json
import logging
import time
from datetime import date
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Configuration de la journalisation (exigée à la place de print)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [KingCardz] - %(levelname)s - %(message)s",
)

# Racine du dépôt GitHub : observatoire-prix-magic/
REPO_ROOT = Path(__file__).resolve().parents[3]
CSV_PATH = REPO_ROOT / "config" / "top300_cartes_magic_competitif.csv"
SAMPLES_DIR = REPO_ROOT / "docs" / "samples"

SCRYFALL_COLLECTION_URL = "https://api.scryfall.com/cards/collection"
HEADERS = {
    "User-Agent": "KingCardzPriceObservatory/1.0 (contact@kingcardz.fr)",
    "Accept": "application/json",
}


def create_http_session() -> requests.Session:
    """Crée une session HTTP avec retries automatiques sur les erreurs temporaires."""
    session = requests.Session()
    retry_strategy = Retry(
        total=3,
        backoff_factor=1.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.headers.update(HEADERS)
    return session


def load_scryfall_ids(csv_path: Path = CSV_PATH) -> list[str]:
    """Lit les 300 identifiants scryfall_id depuis le référentiel compétitif."""
    if not csv_path.exists():
        raise FileNotFoundError(
            f"Fichier introuvable : {csv_path}. "
            "Vérifie que top300_cartes_magic_competitif.csv est bien dans le dossier config/."
        )

    with csv_path.open(mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        ids = [row["scryfall_id"].strip() for row in reader if row.get("scryfall_id")]

    logging.info("%d identifiants Scryfall chargés depuis %s", len(ids), csv_path.name)
    return ids


def collect_daily_prices(csv_path: Path = CSV_PATH) -> dict:
    """Collecte les prix du jour et métadonnées brutes Scryfall pour les 300 cartes."""
    scryfall_ids = load_scryfall_ids(csv_path)
    session = create_http_session()
    all_cards_raw: list[dict] = []

    # Découpage par lots de 75 cartes (limite maximale de l'endpoint /cards/collection)
    batch_size = 75
    for i in range(0, len(scryfall_ids), batch_size):
        batch = [{"id": sid} for sid in scryfall_ids[i : i + batch_size]]
        batch_num = (i // batch_size) + 1
        logging.info("Envoi du lot %d (%d cartes) à l'API Scryfall...", batch_num, len(batch))

        response = session.post(
            SCRYFALL_COLLECTION_URL,
            json={"identifiers": batch},
            timeout=15,
        )
        response.raise_for_status()

        payload = response.json()
        all_cards_raw.extend(payload.get("data", []))

        # Respect strict du rate limit Scryfall (10 requêtes/seconde max)
        time.sleep(0.15)

    # Sauvegarde brute horodatée telle que reçue (conforme F1 / F2)
    today = date.today().isoformat()
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    output_path = SAMPLES_DIR / f"scryfall_raw_{today}.json"
    output_path.write_text(
        json.dumps(all_cards_raw, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    logging.info(
        "Collecte KingCardz terminée : %d cartes enregistrées dans %s",
        len(all_cards_raw),
        output_path,
    )
    return {"date": today, "count": len(all_cards_raw), "output": str(output_path)}


if __name__ == "__main__":
    collect_daily_prices()
