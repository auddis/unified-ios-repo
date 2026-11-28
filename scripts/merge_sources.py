#!/usr/bin/env python3
"""Fetch, normalize, and merge multiple AltStore/SideStore/ESign sources into a unified repo.json."""

from __future__ import annotations

import concurrent.futures
import gzip
import json
import sys
import urllib.error
import urllib.request
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
SOURCES_FILE = ROOT_DIR / "sources.txt"
OUTPUT_FILE = ROOT_DIR / "repo.json"
STATUS_FILE = ROOT_DIR / "sources-status.json"

REPO_META = {
    "name": "Unified iOS Sideloading Repo",
    "subtitle": "All-in-one source combining 32 curated AltStore, SideStore, and IPA repositories",
    "description": "Automatically updated unified iOS sideloading repository.",
    "identifier": "com.auddis.unified-ios-repo",
    "sourceURL": "https://raw.githubusercontent.com/auddis/unified-ios-repo/main/repo.json",
    "website": "https://github.com/auddis/unified-ios-repo",
    "tintColor": "#5E5CE6",
}

USER_AGENTS = [
    "AltStore/1.0 CFNetwork/1494.0.7 Darwin/23.4.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]


def load_source_urls(path: Path) -> list[str]:
    urls: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            urls.append(line)
    return urls


def decode_body(raw: bytes, encoding: str) -> str:
    enc = encoding.lower().strip()
    if enc == "gzip":
        raw = gzip.decompress(raw)
    elif enc == "deflate":
        raw = zlib.decompress(raw)
    return raw.decode("utf-8-sig", errors="replace")


def fetch_json(url: str, timeout: int = 25) -> Any:
    last_err: Exception | None = None
    for ua in USER_AGENTS:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": ua,
                "Accept": "application/json, text/plain, */*",
                "Accept-Encoding": "gzip, deflate",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                text = decode_body(raw, resp.headers.get("Content-Encoding", ""))
                return json.loads(text)
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def extract_app_list(data: Any) -> tuple[str, list[dict[str, Any]]]:
    if isinstance(data, list):
        return ("Unknown Source", [x for x in data if isinstance(x, dict)])
    if not isinstance(data, dict):
        return ("Unknown Source", [])

    source_name = str(data.get("name") or data.get("title") or "Unknown Source").strip()
    for key in ("apps", "applications", "packages", "items", "tweaks", "IPAs", "ipas"):
        val = data.get(key)
        if isinstance(val, list):
            return (source_name, [x for x in val if isinstance(x, dict)])
    for key in ("data", "response", "result"):
        if isinstance(data.get(key), (dict, list)):
            sub_name, sub_apps = extract_app_list(data[key])
            if sub_apps:
                return (source_name if source_name != "Unknown Source" else sub_name, sub_apps)
    return (source_name, [])


def coerce_int(val: Any) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        return int(val) if val >= 0 else None
    if isinstance(val, str) and val.strip().isdigit():
        return int(val.strip())
    return None


def normalize_version(v: dict[str, Any]) -> dict[str, Any] | None:
    dl = str(v.get("downloadURL") or v.get("down") or v.get("url") or "").strip()
    if not dl.startswith(("http://", "https://")):
        return None
    ver = str(v.get("version") or v.get("versionString") or "1.0").strip() or "1.0"
    entry: dict[str, Any] = {
        "version": ver,
        "date": str(v.get("date") or v.get("versionDate") or datetime.now(timezone.utc).strftime("%Y-%m-%d")).strip(),
        "downloadURL": dl,
    }
    size = coerce_int(v.get("size"))
    if size is not None:
        entry["size"] = size
    desc = v.get("localizedDescription") or v.get("versionDescription") or v.get("changelog")
    if isinstance(desc, str) and desc.strip():
        entry["localizedDescription"] = desc.strip()
    for opt in ("minOSVersion", "maxOSVersion", "sha256"):
        if isinstance(v.get(opt), str) and v[opt].strip():
            entry[opt] = v[opt].strip()
    return entry


def normalize_app(raw: dict[str, Any], source_name: str) -> dict[str, Any] | None:
    name = str(raw.get("name") or raw.get("title") or raw.get("appName") or raw.get("trackName") or "").strip()
    bid = str(
        raw.get("bundleIdentifier")
        or raw.get("bundleID")
        or raw.get("bundle_id")
        or raw.get("package")
        or raw.get("identifier")
        or raw.get("id")
        or ""
    ).strip()
    if not name and not bid:
        return None
    if not name:
        name = bid
    if not bid:
        slug = "".join(c.lower() if c.isalnum() else "-" for c in name).strip("-") or "app"
        bid = f"com.unknown.{slug}"

    versions: list[dict[str, Any]] = []
    seen_ver: set[tuple[str, str]] = set()

    raw_versions = raw.get("versions")
    if isinstance(raw_versions, list):
        for rv in raw_versions:
            if isinstance(rv, dict):
                nv = normalize_version(rv)
                if nv:
                    key = (nv["version"], nv["downloadURL"])
                    if key not in seen_ver:
                        seen_ver.add(key)
                        versions.append(nv)

    top_nv = normalize_version(raw)
    if top_nv:
        key = (top_nv["version"], top_nv["downloadURL"])
        if key not in seen_ver:
            seen_ver.add(key)
            versions.insert(0, top_nv)

    if not versions:
        return None

    dev = str(
        raw.get("developerName")
        or raw.get("developer")
        or raw.get("author")
        or raw.get("publisher")
        or raw.get("artistName")
        or source_name
    ).strip()

    latest = versions[0]
    app: dict[str, Any] = {
        "name": name,
        "bundleIdentifier": bid,
        "developerName": dev,
        "version": latest["version"],
        "versionDate": latest["date"],
        "downloadURL": latest["downloadURL"],
        "versions": versions,
    }
    if "size" in latest:
        app["size"] = latest["size"]
    if "localizedDescription" in latest:
        app["versionDescription"] = latest["localizedDescription"]

    for field in ("subtitle", "localizedDescription", "iconURL", "tintColor", "category"):
        val = raw.get(field)
        if isinstance(val, str) and val.strip():
            app[field] = val.strip()

    if "iconURL" not in app:
        for alt_icon in ("icon", "artworkUrl100", "image"):
            val = raw.get(alt_icon)
            if isinstance(val, str) and val.strip().startswith(("http://", "https://")):
                app["iconURL"] = val.strip()
                break

    screenshots = raw.get("screenshots") or raw.get("screenshotURLs")
    if isinstance(screenshots, list) and screenshots:
        app["screenshots"] = screenshots
    elif isinstance(screenshots, dict) and screenshots:
        app["screenshots"] = screenshots

    return app


def fetch_and_normalize(url: str) -> tuple[str, str, list[dict[str, Any]], str | None]:
    try:
        data = fetch_json(url)
        source_name, raw_apps = extract_app_list(data)
        normalized = []
        for item in raw_apps:
            app = normalize_app(item, source_name)
            if app:
                normalized.append(app)
        return (url, source_name, normalized, None)
    except Exception as exc:
        return (url, url, [], str(exc))


def merge_apps(results: list[tuple[str, str, list[dict[str, Any]], str | None]]) -> list[dict[str, Any]]:
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    ver_seen: dict[tuple[str, str], set[tuple[str, str]]] = {}

    for _url, _source_name, apps, _err in results:
        for app in apps:
            key = (app["bundleIdentifier"].lower(), app["name"].lower())
            if key not in merged:
                merged[key] = app
                ver_seen[key] = {(v["version"], v["downloadURL"]) for v in app["versions"]}
            else:
                existing = merged[key]
                seen = ver_seen[key]
                for v in app["versions"]:
                    vk = (v["version"], v["downloadURL"])
                    if vk not in seen:
                        seen.add(vk)
                        existing["versions"].append(v)
                for field in ("iconURL", "subtitle", "localizedDescription", "tintColor", "category", "screenshots"):
                    if field not in existing and field in app:
                        existing[field] = app[field]

    return list(merged.values())


def main() -> int:
    urls = load_source_urls(SOURCES_FILE)
    print(f"Loaded {len(urls)} source URLs from {SOURCES_FILE}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(fetch_and_normalize, urls))

    status_entries = []
    ok_count = 0
    for url, source_name, apps, err in results:
        if err:
            print(f"[WARN] {url} -> {err}", file=sys.stderr)
        else:
            ok_count += 1
            print(f"[OK]   {source_name}: {len(apps)} apps ({url})")
        status_entries.append({
            "name": source_name,
            "url": url,
            "ok": err is None,
            "apps": len(apps),
            "error": err,
        })

    if ok_count == 0:
        print("Error: all sources failed, aborting without overwriting repo.json", file=sys.stderr)
        return 1

    merged_apps = merge_apps(results)
    print(f"Merged {len(merged_apps)} unique apps from {ok_count}/{len(urls)} sources")

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    repo_doc = {
        **REPO_META,
        "apps": merged_apps,
        "news": [
            {
                "title": "Unified Repo Synced",
                "identifier": f"sync-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
                "caption": f"Synced {len(merged_apps):,} apps from {ok_count}/{len(urls)} sources.",
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "tintColor": "#5E5CE6",
                "notify": False,
            }
        ],
    }

    OUTPUT_FILE.write_text(json.dumps(repo_doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    STATUS_FILE.write_text(
        json.dumps({"updatedAt": now_iso, "sourcesOk": ok_count, "sourcesTotal": len(urls), "totalApps": len(merged_apps), "sources": status_entries}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    size_mb = OUTPUT_FILE.stat().st_size / (1024 * 1024)
    print(f"Wrote {OUTPUT_FILE} ({size_mb:.2f} MB) and {STATUS_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
