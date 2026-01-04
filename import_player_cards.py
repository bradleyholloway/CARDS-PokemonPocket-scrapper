import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

import browser_copy


def load_required_data(playerIds: Iterable[str]) -> None:
    fetch_all_cards()
    for playerId in playerIds:
        fetch_player_cards(playerId)


def fetch_all_cards() -> None:
    url = "https://www.pokemon-zone.com/api/cards/search/?"
    out_path = "./data/all_cards.json"
    browser_copy.save_visible_text(url, out_path, headless=False)


def fetch_player_cards(playerId: str) -> None:
    url = f"https://www.pokemon-zone.com/api/players/{playerId}/"
    out_path = f"./data/players/{playerId}_cards.json"
    browser_copy.save_visible_text(url, out_path, headless=False)


def _load_carddef_to_url_map(csv_path: str | Path) -> dict[str, str]:
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(
            f"Cards CSV not found: {csv_path}. Generate it from the zone search JSON first."
        )

    mapping: dict[str, str] = {}
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if (
            not reader.fieldnames
            or "cardDefKey" not in reader.fieldnames
            or "url" not in reader.fieldnames
        ):
            raise ValueError(
                f"Expected columns 'url' and 'cardDefKey' in {csv_path}, got {reader.fieldnames}"
            )

        for row in reader:
            card_def_key = (row.get("cardDefKey") or "").strip()
            url = (row.get("url") or "").strip()
            if card_def_key and url and card_def_key not in mapping:
                mapping[card_def_key] = url

    return mapping


def _load_player_payload(json_path: str | Path) -> dict[str, Any]:
    json_path = Path(json_path)
    if not json_path.exists():
        raise FileNotFoundError(
            f"Player JSON not found: {json_path}. Fetch it first with import_player_cards()."
        )

    with json_path.open("r", encoding="utf-8") as f:
        payload = json.load(f)

    if not isinstance(payload, dict):
        raise ValueError(
            f"Expected JSON object at top-level in {json_path}, got {type(payload).__name__}"
        )

    return payload


def _player_name_from_payload(payload: dict[str, Any]) -> str | None:
    data = payload.get("data")
    if not isinstance(data, dict):
        return None

    player = data.get("player")
    if not isinstance(player, dict):
        return None

    name = player.get("name")
    if isinstance(name, str):
        name = name.strip()
        if name:
            return name

    return None


def _load_player_id_to_name(
    playerIds: Iterable[str], *, players_dir: str | Path = "./data/players"
) -> dict[str, str]:
    players_dir = Path(players_dir)
    mapping: dict[str, str] = {}
    for player_id in playerIds:
        json_path = players_dir / f"{player_id}_cards.json"
        try:
            payload = _load_player_payload(json_path)
        except FileNotFoundError:
            continue

        name = _player_name_from_payload(payload)
        if name:
            mapping[player_id] = name

    return mapping


def _dedupe_headers(headers: list[str], *, playerIds: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    unique: list[str] = []

    for idx, header in enumerate(headers):
        count = seen.get(header, 0)
        if count == 0:
            unique.append(header)
        else:
            unique.append(f"{header} ({playerIds[idx]})")
        seen[header] = count + 1

    return unique


def _player_card_amounts_by_card_id(payload: dict[str, Any]) -> dict[str, int]:
    """Return a mapping of cardId/cardDefKey -> owned count.

    Pokemon-Zone player payload shape (relevant subset):
      {"data": {"cards": [{"cardId": "PK_...", "amount": 2, ...}, ...]}}
    """

    data = payload.get("data")
    if not isinstance(data, dict):
        raise ValueError(
            f"Expected payload['data'] to be an object, got {type(data).__name__}"
        )

    cards = data.get("cards", [])
    if not isinstance(cards, list):
        raise ValueError(
            f"Expected payload['data']['cards'] to be an array, got {type(cards).__name__}"
        )

    totals: dict[str, int] = defaultdict(int)
    for item in cards:
        if not isinstance(item, dict):
            continue

        card_id = item.get("cardId")
        amount = item.get("amount")
        if not isinstance(card_id, str) or not card_id:
            continue

        if isinstance(amount, bool):
            continue
        if isinstance(amount, int):
            totals[card_id] += amount
        elif isinstance(amount, float):
            totals[card_id] += int(amount)

    return dict(totals)


def load_player_cards_for_sheets(
    playerId: str,
    *,
    players_dir: str | Path = "./data/players",
    cards_csv: str | Path = "./data/all_cards.csv",
) -> dict[str, int]:
    """Create a mapping of /cards/... URL -> owned count for one player."""

    json_path = Path(players_dir) / f"{playerId}_cards.json"
    payload = _load_player_payload(json_path)
    carddef_to_url = _load_carddef_to_url_map(cards_csv)

    card_amounts = _player_card_amounts_by_card_id(payload)
    url_to_owned: dict[str, int] = {}
    for card_def_key, owned in card_amounts.items():
        url = carddef_to_url.get(card_def_key)
        if url:
            url_to_owned[url] = owned

    return url_to_owned


def build_combined_owned_view(
    playerIds: Iterable[str],
    *,
    players_dir: str | Path = "./data/players",
    cards_csv: str | Path = "./data/all_cards.csv",
) -> tuple[list[str], dict[str, dict[str, int]]]:
    """Return (ordered_urls, url -> {playerId -> ownedCount})."""

    carddef_to_url = _load_carddef_to_url_map(cards_csv)
    ordered_urls: list[str] = []
    seen: set[str] = set()
    for url in carddef_to_url.values():
        if url not in seen:
            ordered_urls.append(url)
            seen.add(url)

    combined: dict[str, dict[str, int]] = {url: {} for url in ordered_urls}
    for player_id in playerIds:
        owned_by_url = load_player_cards_for_sheets(
            player_id, players_dir=players_dir, cards_csv=cards_csv
        )
        for url, owned in owned_by_url.items():
            combined.setdefault(url, {})[player_id] = owned

    return ordered_urls, combined


def write_combined_view_csv(
    output_csv: str | Path,
    *,
    ordered_urls: list[str],
    playerIds: list[str],
    combined: dict[str, dict[str, int]],
    query: str | None = None,
    playerHeaders: dict[str, str] | None = None,
) -> None:
    output_csv = Path(output_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    effective_query = (query or "").strip()
    if effective_query == "?":
        effective_query = ""

    headers = [((playerHeaders or {}).get(pid) or pid) for pid in playerIds]
    headers = _dedupe_headers(headers, playerIds=playerIds)
    fieldnames = ["url", *headers]
    with output_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for url in ordered_urls:
            if effective_query and effective_query.lower() not in url.lower():
                continue
            per_player = combined.get(url, {})
            row: dict[str, Any] = {"url": url}
            for player_id, header in zip(playerIds, headers, strict=False):
                row[header] = int(per_player.get(player_id, 0))
            writer.writerow(row)


def write_combined_view_json(
    output_json: str | Path,
    *,
    ordered_urls: list[str],
    playerIds: list[str],
    combined: dict[str, dict[str, int]],
    query: str | None = None,
) -> None:
    output_json = Path(output_json)
    output_json.parent.mkdir(parents=True, exist_ok=True)

    effective_query = (query or "").strip()
    if effective_query == "?":
        effective_query = ""

    rows: list[dict[str, Any]] = []
    for url in ordered_urls:
        if effective_query and effective_query.lower() not in url.lower():
            continue
        per_player = combined.get(url, {})
        row: dict[str, Any] = {"url": url}
        for player_id in playerIds:
            row[player_id] = int(per_player.get(player_id, 0))
        rows.append(row)

    with output_json.open("w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)


def import_player_cards(player_ids: list[str]) -> None:
    load_required_data(player_ids)

    player_headers = _load_player_id_to_name(player_ids, players_dir="./data/players")

    ordered_urls, combined = build_combined_owned_view(
        player_ids,
        players_dir="./data/players",
        cards_csv="./data/all_cards.csv",
    )

    write_combined_view_csv(
        output_csv="./data/combined_player_cards.csv",
        ordered_urls=ordered_urls,
        playerIds=player_ids,
        combined=combined,
        query="?",
        playerHeaders=player_headers,
    )

    print(f"Wrote combined_player_cards.csv to ./data/combined_player_cards.csv")
    print(f"Players: {', '.join(player_ids)}")


def main() -> int:
    player_ids = ["8981002251691715"]
    import_player_cards(player_ids)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
