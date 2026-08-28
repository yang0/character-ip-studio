#!/usr/bin/env python3
"""Create a non-overwriting Character IP Studio schema-3.0 package."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Union

CHARACTER_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _candidate_records() -> list[Dict[str, Any]]:
    tiers = {"A": "气场觉醒", "B": "平行宇宙", "C": "潮玩先锋"}
    return [{
        "label": label, "tier": tiers[label], "path": f"candidates/{label}.png",
        "status": "pending", "person_form_id": None,
        "person_form_source": "art_director_custom", "render_style_id": None,
        "render_style_source": "art_director_custom", "score_total": None,
        "complete_full_body": False, "single_subject": False, "no_props": False,
        "no_text": False, "safety_margin": False, "human_anatomy_coherent": False,
        "fingers_count_correct": False, "eyes_gaze_symmetrical": False,
    } for label in ("A", "B", "C")]


def build_manifest(character_id: str, timestamp: str) -> Dict[str, Any]:
    return {
        "schema_version": "3.0", "package_id": character_id, "status": "draft",
        "created_at": timestamp, "updated_at": timestamp,
        "input_mode": "context_text",
        "brief": {
            "character_persona": "", "project_context": "", "audience": "", "personality": "",
            "design_goal": "", "requested_exaggeration": [], "must_keep": [], "must_avoid": [],
            "identity_lock": {
                "face_topology": "", "hair_silhouette": "", "signature_outfit": "",
                "body_demeanor": "", "palette": [],
            }
        },
        "character": {
            "name": "", "concept": "", "gender_expression": "", "profession": "",
            "defining_feature": "", "base_colors": [], "background_color": "", "pose": "",
        },
        "director": {
            "mode": "automatic_character_director", "status": "not_started",
            "design_spec_path": "design/design-spec.json",
            "reference_locks_path": "design/reference-locks.json",
            "playbook_path": "nodes/character-design-director/references/character-design-playbook.yaml",
            "overrides": {"person_form_id": None, "render_style_id": None},
        },
        "candidates": _candidate_records(),
        "revision": {
            "status": "not_started", "strategy": "holistic_character_redesign",
            "active_candidate_label": None, "iteration": 0,
            "user_feedback": "", "preserved_locks": [], "superseded_decisions": [],
        },
        "final_delivery": {
            "status": "not_finalized", "approved_candidate_label": None,
            "target_delivery_path": "assets/character-ip/character.png",
            "delivered_at": None, "qa_signoff": False,
        },
    }


def create_package(
    target_dir: Union[str, Path], character_id: str, *, overwrite: bool = False
) -> Path:
    if not CHARACTER_ID_RE.match(character_id):
        raise ValueError(
            f"invalid character_id '{character_id}': must match ^[a-z0-9][a-z0-9-]{{0,62}}$"
        )
    pkg = Path(target_dir).resolve() / character_id
    if pkg.exists() and not overwrite:
        raise FileExistsError(f"directory already exists: {pkg}")

    (pkg / "candidates").mkdir(parents=True, exist_ok=True)
    (pkg / "design").mkdir(parents=True, exist_ok=True)

    timestamp = utc_now()
    write_json(pkg / "manifest.json", build_manifest(character_id, timestamp))
    write_json(
        pkg / "design" / "design-spec.json",
        {"schema_version": "2.0", "status": "draft", "identity_lock": {}, "directions": []},
    )
    write_json(
        pkg / "design" / "reference-locks.json",
        {"schema_version": "1.0", "user_locks": {}, "resolved_locks": {}, "provenance": {}},
    )
    return pkg


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Create a Character IP Studio schema-3.0 package")
    parser.add_argument("character_id", help="Slug identifier for the character package")
    parser.add_argument(
        "--target-dir", default=".", help="Target directory where the package directory is created"
    )
    parser.add_argument("--overwrite", action="store_true", help="Overwrite if directory exists")
    args = parser.parse_args(argv)
    try:
        pkg = create_package(args.target_dir, args.character_id, overwrite=args.overwrite)
        print(f"Created Character IP package at: {pkg}")
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
