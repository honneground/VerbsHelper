"""Download and verify the external archives pinned in SOURCES_MANIFEST.json."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request

SOURCES_DIR = Path(__file__).resolve().parents[1] / "data" / "sources"
MANIFEST_PATH = SOURCES_DIR / "SOURCES_MANIFEST.json"


def verify_source(path, source):
    if not path.is_file():
        raise ValueError(f"Missing archive: {path.name}. Run scripts/fetch_external_sources.py.")
    digest = hashlib.sha256()
    with path.open("rb") as archive:
        for chunk in iter(lambda: archive.read(1024 * 1024), b""):
            digest.update(chunk)
    if path.stat().st_size != source["bytes"] or digest.hexdigest() != source["sha256"]:
        raise ValueError(
            f"{source['filename']} does not match the locked size and SHA-256. "
            "Restore the pinned archive or explicitly review and update the manifest."
        )


def read_manifest():
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))["sources"]


def verify_sources():
    sources = read_manifest()
    for source in sources.values():
        verify_source(SOURCES_DIR / source["filename"], source)
    return sources


def download_source(source, dest):
    request = urllib.request.Request(
        source["url"], headers={"User-Agent": "VerbsHelper-DataPipeline/1.0"}
    )
    with tempfile.TemporaryDirectory(dir=SOURCES_DIR) as staging:
        candidate = Path(staging) / dest.name
        with urllib.request.urlopen(request, timeout=120) as response, candidate.open("wb") as output:
            shutil.copyfileobj(response, output)
        verify_source(candidate, source)
        os.replace(candidate, dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="re-download the pinned archives")
    args = parser.parse_args()
    for source in read_manifest().values():
        dest = SOURCES_DIR / source["filename"]
        if args.force or not dest.exists():
            print(f"Downloading {dest.name}", flush=True)
            download_source(source, dest)
        else:
            verify_source(dest, source)
        print(f"Verified {dest.name}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
