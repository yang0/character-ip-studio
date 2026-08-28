#!/usr/bin/env python3
"""Validate Character IP Studio delivery packages."""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Set, Tuple, Union

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STYLE_LIBRARY = ROOT / "references" / "style-library.yaml"
DEFAULT_PERSON_FORM_LIBRARY = (
    ROOT / "nodes" / "character-design-director" / "references" / "person-form-library.yaml"
)
DEFAULT_PERSON_FORM_LIBRARY_COPY = ROOT / "references" / "person-form-library.yaml"
DEFAULT_PROMPT_CATALOG = ROOT / "assets" / "qa" / "library-pilots" / "preview-prompt-catalog.json"
DEFAULT_PG_GALLERY = ROOT / "nodes" / "character-design-director" / "assets" / "person-form-library" / "index.html"
DEFAULT_MS_GALLERY = ROOT / "assets" / "style-library" / "index.html"
DEFAULT_QA_MANIFEST = ROOT / "assets" / "qa" / "library-preview-qa-manifest.md"
EXPECTED_PG_CODES = [f"PG-{index:02d}" for index in range(1, 25)]
EXPECTED_MS_CODES = [f"MS-{index:02d}" for index in range(1, 43)]

STYLE_REQUIRED_FIELDS = {
    "name",
    "summary",
    "preview_asset",
    "applicable_aspect_ratios",
    "medium",
    "line",
    "material",
    "color",
    "lighting",
    "background",
    "forbidden",
    "qa",
}

LOCK_FIELDS = (
    "silhouette",
    "proportion",
    "geometry",
    "face",
    "hair",
    "outfit",
    "line",
    "color",
    "material",
    "composition",
)

V3_CANDIDATE_LABELS = {"A", "B", "C"}
V3_FINAL_PATH = "assets/character-ip/character.png"
V3_LEGACY_MARKERS = ("master", "prototype")


def _non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _required_keys(
    value: Any, keys: Iterable[str], label: str, errors: List[str]
) -> bool:
    if not isinstance(value, Mapping):
        errors.append(f"{label} must be an object")
        return False
    ok = True
    for key in keys:
        if key not in value:
            errors.append(f"{label} missing required field: {key}")
            ok = False
    return ok


def _read_png_dimensions(path: Path) -> Optional[Tuple[int, int]]:
    try:
        data = path.read_bytes()
    except Exception:
        return None
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def load_yaml(path: Path) -> Any:
    import yaml  # type: ignore
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def validate_style_library(path: Path) -> List[str]:
    errors: List[str] = []
    if not path.is_file():
        return [f"style library not found: {path}"]
    try:
        data = load_yaml(path)
    except Exception as exc:
        return [f"style library invalid YAML: {exc}"]
    if not isinstance(data, dict):
        return ["style library must be a mapping"]
    styles = data.get("styles")
    if not isinstance(styles, list) or len(styles) != len(EXPECTED_MS_CODES):
        errors.append(f"style library must contain exactly {len(EXPECTED_MS_CODES)} styles")
        return errors
    seen_ids: Set[str] = set()
    for index, style in enumerate(styles):
        label = f"styles[{index}]"
        if not isinstance(style, dict):
            errors.append(f"{label} must be an object")
            continue
        style_id = style.get("id")
        if not _non_empty_string(style_id) or not re.match(r"^MS-\d{2}$", style_id):
            errors.append(f"{label}.id must match MS-xx")
        elif style_id in seen_ids:
            errors.append(f"{label}.id duplicate: {style_id}")
        else:
            seen_ids.add(style_id)
        for key in STYLE_REQUIRED_FIELDS:
            val = style.get(key)
            if key in {"applicable_aspect_ratios", "forbidden", "qa"}:
                if not isinstance(val, list) or not val:
                    errors.append(f"{label}.{key} must be a non-empty list")
            elif not _non_empty_string(val):
                errors.append(f"{label}.{key} must be a non-empty string")
    return errors


def validate_person_form_library(path: Path) -> List[str]:
    errors: List[str] = []
    if not path.is_file():
        return [f"person form library not found: {path}"]
    try:
        data = load_yaml(path)
    except Exception as exc:
        return [f"person form library invalid YAML: {exc}"]
    if not isinstance(data, dict):
        return ["person form library must be a mapping"]
    preview_contract = data.get("preview_contract")
    if not isinstance(preview_contract, Mapping):
        errors.append("person form library must contain preview_contract")
    else:
        for key in ("human_subject_rule", "diversity_contract"):
            if not _non_empty_string(preview_contract.get(key)):
                errors.append(f"preview_contract.{key} must be a non-empty string")
    forms = data.get("person_forms")
    if not isinstance(forms, list) or len(forms) != len(EXPECTED_PG_CODES):
        errors.append(f"person form library must contain exactly {len(EXPECTED_PG_CODES)} person forms")
        return errors
    seen_ids: Set[str] = set()
    for index, form in enumerate(forms):
        label = f"person_forms[{index}]"
        if not isinstance(form, dict):
            errors.append(f"{label} must be an object")
            continue
        form_id = form.get("id")
        if not _non_empty_string(form_id) or not re.match(r"^PG-\d{2}$", form_id):
            errors.append(f"{label}.id must match PG-xx")
        elif form_id in seen_ids:
            errors.append(f"{label}.id duplicate: {form_id}")
        else:
            seen_ids.add(form_id)
        for key in ("name", "summary", "head_ratio", "archetype_family", "transfer_rule"):
            if not _non_empty_string(form.get(key)):
                errors.append(f"{label}.{key} must be a non-empty string")
        for key in ("exaggeration_targets", "transfer_features", "avoid"):
            val = form.get(key)
            if not isinstance(val, list) or not val:
                errors.append(f"{label}.{key} must be a non-empty list")
    return errors


def _load_json(path: Path, label: str, errors: List[str]) -> Optional[Any]:
    if not path.is_file():
        errors.append(f"{label} not found: {path}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        errors.append(f"{label} invalid JSON: {exc}")
        return None


def _validate_gallery_coverage(path: Path, codes: Iterable[str], label: str, errors: List[str]) -> None:
    if not path.is_file():
        errors.append(f"{label} not found: {path}")
        return
    text = path.read_text(encoding="utf-8")
    missing = [code for code in codes if f"previews/{code}.png" not in text]
    if missing:
        errors.append(f"{label} missing preview cards: {', '.join(missing)}")


def _validate_library_anchor_distribution(
    records: list[Mapping[str, Any]], collection: str, errors: List[str]
) -> None:
    collection_records = [record for record in records if record.get("collection") == collection]
    anchors = [str(record.get("person_anchor_id", "")) for record in collection_records]
    if len(set(anchors)) < 10:
        errors.append(f"{collection} diversity contract needs at least 10 distinct person anchors")
    if any(left == right for left, right in zip(anchors, anchors[1:])):
        errors.append(f"{collection} diversity contract forbids adjacent duplicate anchors")

    required_anchor_sets = ({"anchor-03", "anchor-13"}, {"anchor-07", "anchor-09"})
    for required in required_anchor_sets:
        if not required.issubset(set(anchors)):
            errors.append(
                f"{collection} diversity contract missing required anchor coverage: {', '.join(sorted(required))}"
            )

    descriptions = [str(record.get("person_anchor", "")).casefold() for record in collection_records]
    if not any("nonbinary" in description for description in descriptions):
        errors.append(f"{collection} diversity contract missing nonbinary/gender-neutral presentation")
    if not any("older" in description or "midlife" in description for description in descriptions):
        errors.append(f"{collection} diversity contract missing adult age variation")
    if not any("woman" in description for description in descriptions):
        errors.append(f"{collection} diversity contract missing woman presentation")
    if not any("man" in description for description in descriptions):
        errors.append(f"{collection} diversity contract missing man presentation")


def validate_preview_libraries(
    *,
    style_library_path: Path = DEFAULT_STYLE_LIBRARY,
    person_form_library_path: Path = DEFAULT_PERSON_FORM_LIBRARY,
    person_form_copy_path: Path = DEFAULT_PERSON_FORM_LIBRARY_COPY,
    catalog_path: Path = DEFAULT_PROMPT_CATALOG,
    pg_gallery_path: Path = DEFAULT_PG_GALLERY,
    ms_gallery_path: Path = DEFAULT_MS_GALLERY,
    qa_manifest_path: Path = DEFAULT_QA_MANIFEST,
) -> List[str]:
    """Validate production preview assets, catalog coverage, galleries and diversity."""

    errors: List[str] = []
    pg_errors = validate_person_form_library(person_form_library_path)
    ms_errors = validate_style_library(style_library_path)
    errors.extend(pg_errors)
    errors.extend(ms_errors)

    try:
        person_data = load_yaml(person_form_library_path)
    except Exception:
        person_data = None
    try:
        style_data = load_yaml(style_library_path)
    except Exception:
        style_data = None

    person_forms = person_data.get("person_forms") if isinstance(person_data, Mapping) else None
    styles = style_data.get("styles") if isinstance(style_data, Mapping) else None
    actual_pg_codes = [item.get("id") for item in person_forms or [] if isinstance(item, Mapping)]
    actual_ms_codes = [item.get("id") for item in styles or [] if isinstance(item, Mapping)]
    if actual_pg_codes != EXPECTED_PG_CODES:
        errors.append("person form IDs must be ordered exactly as PG-01..PG-24")
    if actual_ms_codes != EXPECTED_MS_CODES:
        errors.append("style IDs must be ordered exactly as MS-01..MS-42")

    if person_form_copy_path.is_file() and person_form_library_path.is_file():
        if person_form_copy_path.read_bytes() != person_form_library_path.read_bytes():
            errors.append("the two person-form-library.yaml copies must remain identical")
    else:
        errors.append(f"person form library copy not found: {person_form_copy_path}")

    records = _load_json(catalog_path, "preview prompt catalog", errors)
    if isinstance(records, list):
        expected_codes = EXPECTED_PG_CODES + EXPECTED_MS_CODES
        actual_codes = [item.get("code") for item in records if isinstance(item, Mapping)]
        if actual_codes != expected_codes:
            errors.append("preview prompt catalog codes must be ordered exactly as PG-01..PG-24, MS-01..MS-42")
        if len(records) != len(expected_codes):
            errors.append(f"preview prompt catalog must contain exactly {len(expected_codes)} records")
        for index, record in enumerate(records):
            if not isinstance(record, Mapping):
                errors.append(f"preview prompt catalog record {index} must be an object")
                continue
            for field in ("code", "collection", "person_anchor_id", "person_anchor", "prompt"):
                if not _non_empty_string(record.get(field)):
                    errors.append(f"preview prompt catalog record {index}.{field} must be non-empty")
            prompt = str(record.get("prompt", ""))
            if "strict straight-on front view" not in prompt:
                errors.append(f"preview prompt catalog record {index} must require strict front view")
            if "square 1:1" not in prompt:
                errors.append(f"preview prompt catalog record {index} must require square 1:1 output")
        for collection in ("PG", "MS"):
            _validate_library_anchor_distribution(records, collection, errors)

        # Keep the checked-in catalog byte-for-byte equivalent at the data level to
        # the source builder; this prevents a generic or stale prompt substitution.
        try:
            import sys as _sys
            if str(ROOT) not in _sys.path:
                _sys.path.insert(0, str(ROOT))
            from scripts.build_library_preview_prompts import build_catalog

            if records != build_catalog():
                errors.append("preview prompt catalog does not exactly match the current source builder")
        except Exception as exc:
            errors.append(f"could not compare preview prompt catalog with source builder: {exc}")

    for collection, items, codes in (
        ("PG", person_forms, EXPECTED_PG_CODES),
        ("MS", styles, EXPECTED_MS_CODES),
    ):
        for item in items or []:
            if not isinstance(item, Mapping):
                continue
            code = item.get("id")
            asset_value = item.get("preview_asset")
            if not isinstance(code, str) or not isinstance(asset_value, str):
                continue
            asset_path = ROOT / asset_value
            if code in codes:
                dims = _read_png_dimensions(asset_path)
                if dims is None:
                    errors.append(f"{collection} preview is missing or invalid PNG: {asset_path}")
                elif dims[0] != dims[1]:
                    errors.append(f"{collection} preview {code} must be square, got {dims[0]}x{dims[1]}")
                expected_asset = f"assets/style-library/previews/{code}.png" if collection == "MS" else f"nodes/character-design-director/assets/person-form-library/previews/{code}.png"
                if asset_value.replace("\\", "/") != expected_asset:
                    errors.append(f"{collection} preview {code} must use production path {expected_asset}")

    _validate_gallery_coverage(pg_gallery_path, EXPECTED_PG_CODES, "PG gallery", errors)
    _validate_gallery_coverage(ms_gallery_path, EXPECTED_MS_CODES, "MS gallery", errors)
    if ms_gallery_path.is_file():
        gallery_text = ms_gallery_path.read_text(encoding="utf-8")
        if ".yaml" in gallery_text.casefold():
            errors.append("MS gallery must not link to YAML delivery files")
    if pg_gallery_path.is_file():
        gallery_text = pg_gallery_path.read_text(encoding="utf-8")
        if ".yaml" in gallery_text.casefold():
            errors.append("PG gallery must not link to YAML delivery files")

    if not qa_manifest_path.is_file():
        errors.append(f"QA manifest not found: {qa_manifest_path}")
    else:
        manifest_text = qa_manifest_path.read_text(encoding="utf-8")
        for code in EXPECTED_PG_CODES + EXPECTED_MS_CODES:
            if code not in manifest_text:
                errors.append(f"QA manifest missing {code}")
        if "1254x1254" not in manifest_text:
            errors.append("QA manifest must record the verified square dimensions")

    return errors


def validate_candidate_image(
    path: Path, label: str, errors: List[str], *, require_1x1: bool = False
) -> bool:
    if not path.is_file():
        errors.append(f"candidate image not found: {path}")
        return False
    dims = _read_png_dimensions(path)
    if dims is None:
        errors.append(f"candidate image not a valid PNG: {path}")
        return False
    w, h = dims
    if require_1x1 and w != h:
        errors.append(f"candidate image {label} must be 1:1 square, got {w}x{h}")
        return False
    return True


def validate_package(
    package_dir: Union[str, Path],
    *,
    style_library_path: Optional[Path] = None,
    person_form_library_path: Optional[Path] = None,
    strict_images: bool = False,
) -> Dict[str, Any]:
    pkg = Path(package_dir).resolve()
    errors: List[str] = []
    warnings: List[str] = []

    if not pkg.is_dir():
        return {"valid": False, "errors": [f"directory not found: {pkg}"], "warnings": []}

    manifest_path = pkg / "manifest.json"
    if not manifest_path.is_file():
        return {"valid": False, "errors": [f"manifest.json missing in {pkg}"], "warnings": []}

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"valid": False, "errors": [f"manifest.json invalid JSON: {exc}"], "warnings": []}

    version = manifest.get("schema_version")
    if version != "3.0":
        errors.append(f"expected schema_version '3.0', got '{version}'")

    # Check candidates
    candidates = manifest.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != 3:
        errors.append("manifest.candidates must contain exactly 3 records (A, B, C)")
    else:
        seen = set()
        for cand in candidates:
            if not isinstance(cand, dict):
                errors.append("candidate record must be an object")
                continue
            lbl = cand.get("label")
            if lbl not in V3_CANDIDATE_LABELS:
                errors.append(f"candidate label must be one of A/B/C, got '{lbl}'")
            elif lbl in seen:
                errors.append(f"duplicate candidate label: '{lbl}'")
            else:
                seen.add(lbl)
            
            c_path = cand.get("path")
            if _non_empty_string(c_path):
                img_file = pkg / c_path
                if img_file.is_file():
                    validate_candidate_image(img_file, lbl, errors)
                elif strict_images:
                    errors.append(f"candidate image missing: {img_file}")

    return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Character IP Studio packages and libraries")
    parser.add_argument("package_dir", nargs="?", default=".", help="Package directory to validate")
    parser.add_argument("--check-libraries", action="store_true", help="Validate YAML libraries")
    parser.add_argument("--strict", action="store_true", help="Strict image check")
    args = parser.parse_args(argv)

    all_errors: List[str] = []
    if args.check_libraries or not Path(args.package_dir).joinpath("manifest.json").is_file():
        print("Validating libraries...")
        pg_errs = validate_person_form_library(DEFAULT_PERSON_FORM_LIBRARY)
        ms_errs = validate_style_library(DEFAULT_STYLE_LIBRARY)
        preview_errs = validate_preview_libraries()
        all_errors.extend(preview_errs)
        if pg_errs:
            print("Person Form Library errors:", pg_errs)
        else:
            print("[OK] Person Form Library (PG-01 ~ PG-24) valid.")
        if ms_errs:
            print("Style Library errors:", ms_errs)
        else:
            print("[OK] Style Library (MS-01 ~ MS-42) valid.")
        if preview_errs:
            print("Preview library errors:", preview_errs)
        else:
            print("[OK] Preview assets, galleries, catalog, diversity and QA manifest valid.")

    if Path(args.package_dir).joinpath("manifest.json").is_file():
        print(f"Validating package at {args.package_dir}...")
        res = validate_package(args.package_dir, strict_images=args.strict)
        all_errors.extend(res["errors"])
        if res["valid"]:
            print("[OK] Package manifest and candidate structure valid.")
        else:
            print("Package errors:", res["errors"])

    return 1 if all_errors else 0


if __name__ == "__main__":
    import re
    sys.exit(main())
