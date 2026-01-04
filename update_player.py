import argparse
from typing import Iterable

import update_google_sheet

player_ids: dict[str, str] = {
    "ShadowAid": "8981002251691715",
    "Gus": "1197629675439410",
    "ShadowTwin": "3231317247475209",
}


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Update the Google Sheet for a single player (by player id or a known alias)."
        )
    )
    parser.add_argument(
        "playerId",
        help=(
            "Pokemon-Zone player id (e.g. 8981002251691715) or an alias in player_ids "
            "(e.g. ShadowAid; case-insensitive)"
        ),
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    player_arg = str(args.playerId)
    player_ids_casefold = {key.casefold(): value for key, value in player_ids.items()}
    resolved_player_id = player_ids.get(
        player_arg, player_ids_casefold.get(player_arg.casefold(), player_arg)
    )

    update_google_sheet.update_for_players([resolved_player_id])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
