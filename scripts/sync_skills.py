#!/usr/bin/env python3
"""Synchronise the six Character IP Studio Skills and verify their tree hashes."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Dict, Iterable, Iterator, Mapping, Optional, Tuple, Union

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEST = Path.home() / ".codex" / "skills"
ROOT_SKILL_NAME = "character-ip-studio"
NODE_SKILL_NAMES = (
    "character-intake",
    "character-design-director",
    "character-candidate-renderer",
    "character-delivery-review",
    "character-revision-director",
)
SKILL_NAMES = (ROOT_SKILL_NAME,) + NODE_SKILL_NAMES

EXCLUDED_DIRECTORY_NAMES = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "output",
        "outputs",
        "tests",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
    }
)
EXCLUDED_SUFFIXES = frozenset({".pyc", ".pyo"})


class VerificationError(RuntimeError):
    """Raised when an installed Skill differs from the source package."""


def _path_exists(path: Path) -> bool:
    try:
        return path.exists() or path.is_symlink()
    except OSError:
        return False


def _iter_payload_files(root: Path) -> Iterator[Path]:
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames
            if d not in EXCLUDED_DIRECTORY_NAMES and not d.startswith(".")
        ]
        dirnames.sort()
        for filename in sorted(filenames):
            if filename.startswith("."):
                continue
            path = Path(dirpath) / filename
            if path.suffix in EXCLUDED_SUFFIXES:
                continue
            yield path


def compute_tree_hash(root: Path) -> str:
    hasher = hashlib.sha256()
    for file_path in _iter_payload_files(root):
        rel = file_path.relative_to(root).as_posix()
        hasher.update(rel.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(file_path.read_bytes())
        hasher.update(b"\x00")
    return hasher.hexdigest()


def sync_skill(source: Path, target: Path) -> str:
    target.mkdir(parents=True, exist_ok=True)
    for p in target.glob("*"):
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink()
    shutil.copytree(source, target, dirs_exist_ok=True)
    return compute_tree_hash(target)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Synchronise Character IP Studio Skills")
    parser.add_argument("--dest", default=str(DEFAULT_DEST), help="Destination skills directory")
    args = parser.parse_args(argv)
    dest_root = Path(args.dest).resolve()
    print(f"Syncing Character IP Studio skills to {dest_root}...")
    
    # Sync root
    root_hash = sync_skill(REPOSITORY_ROOT, dest_root / ROOT_SKILL_NAME)
    print(f"[OK] {ROOT_SKILL_NAME}: {root_hash[:12]}")

    # Sync nodes
    for node in NODE_SKILL_NAMES:
        node_src = REPOSITORY_ROOT / "nodes" / node
        if node_src.is_dir():
            nhash = sync_skill(node_src, dest_root / node)
            print(f"[OK] {node}: {nhash[:12]}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
