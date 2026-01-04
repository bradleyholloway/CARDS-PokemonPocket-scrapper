import argparse
import os
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import urlparse

import gspread

import import_player_cards


SPREADSHEET_ID = "1z6J2-yuxWn5sbrcRhhqNApHpic9jztPk63Q1mazQWvc"
WORKSHEET_NAME: str | None = None  # None => first worksheet
PLAYERS_DIR = "./data/players"
CARDS_CSV = "./data/all_cards.csv"


MAX_CELLS_PER_BATCH = 5000


def _normalize_zone_card_url(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""

    # Accept full URLs and bare paths.
    if "://" in raw:
        parsed = urlparse(raw)
        path = parsed.path
    else:
        path = raw

    # Drop query/fragment if present in a non-URL string.
    path = path.split("?", 1)[0].split("#", 1)[0].strip()
    if not path:
        return ""

    parts = [p for p in path.strip("/").split("/") if p]
    if not parts:
        return ""

    # Normalize /cards/<set>/<number>/<slug> -> /cards/<set>/<number>
    if len(parts) >= 4 and parts[0].lower() == "cards":
        parts = parts[:3]

    # Normalize set segment casing (matches zone_search_csvgen behavior)
    if len(parts) >= 3 and parts[0].lower() == "cards":
        segment = parts[1]
        if segment.lower().startswith("promo-"):
            promo_suffix = segment[len("promo-") :]
            parts[1] = f"P-{promo_suffix.upper()}" if promo_suffix else "P-"
        else:
            parts[1] = segment[:1].upper() + segment[1:]

        parts[0] = "cards"

    return "/" + "/".join(parts)


def _find_header_index(headers: list[str], *, wanted: str) -> int | None:
    wanted_norm = (wanted or "").strip().lower()
    if not wanted_norm:
        return None

    for idx, header in enumerate(headers):
        if (header or "").strip().lower() == wanted_norm:
            return idx
    return None


def _chunked(
    items: list[gspread.Cell], *, chunk_size: int
) -> Iterable[list[gspread.Cell]]:
    for i in range(0, len(items), chunk_size):
        yield items[i : i + chunk_size]


@dataclass(frozen=True)
class PlayerColumn:
    player_id: str
    col_index: int  # 1-based for Sheets


def _resolve_player_columns(
    headers: list[str],
    *,
    player_ids: list[str],
    player_id_to_name: dict[str, str],
) -> list[PlayerColumn]:
    header_to_col: dict[str, int] = {}
    for idx, header in enumerate(headers, start=1):
        key = (header or "").strip().lower()
        if key:
            # Keep first occurrence.
            header_to_col.setdefault(key, idx)

    resolved: list[PlayerColumn] = []
    missing: list[str] = []

    for player_id in player_ids:
        name = (player_id_to_name.get(player_id) or "").strip()

        candidates: list[str] = [player_id]
        if name:
            candidates.extend([name, f"{name} ({player_id})"])

        col = None
        for c in candidates:
            col = header_to_col.get(c.strip().lower())
            if col:
                break

        if not col:
            missing.append(player_id)
            continue

        resolved.append(PlayerColumn(player_id=player_id, col_index=col))

    if missing:
        available = ", ".join([h for h in headers if h])
        raise ValueError(
            "Missing player columns in sheet header for: "
            + ", ".join(missing)
            + ". Expected headers matching a player id or player name. "
            + f"Available headers: {available}"
        )

    return resolved


def update_google_sheet(
    *,
    credentials_path: str | None,
    player_ids: list[str],
    fetch: bool,
) -> None:
    if not player_ids:
        raise ValueError("At least one --player-id is required")

    creds = credentials_path or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if not creds:
        raise ValueError(
            "Google credentials not provided. Pass --credentials <service_account.json> "
            "or set GOOGLE_APPLICATION_CREDENTIALS."
        )

    if fetch:
        import_player_cards.load_required_data(player_ids)

    gc = gspread.service_account(filename=creds)
    sh = gc.open_by_key(SPREADSHEET_ID)
    ws = sh.worksheet(WORKSHEET_NAME) if WORKSHEET_NAME else sh.get_worksheet(0)
    if ws is None:
        raise ValueError("Worksheet not found")

    headers = ws.row_values(1)
    url_header_idx0 = _find_header_index(headers, wanted="url")
    url_col = (url_header_idx0 + 1) if url_header_idx0 is not None else 1

    sheet_urls = ws.col_values(url_col)

    player_id_to_name = import_player_cards._load_player_id_to_name(
        player_ids, players_dir=PLAYERS_DIR
    )
    player_columns = _resolve_player_columns(
        headers, player_ids=player_ids, player_id_to_name=player_id_to_name
    )

    # Build per-player normalized owned maps once.
    owned_by_player: dict[str, dict[str, int]] = {}
    for pc in player_columns:
        raw = import_player_cards.load_player_cards_for_sheets(
            pc.player_id,
            players_dir=PLAYERS_DIR,
            cards_csv=CARDS_CSV,
        )
        owned_by_player[pc.player_id] = {
            _normalize_zone_card_url(url): int(amount) for url, amount in raw.items()
        }

    updates: list[gspread.Cell] = []
    # sheet_urls includes header in row 1.
    for row_idx, cell_value in enumerate(sheet_urls, start=1):
        if row_idx == 1:
            continue
        norm_url = _normalize_zone_card_url(str(cell_value))
        if not norm_url:
            continue

        for pc in player_columns:
            owned = owned_by_player.get(pc.player_id, {}).get(norm_url, 0)
            updates.append(
                gspread.Cell(row=row_idx, col=pc.col_index, value=str(int(owned)))
            )

    if not updates:
        return

    for batch in _chunked(updates, chunk_size=MAX_CELLS_PER_BATCH):
        ws.update_cells(
            batch, value_input_option=gspread.utils.ValueInputOption.user_entered
        )


def update_for_players(player_ids: list[str]) -> None:
    update_google_sheet(
        credentials_path=".\\.secrets\\shadowaid-adcf5bef08d3.json",
        player_ids=player_ids,
        fetch=True,
    )


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Update the Google Sheet with per-player owned counts for every URL row."
        )
    )
    parser.add_argument(
        "--credentials",
        help=(
            "Path to Google service-account credentials JSON. "
            "If omitted, uses GOOGLE_APPLICATION_CREDENTIALS."
        ),
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    player_ids = ["8981002251691715"]

    update_google_sheet(
        credentials_path=args.credentials,
        player_ids=player_ids,
        fetch=False,
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
