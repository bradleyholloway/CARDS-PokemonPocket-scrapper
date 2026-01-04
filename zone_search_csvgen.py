import argparse
import csv
import json
from pathlib import Path
from typing import Any


Pathish = str | Path


CSV_COLUMNS = ["url", "cardDefKey"]


def trim_last_path_segment(url: str) -> str:
    url = url.strip()
    if not url:
        return ""

    # Keep query/fragment if they exist (unlikely here, but safe).
    base, sep, suffix = url.partition("?")
    if not sep:
        base, sep, suffix = url.partition("#")

    base = base.rstrip("/")
    if "/" not in base:
        trimmed = base
    else:
        trimmed = base.rsplit("/", 1)[0]

    if sep:
        return f"{trimmed}{sep}{suffix}"
    return trimmed


def uppercase_middle_segment(url: str) -> str:
    url = url.strip()
    if not url:
        return ""

    base, sep, suffix = url.partition("?")
    if not sep:
        base, sep, suffix = url.partition("#")

    leading_slash = base.startswith("/")
    parts = [p for p in base.strip("/").split("/") if p]

    # Expected format after trimming: /cards/<set>/<number>
    if len(parts) >= 3 and parts[0].lower() == "cards":
        segment = parts[1]
        if segment.lower().startswith("promo-"):
            promo_suffix = segment[len("promo-") :]
            parts[1] = f"P-{promo_suffix.upper()}" if promo_suffix else "P-"
        else:
            parts[1] = segment[:1].upper() + segment[1:]

    rebuilt = ("/" if leading_slash else "") + "/".join(parts)
    if sep:
        return f"{rebuilt}{sep}{suffix}"
    return rebuilt


def zone_search_results_from_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract a list of result objects from a Pokemon-Zone search payload.

    Expected shape:
      {"data": {"results": [{"url": "...", "cardDefKey": "..."}, ...]}}
    """

    data = payload.get("data")
    if not isinstance(data, dict):
        raise ValueError(
            "Expected payload['data'] to be an object, got " f"{type(data).__name__}"
        )

    results = data.get("results")
    if not isinstance(results, list):
        raise ValueError(
            "Expected payload['data']['results'] to be an array, got "
            f"{type(results).__name__}"
        )

    return [item for item in results if isinstance(item, dict)]


def load_zone_search_results(json_path: Pathish) -> list[dict[str, Any]]:
    json_path = Path(json_path)
    with json_path.open("r", encoding="utf-8") as f:
        payload = json.load(f)

    if not isinstance(payload, dict):
        raise ValueError(
            f"Expected JSON object at top-level in {json_path}, got {type(payload).__name__}"
        )

    return zone_search_results_from_payload(payload)


def write_zone_search_csv(results: list[dict[str, Any]], csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for item in results:
            raw_url = item.get("url", "")
            writer.writerow(
                {
                    "url": (
                        uppercase_middle_segment(trim_last_path_segment(raw_url))
                        if isinstance(raw_url, str)
                        else ""
                    ),
                    "cardDefKey": item.get("cardDefKey", ""),
                }
            )


def generate_zone_search_csv(
    *,
    input_json: Pathish | dict[str, Any] = "pokemon_zone_search.json",
    output_csv: Pathish = "pokemon_zone_search.csv",
) -> int:
    """Convenience wrapper to create the zone search CSV.

    - `input_json` can be a path (str/Path) or an already-loaded payload dict.
    - Returns the number of rows written.
    """

    if isinstance(input_json, (str, Path)):
        results = load_zone_search_results(input_json)
    else:
        results = zone_search_results_from_payload(input_json)

    write_zone_search_csv(results, Path(output_csv))
    return len(results)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate a CSV with url and cardDefKey from pokemon_zone_search.json"
    )
    parser.add_argument(
        "--input",
        default="pokemon_zone_search.json",
        help="Path to input JSON file (default: pokemon_zone_search.json)",
    )
    parser.add_argument(
        "--output",
        default="pokemon_zone_search.csv",
        help="Path to output CSV file (default: pokemon_zone_search.csv)",
    )
    args = parser.parse_args()

    output_path = Path(args.output)

    rows = generate_zone_search_csv(input_json=args.input, output_csv=output_path)
    print(f"Wrote {rows} rows to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
