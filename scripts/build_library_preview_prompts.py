#!/usr/bin/env python3
"""Build the exact prompt catalog for PG/MS library preview generation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
PG_LIBRARY = ROOT / "nodes" / "character-design-director" / "references" / "person-form-library.yaml"
MS_LIBRARY = ROOT / "references" / "style-library.yaml"
DEFAULT_OUTPUT = ROOT / "assets" / "qa" / "library-pilots" / "preview-prompt-catalog.json"
EXPECTED_PG_CODES = [f"PG-{index:02d}" for index in range(1, 25)]
EXPECTED_MS_CODES = [f"MS-{index:02d}" for index in range(1, 43)]


# Each anchor is an original, adult-coded generic person. The catalog rotates them
# across both collections; no trait is mapped to a particular form or medium.
ANCHORS = [
    {"id": "anchor-01", "description": "a petite Black woman with warm deep-brown skin and short coily double-puff hair"},
    {"id": "anchor-02", "description": "a tall South Asian man with medium-brown skin, swept-back wavy hair and a short beard"},
    {"id": "anchor-03", "description": "an East Asian nonbinary adult with a blunt dark bob and an understated graphic face"},
    {"id": "anchor-04", "description": "a freckled white woman with auburn side-braided hair and round cheeks"},
    {"id": "anchor-05", "description": "a tall Black woman in midlife with silver locs, oval glasses and a calm expression"},
    {"id": "anchor-06", "description": "a stocky Latino older man with salt-and-pepper curls, a moustache and a warm smile"},
    {"id": "anchor-07", "description": "a Southeast Asian man with a shaved head, a compact lower-leg prosthesis and a relaxed upright stance"},
    {"id": "anchor-08", "description": "a Middle Eastern woman with a patterned headscarf, expressive eyebrows and a composed expression"},
    {"id": "anchor-09", "description": "a mixed-race nonbinary older adult with a salt-and-pepper afro and discreet hearing aids"},
    {"id": "anchor-10", "description": "a pale-skinned man with long wavy hair, a full beard and a round body"},
    {"id": "anchor-11", "description": "a Latina woman with a close buzz cut, a muscular build and clear rectangular glasses"},
    {"id": "anchor-12", "description": "an East Asian older woman with a short silver crop, soft features and a compact build"},
    {"id": "anchor-13", "description": "a Black nonbinary adult with an undercut, a curvy build and a small birthmark by one eye"},
    {"id": "anchor-14", "description": "a South Asian woman with long wavy hair, a broad smile and a sturdy athletic stance"},
]


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def anchor_for(index: int, *, offset: int) -> dict[str, str]:
    return ANCHORS[(index * 5 + offset) % len(ANCHORS)]


def pg_prompt(form: dict[str, Any], anchor: dict[str, str]) -> str:
    return "\n".join([
        "Use case: stylized-concept",
        f"Asset type: {form['id']} person-form library preview",
        "Primary request: Create one original, adult-coded HUMAN character for a transferable person-form library.",
        f"Person anchor: {anchor['description']}. This is an invented reference person, never a real portrait.",
        f"Form to demonstrate: {form['name']} — {form['summary']}",
        f"Required head-to-body proportion: {form['head_ratio']}",
        f"Body and silhouette transfer features: {'; '.join(form['transfer_features'])}",
        f"Exaggeration targets: {'; '.join(form['exaggeration_targets'])}",
        "Style/medium: restrained neutral grayscale structural character illustration with light graphite texture; no colorful rendering-media style, no glossy product render, no photo realism.",
        "Composition: exactly one complete character, strict straight-on front view, face torso arms legs and feet all facing forward, centered in a square 1:1 frame with generous margins.",
        "Human integrity: natural clean attachment of neck, shoulders, elbows, hips, knees and ankles; exactly five distinct fingers on each visible hand; feet fully shown and grounded.",
        "Diversity rule: preserve the anchor's visible traits without turning culture, disability, body type, age, or gender expression into a costume, joke, role, or superpower.",
        "Avoid: animal or fantasy species, faceless mannequin, realistic portrait, scenery, props, text, logo, watermark, second person, cropped limbs, side or 3/4 view.",
    ])


def ms_prompt(style: dict[str, Any], anchor: dict[str, str]) -> str:
    return "\n".join([
        "Use case: stylized-concept",
        f"Asset type: {style['id']} rendering-media library preview",
        "Primary request: Create one original, adult-coded HUMAN character to demonstrate this rendering medium only.",
        f"Person anchor: {anchor['description']}. This is an invented reference person, never a real portrait.",
        "Baseline character grammar: an expressive complete full-body figure wearing simple contemporary clothes appropriate to the anchor; preserve the anchor's hair, face, body, and accessibility traits while the medium changes.",
        f"Medium: {style['medium']}",
        f"Line treatment: {style['line']}",
        f"Material and texture: {style['material']}",
        f"Color: {style['color']}",
        f"Lighting: {style['lighting']}",
        f"Background: {style['background']}",
        f"Avoid specifically: {'; '.join(style['forbidden'])}",
        "Composition: exactly one complete character, strict straight-on front view, face torso arms legs and feet facing forward, centered in a square 1:1 frame with generous margins.",
        "Human integrity: exactly five distinct fingers on each visible hand; plausible joints; complete head and shoes; clean single-subject silhouette.",
        "Diversity rule: do not turn ethnicity, disability, body type, age, culture, or gender expression into a visual cliché; do not assign a personality or role because of those traits.",
        "Global avoid: photo-realistic portraiture unless the named medium explicitly needs 3D material, any existing character likeness, animal or fantasy species, text, logo, watermark, second subject, scenery, disconnected props, side or 3/4 view.",
    ])


def validate_catalog(records: Any) -> list[str]:
    """Validate the catalog shape and the approved PG/MS coverage contract."""

    errors: list[str] = []
    if not isinstance(records, list):
        return ["prompt catalog must be a JSON array"]

    expected_codes = EXPECTED_PG_CODES + EXPECTED_MS_CODES
    if len(records) != len(expected_codes):
        errors.append(
            f"prompt catalog must contain {len(expected_codes)} records, got {len(records)}"
        )

    actual_codes: list[str] = []
    for index, record in enumerate(records):
        label = f"records[{index}]"
        if not isinstance(record, dict):
            errors.append(f"{label} must be an object")
            continue
        code = record.get("code")
        collection = record.get("collection")
        if not isinstance(code, str) or not code:
            errors.append(f"{label}.code must be a non-empty string")
        else:
            actual_codes.append(code)
        if collection not in {"PG", "MS"}:
            errors.append(f"{label}.collection must be PG or MS")
        elif isinstance(code, str) and not code.startswith(f"{collection}-"):
            errors.append(f"{label}.collection does not match code {code}")
        for field in ("person_anchor_id", "person_anchor", "prompt"):
            value = record.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{label}.{field} must be a non-empty string")
        if isinstance(record.get("person_anchor_id"), str) and not record["person_anchor_id"].startswith("anchor-"):
            errors.append(f"{label}.person_anchor_id must use the anchor-* form")

    if actual_codes != expected_codes:
        errors.append(
            "prompt catalog codes must be ordered exactly as PG-01..PG-24, MS-01..MS-42"
        )
    return errors


def build_catalog() -> list[dict[str, str]]:
    pg_data = load_yaml(PG_LIBRARY)
    ms_data = load_yaml(MS_LIBRARY)
    records: list[dict[str, str]] = []
    for index, form in enumerate(pg_data["person_forms"]):
        anchor = anchor_for(index, offset=1)
        records.append({
            "code": form["id"],
            "collection": "PG",
            "person_anchor_id": anchor["id"],
            "person_anchor": anchor["description"],
            "prompt": pg_prompt(form, anchor),
        })
    for index, style in enumerate(ms_data["styles"]):
        anchor = anchor_for(index, offset=8)
        records.append({
            "code": style["id"],
            "collection": "MS",
            "person_anchor_id": anchor["id"],
            "person_anchor": anchor["description"],
            "prompt": ms_prompt(style, anchor),
        })
    return records


def load_catalog(path: Path) -> list[dict[str, str]]:
    """Load an existing catalog without changing it."""

    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"prompt catalog invalid JSON: {exc}") from exc
    errors = validate_catalog(value)
    if errors:
        raise ValueError("; ".join(errors))
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description="Build PG/MS preview prompt catalog")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate an existing catalog and confirm it exactly matches the current source",
    )
    args = parser.parse_args()
    records = build_catalog()
    build_errors = validate_catalog(records)
    if build_errors:
        for error in build_errors:
            print(f"[ERROR] {error}")
        return 1

    if args.check:
        try:
            approved = load_catalog(args.output)
        except ValueError as exc:
            print(f"[ERROR] {exc}")
            return 1
        if approved != records:
            print("[ERROR] Existing catalog does not exactly match the current source prompts")
            return 1
        pg_count = sum(item["collection"] == "PG" for item in records)
        ms_count = sum(item["collection"] == "MS" for item in records)
        print(f"[OK] Catalog matches source: {pg_count} PG, {ms_count} MS -> {args.output}")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pg_count = sum(item["collection"] == "PG" for item in records)
    ms_count = sum(item["collection"] == "MS" for item in records)
    print(f"Wrote {len(records)} prompts: {pg_count} PG, {ms_count} MS -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
