# Wallapop Monitor (GitHub Actions + Telegram)

Monitor Wallapop listings according to `config.json` and send Telegram notifications.
Runs every 15 minutes via GitHub Actions.

## Features
- Multiple searches in a single config
- Filters by keywords (title + description), blacklist, maximum price
- Search around cities with a given radius (coordinates from `cities.json`, fallback to Nominatim geocoding if missing)
- Sends notifications via Telegram bot
- Deduplication via `id` stored in `data/seen_ids.json`

## Quick start
1. Clone the repository and edit `config.json`.
2. Create a Telegram bot via @BotFather and get `BOT_TOKEN`.
3. Get your `CHAT_ID` (for example via @userinfobot).
4. In GitHub: `Settings → Secrets and variables → Actions`, add secrets:
   - `BOT_TOKEN`
   - `CHAT_ID`
5. (Optional) To commit `data/seen_ids.json` back to the repo automatically,
   create `GH_TOKEN` (PAT with `repo` permissions) and set workflow `permissions: contents: write`.

## config.json format
```json
{
  "searches": [
    {
      "name": "Monitor 27 4K",
      "keywords_any": ["monitor", "монитор"],
      "must_have": ["27", "4k"],
      "blacklist": ["defecto", "roto", "pantalla rota"],
      "max_price": 50,
      "cities": ["Elche"],
      "radius_km": 15
    }
  ]
}
```

- `keywords_any` — at least one of these words should appear in title/description
- `must_have` — all words must appear
- `blacklist` — if any word appears, discard the listing
- `max_price` — maximum price in euros
- `cities` — list of cities to search around
- `radius_km` — radius in kilometers around each city

## Local run
```bash
pip install -r requirements.txt
export BOT_TOKEN=... CHAT_ID=...
python wallapop_checker.py
```

## GitHub Actions
Workflow runs every 15 minutes:
- Sets up Python
- Installs dependencies
- Runs the monitor script
- (Optional) Commits updated `seen_ids.json` back to repo
