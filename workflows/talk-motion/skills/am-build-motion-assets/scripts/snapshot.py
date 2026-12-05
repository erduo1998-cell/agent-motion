"""Lock an explicit group of shot assets and verify the exact bytes later."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


def file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def asset_path(root, name):
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise ValueError("Use a portable relative asset path.")
    if any(part in {"", ".", ".."} for part in name.split("/")):
        raise ValueError(f"Invalid path: {name}")
    item = root
    for part in name.split("/"):
        item = item / part
        if item.is_symlink():
            raise ValueError(f"Package the actual file, not a symbolic link: {name}")
    if not item.is_file():
        raise ValueError(f"Missing asset: {name}")
    return item


def lock(root, output, names):
    if len(set(names)) != len(names):
        raise ValueError("Duplicate asset path.")
    files = {}
    for name in sorted(names):
        path = asset_path(root, name)
        if path == output.resolve():
            raise ValueError("Save the lock separately from the selected assets.")
        files[name] = file_digest(path)
    data = {"format": "agent-motion-assets-1", "sha256": files}
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=output.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            stream.close()
            os.link(temp, output)
        finally:
            temp.unlink(missing_ok=True)
    return len(files)


def verify(root, manifest):
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("format") != "agent-motion-assets-1":
        raise ValueError("Unrecognized asset lock.")
    files = data.get("sha256")
    if not isinstance(files, dict) or not files:
        raise ValueError("Expected a nonempty asset lock.")
    for name, expected in files.items():
        if file_digest(asset_path(root, name)) != expected:
            raise ValueError(f"Asset changed: {name}")
    return len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("lock", "verify"):
        sub = commands.add_parser(command)
        sub.add_argument("--root", type=Path, required=True)
        sub.add_argument("--lock", type=Path, required=True)
        if command == "lock":
            sub.add_argument("files", nargs="+")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Asset root must be a directory.")
    if args.command == "lock":
        count = lock(root, args.lock, args.files)
    else:
        count = verify(root, args.lock)
    print(f"{args.command}: {count} assets")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
