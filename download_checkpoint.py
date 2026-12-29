import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from urllib.parse import quote, urlencode
from urllib.request import urlopen


PREFIX = "checkpoints/pi05_libero/"


def download_file(item, destination, mirror_base=None):
    relative = Path(item["name"][len(PREFIX):])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Unsafe object path")
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    expected = int(item["size"])
    if not target.exists() or target.stat().st_size != expected:
        partial = target.with_name(target.name + ".part")
        url = "https://storage-download.googleapis.com/openpi-assets/" + quote(item["name"], safe="/")
        if mirror_base:
            if not item.get("md5Hash"):
                raise ValueError("Mirrors require an official MD5 checksum")
            url = mirror_base.rstrip("/") + "/" + quote(str(relative), safe="/")
        if shutil.which("aria2c"):
            subprocess.run([
                "aria2c", "--max-connection-per-server=16", "--split=16", "--min-split-size=1M",
                "--file-allocation=none", "--auto-file-renaming=false", "--allow-overwrite=true",
                "--continue=true", "--max-tries=12", "--retry-wait=5", "--timeout=60",
                "--console-log-level=warn", "--summary-interval=30",
                "--dir", str(target.parent), "--out", target.name + ".segmented", url,
            ], check=True)
            partial = target.with_name(target.name + ".segmented")
        else:
            subprocess.run([
                "curl", "--fail", "--location", "--silent", "--show-error", "--retry", "8",
                "--retry-all-errors", "--connect-timeout", "30", "--speed-limit", "1024",
                "--speed-time", "90", "--continue-at", "-", "--output", str(partial), url,
            ], check=True)
        if partial.stat().st_size != expected:
            raise ValueError(f"Size mismatch: {relative}")
        partial.replace(target)
    if item.get("md5Hash"):
        with target.open("rb") as source:
            checksum = base64.b64encode(hashlib.file_digest(source, "md5").digest()).decode()
        if checksum != item["md5Hash"]:
            raise ValueError(f"MD5 mismatch: {relative}")
    print(f"Verified {relative} ({expected:,} bytes)", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Download and verify the public official pi05_libero checkpoint")
    parser.add_argument("destination", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--mirror-base", help="Optional same-file mirror; official MD5 verification remains mandatory")
    parser.add_argument("--manifest", type=Path, help="Previously fetched official GCS object manifest")
    args = parser.parse_args()
    items = []
    page_token = None
    while args.manifest is None:
        query = {"prefix": PREFIX, "fields": "items(name,size,md5Hash),nextPageToken"}
        if page_token:
            query["pageToken"] = page_token
        url = "https://storage.googleapis.com/storage/v1/b/openpi-assets/o?" + urlencode(query)
        with urlopen(url, timeout=60) as response:
            page = json.load(response)
        items.extend(page.get("items", []))
        page_token = page.get("nextPageToken")
        if not page_token:
            break
    if args.manifest is not None:
        items = json.loads(args.manifest.read_text())
    if not items:
        raise ValueError("Official checkpoint listing was empty")
    args.destination.mkdir(parents=True, exist_ok=True)
    (args.destination / "official_manifest.json").write_text(json.dumps(items, indent=2))
    print(f"Downloading {len(items)} files, {sum(int(item['size']) for item in items):,} bytes", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        list(executor.map(lambda item: download_file(item, args.destination, args.mirror_base), items))
    (args.destination / "download_manifest.json").write_text(json.dumps(items, indent=2))
    print("Checkpoint verified", flush=True)


if __name__ == "__main__":
    main()
