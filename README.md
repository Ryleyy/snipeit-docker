# Snipe-IT on Docker

The Docker Compose stack I run for IT asset management: Snipe-IT and MariaDB, published through a Cloudflare Tunnel, plus a small container that imports CDW order exports. It runs on a Windows host with Docker Desktop.

## Services

| Service | Image | What it does |
| --- | --- | --- |
| `app` | `snipe/snipe-it` | Snipe-IT. A scheduler override moves backups to 2 AM daily (upstream is weekly), sends alerts at 7 AM on weekdays (upstream is midnight), and runs the inventory sync. I use Snipe-IT's built-in Intune adapter for that. |
| `db` | `mariadb:11.4.7` | The database. Snipe-IT waits for its health check before it starts. |
| `tunnel` | `cloudflare/cloudflared` | Publishes Snipe-IT through a Cloudflare Tunnel, so the host has no inbound ports open to the internet. |
| `cdw2snipe` | built from `./cdw2snipe` | Watches an inbox folder for CDW order exports and imports them with [cdw2snipe](https://github.com/CampusTech/cdw2snipe), then sets the supplier on the imported assets. |

## How the CDW import works

`cdw2snipe/watch.sh` checks `cdw2snipe/data/inbox` every 60 seconds:

- It polls instead of watching for file events, because those don't cross the Windows-to-WSL2 bind mount under Docker Desktop.
- It waits until a file's size stops changing, so it never reads a half-copied workbook, and it skips Excel's `~$` lock files.
- After each import it runs `set_supplier.py`, which sets the supplier to CDW on every asset that has CDW order data. It runs even when cdw2snipe v1.0.0 exits with an error, because that version fails to parse a response after the writes have already landed.
- Finished files move to `processed/`. Files with errors move to `review/`.

## Setup

1. Copy `.env.example` to `.env` and fill in the app key, database and mail settings, `SNIPE_CDW_API_TOKEN` and `TUNNEL_TOKEN`.
2. Copy `cdw2snipe/cdw2snipe.example.yaml` to `cdw2snipe/data/cdw2snipe.yaml`, then run `docker compose run --rm cdw2snipe cdw2snipe setup` once to create the CDW custom fields.
3. Create a supplier named `CDW` in Snipe-IT (**Settings > Suppliers**).
4. Run `docker compose up -d --build`.
5. Drop CDW order exports (`.xlsx`) into `cdw2snipe/data/inbox`.

## Security notes

- Secrets live only in `.env`, which is gitignored.
- The CDW token belongs to a Snipe-IT service account that can only view and edit assets.
- `data/` holds the database, uploads and backups. Never commit it.

## Credits and license

- [Snipe-IT](https://github.com/grokability/snipe-it) is AGPL-3.0. `overrides/Kernel.php` is derived from it and stays under AGPL-3.0.
- [cdw2snipe](https://github.com/CampusTech/cdw2snipe) is by CampusTech.
- Everything else in this repo is [MIT](LICENSE).
