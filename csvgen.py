import argparse
import csv
import json
from pathlib import Path
from typing import Any


CSV_COLUMNS = [
    "unique_key",
    "first_alternate_unique_key",
    "name",
    "type",
    "rarity",
    "crafting_cost",
    "set_details",
    "pack",
]


def _safe_get_first_alternate_unique_key(card: dict[str, Any]) -> str:
    alternate_versions = card.get("alternate_versions")
    if not isinstance(alternate_versions, list) or not alternate_versions:
        return ""

    first = alternate_versions[0]
    if not isinstance(first, dict):
        return ""

    unique_key = first.get("unique_key")
    return unique_key if isinstance(unique_key, str) else ""


def card_to_csv_row(card: dict[str, Any]) -> dict[str, Any]:
    return {
        "unique_key": card.get("unique_key", ""),
        "first_alternate_unique_key": _safe_get_first_alternate_unique_key(card),
        "name": card.get("name", ""),
        "type": card.get("type", ""),
        "rarity": card.get("rarity", ""),
        "crafting_cost": card.get("crafting_cost", ""),
        "set_details": card.get("set_details", ""),
        "pack": card.get("pack", ""),
    }


def load_cards(json_path: Path) -> list[dict[str, Any]]:
    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError(
            f"Expected JSON array of cards in {json_path}, got {type(data).__name__}"
        )

    cards: list[dict[str, Any]] = []
    for item in data:
        if isinstance(item, dict):
            cards.append(item)
    return cards


def write_cards_csv(cards: list[dict[str, Any]], csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for card in cards:
            writer.writerow(card_to_csv_row(card))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate a CSV (one row per card) from pokemon_cards.json"
    )
    parser.add_argument(
        "--input",
        default="pokemon_cards.json",
        help="Path to input JSON file (default: pokemon_cards.json)",
    )
    parser.add_argument(
        "--output",
        default="pokemon_cards.csv",
        help="Path to output CSV file (default: pokemon_cards.csv)",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    cards = load_cards(input_path)
    write_cards_csv(cards, output_path)
    print(f"Wrote {len(cards)} rows to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
