#!/usr/bin/env python3
"""Sync the latest upstream TVGO-webOS release into this Homebrew Channel repository.

This script only uses the Python standard library so it can run locally or in GitHub Actions.
It downloads the latest upstream IPK, verifies its checksum, extracts the icon/appinfo,
mirrors the corresponding source tarball (GPL-3.0), and regenerates the repository JSON.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

OWNER = "repaa818"
REPO = "tvgo-webos-repo"
SITE_URL = f"https://{OWNER}.github.io/{REPO}"

UPSTREAM = "markgyoni/tvgo-webos"
UPSTREAM_URL = f"https://github.com/{UPSTREAM}"
APP_ID = "dev.markgyoni.tvgo"
APP_TITLE = "TVGO-WebOS"
SHORT_DESCRIPTION = (
    "Watch Magyar Telekom TV GO on your LG TV, with your own subscription."
)
CATEGORY = "streaming"
POOL = "main"
WEBOS_RELEASE = ">=6.0"

ROOT = Path(__file__).resolve().parent.parent
ICON_PATH = ROOT / "icons" / f"{APP_ID}.png"
IPK_DIR = ROOT / "ipks"
MANIFEST_DIR = ROOT / "manifests" / APP_ID
API_DIR = ROOT / "api"
LATEST_DIR = API_DIR / "apps" / APP_ID / "releases"
FULL_DESCRIPTION_REL = f"apps/{APP_ID}/full_description.html"
SOURCE_DIR = ROOT / "source"
SCREENSHOT_DIR = ROOT / "screenshots"

USER_AGENT = f"{OWNER}/{REPO} repository sync script"


def fetch(url: str, token: str | None = None) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    if url.startswith("https://api.github.com/"):
        headers["Accept"] = "application/vnd.github+json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            return res.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"GET {url} failed: HTTP {exc.code} {exc.reason}") from exc


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def write_json(path: Path, data: object) -> None:
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def ar_members(data: bytes):
    """Yield (name, content) for a Debian/webOS ar archive (an .ipk)."""
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("Not an ar archive")
    pos = 8
    while pos + 60 <= len(data):
        header = data[pos : pos + 60]
        pos += 60
        name = header[:16].decode("ascii", "replace").strip()
        size = int(header[48:58].decode("ascii").strip())
        content = data[pos : pos + size]
        pos += size + (size % 2)
        if name.endswith("/"):
            name = name[:-1]
        yield name, content


def extract_ipk_info(ipk: bytes) -> tuple[dict, bytes]:
    """Return (appinfo.json, icon bytes) from an .ipk."""
    data_tar = None
    for name, content in ar_members(ipk):
        if name == "data.tar.gz":
            data_tar = content
            break
    if data_tar is None:
        raise ValueError("IPK has no data.tar.gz")

    appinfo = None
    icon_name = None
    icon_bytes = None
    with tarfile.open(fileobj=io.BytesIO(data_tar), mode="r:gz") as tar:
        members = {m.name.lstrip("./"): m for m in tar.getmembers()}
        appinfo_key = next(
            (
                key
                for key in members
                if key == f"usr/palm/applications/{APP_ID}/appinfo.json"
                or key.endswith(f"/applications/{APP_ID}/appinfo.json")
            ),
            None,
        )
        if appinfo_key is None:
            raise ValueError(f"appinfo.json for {APP_ID} not found in IPK")
        appinfo = json.loads(tar.extractfile(members[appinfo_key]).read().decode("utf-8"))
        app_dir = appinfo_key.rsplit("/", 1)[0]
        for key in ("largeIcon", "icon"):
            candidate = appinfo.get(key)
            if not candidate:
                continue
            member_key = f"{app_dir}/{candidate}"
            if member_key in members:
                icon_name = candidate
                icon_bytes = tar.extractfile(members[member_key]).read()
                break
    if appinfo is None or icon_bytes is None:
        raise ValueError("Could not find appinfo.json or icon in IPK")
    return appinfo, icon_bytes


def extract_screenshots(source_tar: bytes) -> list[str]:
    """Copy docs/*.jpg from the upstream source tarball into screenshots/."""
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    names = []
    with tarfile.open(fileobj=io.BytesIO(source_tar), mode="r:gz") as tar:
        for member in tar.getmembers():
            if not member.isfile():
                continue
            parts = Path(member.name).parts
            if len(parts) >= 2 and parts[-2] == "docs" and parts[-1].lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                target = SCREENSHOT_DIR / parts[-1]
                with tar.extractfile(member) as src:
                    target.write_bytes(src.read())
                names.append(parts[-1])
    return sorted(names)


def update_readme(version: str, ipk_name: str, ipk_sha: str, ipk_size: int) -> None:
    readme_path = ROOT / "README.md"
    if not readme_path.exists():
        return
    text = readme_path.read_text(encoding="utf-8")
    start = "<!-- current-package:start -->"
    end = "<!-- current-package:end -->"
    block = (
        f"{start}\n"
        f"| Package | Version | File | Size | SHA-256 |\n"
        f"| --- | --- | --- | --- | --- |\n"
        f"| `{APP_ID}` | `{version}` | [`{ipk_name}`](ipks/{ipk_name}) | {ipk_size} bytes | `{ipk_sha}` |\n"
        f"{end}"
    )
    if start in text and end in text:
        text = re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block, text, flags=re.S)
        write_text(readme_path, text)


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    release = json.loads(
        fetch(f"https://api.github.com/repos/{UPSTREAM}/releases/latest", token).decode("utf-8")
    )
    tag = release["tag_name"]
    version = tag.lstrip("v")
    assets = release.get("assets", [])

    ipk_assets = [a for a in assets if a["name"].lower().endswith(".ipk")]
    preferred = [a for a in ipk_assets if a["name"].startswith(f"{APP_ID}_")]
    ipk_asset = (preferred or ipk_assets)[0] if (preferred or ipk_assets) else None
    if ipk_asset is None:
        raise RuntimeError(f"No .ipk asset found in upstream release {tag}")

    ipk_name = ipk_asset["name"]
    ipk_url = ipk_asset["browser_download_url"]
    print(f"Latest upstream release: {tag} ({ipk_name})")
    ipk_bytes = fetch(ipk_url, token)
    ipk_sha = sha256_bytes(ipk_bytes)

    # Verify against SHA256SUMS.txt when upstream publishes it, or the API digest.
    sums_asset = next((a for a in assets if a["name"].upper() == "SHA256SUMS.TXT"), None)
    expected_sha = None
    if sums_asset:
        sums_text = fetch(sums_asset["browser_download_url"], token).decode("utf-8", "replace")
        for line in sums_text.splitlines():
            parts = line.split()
            if len(parts) >= 2 and Path(parts[-1].lstrip("*")).name == ipk_name:
                expected_sha = parts[0].lower()
                break
    if not expected_sha and ipk_asset.get("digest", "").startswith("sha256:"):
        expected_sha = ipk_asset["digest"].split(":", 1)[1].lower()
    if expected_sha and expected_sha != ipk_sha:
        raise RuntimeError(f"Checksum mismatch for {ipk_name}: expected {expected_sha}, got {ipk_sha}")
    print(f"IPK SHA-256: {ipk_sha}")

    appinfo, icon_bytes = extract_ipk_info(ipk_bytes)
    app_version = str(appinfo.get("version", version))
    if app_version != version:
        print(f"Warning: release tag version {version} != appinfo version {app_version}", file=sys.stderr)
        version = app_version
    title = appinfo.get("title") or APP_TITLE

    # Mirror the matching upstream source (GPL-3.0) and its license.
    source_url = f"https://codeload.github.com/{UPSTREAM}/tar.gz/refs/tags/{tag}"
    source_tar = fetch(source_url, token)
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    source_file = SOURCE_DIR / "tvgo-webos-source.tar.gz"
    source_file.write_bytes(source_tar)
    source_sha = sha256_bytes(source_tar)
    write_text(
        SOURCE_DIR / "SOURCE.txt",
        f"Project: {UPSTREAM_URL}\n"
        f"Release tag: {tag}\n"
        f"Source archive: {UPSTREAM_URL}/archive/refs/tags/{tag}.tar.gz\n"
        f"SHA-256: {source_sha}\n"
        f"License: GPL-3.0-or-later\n"
        f"\n"
        f"The file tvgo-webos-source.tar.gz is an unmodified copy of the source archive for\n"
        f"{tag}, included to satisfy the GPL's corresponding source requirement for the\n"
        f"IPK hosted in this repository.\n",
    )
    upstream_license = (ROOT / "LICENSE")
    try:
        with tarfile.open(fileobj=io.BytesIO(source_tar), mode="r:gz") as tar:
            member = next((m for m in tar.getmembers() if m.name.endswith("/LICENSE")), None)
            if member and not upstream_license.exists():
                with tar.extractfile(member) as src:
                    upstream_license.write_bytes(src.read())
            docs_member = next((m for m in tar.getmembers() if m.name.endswith(f"/docs/watching.jpg")), None)
            if docs_member:
                extract_screenshots(source_tar)
    except tarfile.TarError:
        pass

    # Write icon and IPK, removing previous versions of the IPK.
    ICON_PATH.parent.mkdir(parents=True, exist_ok=True)
    ICON_PATH.write_bytes(icon_bytes)
    IPK_DIR.mkdir(parents=True, exist_ok=True)
    for old in IPK_DIR.glob("*.ipk"):
        old.unlink()
    (IPK_DIR / ipk_name).write_bytes(ipk_bytes)

    # Write manifests, keeping only the current version.
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    for old in MANIFEST_DIR.glob("*.json"):
        old.unlink()
    manifest = {
        "id": APP_ID,
        "version": version,
        "type": appinfo.get("type", "web"),
        "title": title,
        "appDescription": SHORT_DESCRIPTION,
        "iconUri": f"{SITE_URL}/icons/{APP_ID}.png",
        "sourceUrl": UPSTREAM_URL,
        "rootRequired": False,
        "ipkUrl": f"{SITE_URL}/ipks/{ipk_name}",
        "ipkHash": {"sha256": ipk_sha},
        "ipkSize": len(ipk_bytes),
    }
    write_json(MANIFEST_DIR / f"{version}.json", manifest)

    package = {
        "id": APP_ID,
        "title": title,
        "iconUri": f"{SITE_URL}/icons/{APP_ID}.png",
        "manifestUrl": f"{SITE_URL}/manifests/{APP_ID}/{version}.json",
        "manifest": manifest,
        "pool": POOL,
        "category": CATEGORY,
        "requirements": {"webosRelease": WEBOS_RELEASE},
        "shortDescription": SHORT_DESCRIPTION,
    }
    paging = {
        "page": 1,
        "count": 1,
        "maxPage": 1,
        "itemsTotal": 1,
        "prevUrl": None,
        "nextUrl": None,
    }

    apps = {
        "paging": paging,
        "packages": [{**package, "fullDescriptionUrl": FULL_DESCRIPTION_REL}],
    }
    write_json(API_DIR / "apps.json", apps)
    # Root alias, for clients that expect /apps.json at the site root.
    write_json(ROOT / "apps.json", apps)

    latest = {
        **package,
        "fullDescriptionUrl": "../../full_description.html",
    }
    write_json(LATEST_DIR / "latest.json", latest)

    # Checksums file for the binary and the corresponding source.
    write_text(
        ROOT / "SHA256SUMS.txt",
        f"{ipk_sha}  ipks/{ipk_name}\n{source_sha}  source/tvgo-webos-source.tar.gz\n",
    )
    update_readme(version, ipk_name, ipk_sha, len(ipk_bytes))
    print(f"Updated repository to {title} {version}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
