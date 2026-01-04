# Pokémon TCG Pocket Web Scraper

This Python script scrapes the Pokémon TCG Pocket website to extract card information such as name, type, HP, attacks, weaknesses, and more.
It then converts this data into JSON and optionally saves it to a CSV file.

## Features

- Scrapes card information from the Pokémon TCG Pocket website.
- Extracts data like name, type, HP, attacks, weaknesses, and image URLs.
- Saves the extracted data in JSON format.
- It can be used as an API by <https://github.com/LucachuTW/CARDS-PokemonPocket-scrapper/blob/main/pokemon_cards.json>

## Requirements

This project requires Python 3.x. To run the script, you need to install the required packages listed in `requirements.txt`. You can install them using pip:

   ```bash
   pip install -r requirements.txt
   ```

### Installation

1. Clone the repository:

   ```bash
   git clone https://github.com/LucachuTW/CARDS-PokemonPocket-scrapper.git pokemon-tcg-scraper
   cd pokemon-tcg-scraper
   ```

## Usage

### Open a browser to a URL and copy out the page HTML

This uses Playwright to open a real browser, navigate to the URL, and save the page's visible text.

1. Install Python deps:

   ```powershell
   .\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
   ```

2. Install the Playwright browser binaries (one-time per machine / environment):

   ```powershell
   .\\.venv\\Scripts\\python.exe -m playwright install
   ```

3. Run the script:

   ```powershell
   .\\.venv\\Scripts\\python.exe .\\browser_copy.py --url "https://example.com" --out .\\page.txt
   ```

### Export Pokemon-Zone player API via browser (HAR)

Some Pokemon-Zone endpoints may return a Cloudflare "challenge" when called directly from scripts (HTTP 403), even though they work in a real browser. If you have legitimate access to the data in-browser, you can export the network response and extract it locally.

1. Open Edge/Chrome and visit:
    - https://www.pokemon-zone.com/api/players/<PLAYER_ID>/
2. Open DevTools → **Network**.
3. Reload the page.
4. Find the request to `/api/players/<PLAYER_ID>/`.
5. Right-click the request → **Save all as HAR with content** (or export HAR from the Network panel).

Then extract the JSON body from the HAR:

```powershell
.\\.venv\\Scripts\\python.exe .\\har_extract.py .\\your_export.har --match-url "/api/players/<PLAYER_ID>/" --as-json --out pokemon_zone_player.json
```
## Data Source

The data for Pokémon cards was obtained from the [Pocket Limitless TCG](https://pocket.limitlesstcg.com/cards) website.

This data was used for the creation of the dataset in JSON.
