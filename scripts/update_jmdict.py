"""Pin the latest jmdict-simplified release in SOURCES_MANIFEST.json.

The EDRDG licence asks software that uses JMdict to update its data regularly.
See "Updating JMdict" in docs/DATA_DEPENDENCIES.md for the steps that follow.
"""

import argparse
import json
import os
from pathlib import Path
import urllib.request

from fetch_external_sources import MANIFEST_PATH

LATEST_RELEASE = "https://api.github.com/repos/scriptin/jmdict-simplified/releases/latest"
SOURCE, ARCHIVE = "jmdict_examples_eng", "jmdict-examples-eng"


def latest_release():
    request = urllib.request.Request(LATEST_RELEASE, headers={"User-Agent": "VerbsHelper-DataPipeline/1.0"})
    # GitHub limits anonymous requests from shared CI machines.
    if token := os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def pin(source, release, prefix):
    """The manifest entry for the same archive in another release."""
    version = release["tag_name"]
    filename = f"{prefix}-{version}.json.zip"
    asset = next((asset for asset in release["assets"] if asset["name"] == filename), None)
    if asset is None:
        raise ValueError(f"Release {version} has no {filename}")
    algorithm, _, digest = (asset.get("digest") or "").partition(":")
    if algorithm != "sha256" or len(digest) != 64:
        raise ValueError(f"Release {version} gives no SHA-256 for {filename}")
    return source | {"version": version, "url": asset["browser_download_url"], "filename": filename,
                     "bytes": asset["size"], "sha256": digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="only print the versions, as pinned=… and latest=…")
    args = parser.parse_args()
    manifest = json.loads(Path(MANIFEST_PATH).read_text(encoding="utf-8"))
    sources = manifest["sources"]
    release = latest_release()
    pinned = sources[SOURCE]["version"]
    print(f"pinned={pinned}\nlatest={release['tag_name']}")
    if args.check or pinned == release["tag_name"]:
        return
    sources[SOURCE] = pin(sources[SOURCE], release, ARCHIVE)
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
