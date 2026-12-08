"""Rapprochement et normalisation en EUR des sources Scryfall, Cardmarket et Frankfurter."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
from typing import Any

import pandas as pd

from kingcardz.collectors.cardmarket import find_latest_scryfall_file


def normalize_scryfall(
    scryfall_cards: list[dict[str, Any]], collect_date: str
) -> pd.DataFrame:
    """Met à plat les fiches brutes Scryfall et type les colonnes numériques."""
    rows: list[dict[str, Any]] = []
    for card in scryfall_cards:
        prices = card.get("prices") or {}
        rows.append(
            {
                "date_collecte": collect_date,
                "scryfall_id": card["id"],
                "oracle_id": card["oracle_id"],
                "cardmarket_id": card.get("cardmarket_id"),
                "carte": card["name"],
                "set": card["set"],
                "digital": bool(card.get("digital", False)),
                "sf_usd": prices.get("usd"),
                "sf_usd_foil": prices.get("usd_foil"),
                "sf_eur": prices.get("eur"),
                "sf_eur_foil": prices.get("eur_foil"),
                "sf_tix": prices.get("tix"),
            }
        )

    df = pd.DataFrame(rows)
    df["cardmarket_id"] = pd.to_numeric(df["cardmarket_id"], errors="coerce").astype("Int64")
    for col in ("sf_usd", "sf_usd_foil", "sf_eur", "sf_eur_foil", "sf_tix"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def normalize_cardmarket(
    cardmarket_payload: dict[str, Any] | list[dict[str, Any]],
) -> pd.DataFrame:
    """Extrait et dédoublonne les cotations Cardmarket indexées sur idProduct."""
    entries = (
        cardmarket_payload.get("priceGuides", [])
        if isinstance(cardmarket_payload, dict)
        else cardmarket_payload
    )

    rows: list[dict[str, Any]] = []
    for item in entries:
        if item.get("idProduct") is None:
            continue
        rows.append(
            {
                "cardmarket_id": item["idProduct"],
                "cm_low_eur": item.get("low"),
                "cm_trend_eur": item.get("trend"),
                "cm_avg1_eur": item.get("avg1"),
                "cm_avg7_eur": item.get("avg7"),
                "cm_avg30_eur": item.get("avg30"),
                "cm_foil_trend_eur": item.get("foilTrend"),
            }
        )

    if not rows:
        return pd.DataFrame(
            columns=[
                "cardmarket_id",
                "cm_low_eur",
                "cm_trend_eur",
                "cm_avg1_eur",
                "cm_avg7_eur",
                "cm_avg30_eur",
                "cm_foil_trend_eur",
            ]
        )

    df = pd.DataFrame(rows).drop_duplicates(subset=["cardmarket_id"], keep="last")
    df["cardmarket_id"] = pd.to_numeric(df["cardmarket_id"], errors="coerce").astype("Int64")
    for col in (
        "cm_low_eur",
        "cm_trend_eur",
        "cm_avg1_eur",
        "cm_avg7_eur",
        "cm_avg30_eur",
        "cm_foil_trend_eur",
    ):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def reconcile_sources(
    scryfall_cards: list[dict[str, Any]],
    cardmarket_payload: dict[str, Any] | list[dict[str, Any]],
    frankfurter_payload: dict[str, Any],
    collect_date: str | None = None,
) -> pd.DataFrame:
    """Rapproche Scryfall, Cardmarket et Frankfurter en une table unifiée en EUR."""
    run_date = collect_date or date.today().isoformat()
    df_sf = normalize_scryfall(scryfall_cards, run_date)
    df_cm = normalize_cardmarket(cardmarket_payload)

    # 1. Jointure gauche sur cardmarket_id == idProduct (conserve les 300 cartes)
    df = df_sf.merge(df_cm, on="cardmarket_id", how="left")

    # 2. Application du taux officiel BCE USD -> EUR (Frankfurter)
    taux_usd_eur = float(frankfurter_payload["rates"]["EUR"])
    df["taux_usd_eur"] = taux_usd_eur
    df["date_taux_bce"] = frankfurter_payload["date"]
    df["sf_usd_en_eur"] = (df["sf_usd"] * taux_usd_eur).round(2)

    # 3. Prix de référence européen : priorité au trend Cardmarket, sinon EUR Scryfall
    df["prix_ref_eu_eur"] = df["cm_trend_eur"].fillna(df["sf_eur"])

    # 4. Écart de prix US vs EU harmonisé en euros et en pourcentage
    df["ecart_us_eu_eur"] = (df["sf_usd_en_eur"] - df["prix_ref_eu_eur"]).round(2)
    df["ecart_us_eu_pct"] = (
        (df["ecart_us_eu_eur"] / df["prix_ref_eu_eur"]) * 100
    ).round(2)

    return df


def run_reconciliation(
    scryfall_path: Path,
    cardmarket_path: Path,
    frankfurter_path: Path,
    output_csv_path: Path,
    collect_date: str | None = None,
) -> pd.DataFrame:
    """Charge les 3 JSON bruts du jour, exécute le rapprochement et écrit le CSV."""
    with open(scryfall_path, "r", encoding="utf-8") as f:
        scryfall_data = json.load(f)

    with open(cardmarket_path, "r", encoding="utf-8") as f:
        cardmarket_data = json.load(f)

    with open(frankfurter_path, "r", encoding="utf-8") as f:
        frankfurter_data = json.load(f)

    df_unified = reconcile_sources(
        scryfall_cards=scryfall_data,
        cardmarket_payload=cardmarket_data,
        frankfurter_payload=frankfurter_data,
        collect_date=collect_date,
    )

    output_csv_path.parent.mkdir(parents=True, exist_ok=True)
    df_unified.to_csv(output_csv_path, index=False, encoding="utf-8")
    return df_unified


if __name__ == "__main__":
    today = date.today().isoformat()
    df_result = run_reconciliation(
        scryfall_path=find_latest_scryfall_file(),
        cardmarket_path=Path(f"data/raw/cardmarket/cardmarket_raw_{today}.json"),
        frankfurter_path=Path(f"data/raw/frankfurter/frankfurter_raw_{today}.json"),
        output_csv_path=Path(f"data/processed/prix_unifies_{today}.csv"),
        collect_date=today,
    )
    print(f"Rapprochement terminé : {len(df_result)} cartes exportées.")
