#!/usr/bin/env python3
"""
Set the Snipe-IT supplier on assets that carry CDW order data.

An asset counts as CDW-sourced if any custom field whose db_column starts
with the marker prefix (default `_snipeit_cdw_`) has a value. Those are the
fields cdw2snipe populates, so this runs as a follow-up pass after an import.

Stdlib only -- no pip install needed in the cdw2snipe image.
"""

import html
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

SNIPE_URL = os.environ["SNIPE_URL"].rstrip("/")
SNIPE_TOKEN = os.environ["SNIPE_TOKEN"]
SUPPLIER_NAME = os.getenv("SUPPLIER_NAME", "CDW")
MARKER_PREFIX = os.getenv("MARKER_PREFIX", "_snipeit_cdw_")
DRY_RUN = os.getenv("SUPPLIER_DRY_RUN", "false").lower() in ("1", "true", "yes")

API = f"{SNIPE_URL}/api/v1"


def log(msg):
    print(f"[supplier] {msg}", flush=True)


def call(method, path, params=None, body=None):
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)

    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {SNIPE_TOKEN}")
    req.add_header("Accept", "application/json")
    if data:
        req.add_header("Content-Type", "application/json")

    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read().decode())

    # Snipe returns HTTP 200 for application errors; the truth is in the body.
    if isinstance(payload, dict) and payload.get("status") == "error":
        raise RuntimeError(f"{method} {path}: {payload.get('messages')}")
    return payload


def clean(value):
    return html.unescape(str(value)).strip() if value else ""


def find_supplier_id(name):
    offset = 0
    while True:
        body = call("GET", "/suppliers", {"limit": 500, "offset": offset})
        rows = body.get("rows", [])
        for row in rows:
            if clean(row.get("name")).lower() == name.lower():
                return row["id"]
        offset += len(rows)
        if not rows or offset >= body.get("total", 0):
            return None


def is_cdw_sourced(asset):
    for meta in (asset.get("custom_fields") or {}).values():
        if not isinstance(meta, dict):
            continue
        if str(meta.get("field", "")).startswith(MARKER_PREFIX) and clean(meta.get("value")):
            return True
    return False


def main():
    supplier_id = find_supplier_id(SUPPLIER_NAME)
    if supplier_id is None:
        log(f"ERROR: no supplier named {SUPPLIER_NAME!r} in Snipe -- create it first "
            f"(Settings > Suppliers). Nothing changed.")
        sys.exit(1)
    log(f"supplier {SUPPLIER_NAME!r} = id {supplier_id}")

    checked = cdw_sourced = updated = already = failed = 0
    offset = 0

    while True:
        body = call("GET", "/hardware", {"limit": 500, "offset": offset})
        rows = body.get("rows", [])

        for asset in rows:
            checked += 1
            if not is_cdw_sourced(asset):
                continue
            cdw_sourced += 1

            current = asset.get("supplier") or {}
            if current.get("id") == supplier_id:
                already += 1
                continue

            tag = clean(asset.get("asset_tag"))
            was = clean(current.get("name")) or "(none)"

            if DRY_RUN:
                log(f"WOULD SET {tag}: supplier {was} -> {SUPPLIER_NAME}")
                updated += 1
                continue

            try:
                call("PATCH", f"/hardware/{asset['id']}", body={"supplier_id": supplier_id})
                log(f"{tag}: supplier {was} -> {SUPPLIER_NAME}")
                updated += 1
            except (RuntimeError, urllib.error.URLError) as exc:
                log(f"{tag}: FAILED -- {exc}")
                failed += 1

        offset += len(rows)
        if not rows or offset >= body.get("total", 0):
            break

    log(f"done. checked={checked} cdw_sourced={cdw_sourced} updated={updated} "
        f"already_set={already} failed={failed}"
        + ("  [DRY RUN]" if DRY_RUN else ""))

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
