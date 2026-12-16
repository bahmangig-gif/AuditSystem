"""Validated read-only loader and snapshot helper for the revenue audit library."""
from __future__ import annotations
import copy
import json
from pathlib import Path
from typing import Any

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "library" / "revenue_sales_receivables.json"


def load_catalog(path: str | Path | None = None) -> dict[str, Any]:
    source = Path(path) if path else CATALOG_PATH
    with source.open("r", encoding="utf-8") as handle:
        catalog = json.load(handle)
    validate_catalog(catalog)
    return catalog


def validate_catalog(catalog: dict[str, Any]) -> None:
    if catalog.get("package_id") != "PKG-FIN-SALES-001":
        raise ValueError("Unexpected audit library package identifier")
    for key in ("processes", "risks", "controls", "procedures", "checklists"):
        values = catalog.get(key)
        if not isinstance(values, list):
            raise ValueError(f"Catalog field {key!r} must be a list")
        ids = [item.get("id") for item in values]
        if any(not item_id for item_id in ids) or len(ids) != len(set(ids)):
            raise ValueError(f"Missing or duplicate identifiers in {key}")
    for checklist in catalog["checklists"]:
        questions = checklist.get("questions", [])
        if checklist.get("question_count") != len(questions):
            raise ValueError(f"Question count mismatch in {checklist.get('id')}")
        ids = [item.get("id") for item in questions]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate question identifier in {checklist.get('id')}")
    risk_ids = {item["id"] for item in catalog["risks"]}
    control_ids = {item["id"] for item in catalog["controls"]}
    for link in catalog.get("risk_control_links", []):
        if link["risk_id"] not in risk_ids or not set(link["control_ids"]).issubset(control_ids):
            raise ValueError("Risk/control mapping references an unknown identifier")


class RevenueSalesLibraryService:
    """Application-facing facade for the shared revenue audit catalog."""

    def load(self) -> dict[str, Any]:
        return load_catalog()

    def get_checklists(self) -> list[dict[str, Any]]:
        return load_catalog()["checklists"]

    def get_risks(self, include_retired: bool = False) -> list[dict[str, Any]]:
        items = load_catalog()["risks"]
        return items if include_retired else [item for item in items if item.get("status") == "ACTIVE"]

    def get_controls(self, include_retired: bool = False) -> list[dict[str, Any]]:
        items = load_catalog()["controls"]
        return items if include_retired else [item for item in items if item.get("status") == "ACTIVE"]


def build_engagement_snapshot(catalog: dict[str, Any], selected_ids: dict[str, list[str]]) -> dict[str, Any]:
    """Create a detached content snapshot; persistence/hash remain repository duties."""
    validate_catalog(catalog)
    snapshot = copy.deepcopy(catalog)
    for collection, selected in selected_ids.items():
        if collection not in {"processes", "risks", "controls", "procedures", "checklists"}:
            raise ValueError(f"Unsupported snapshot collection: {collection}")
        allowed = {item["id"] for item in snapshot[collection]}
        unknown = set(selected) - allowed
        if unknown:
            raise ValueError(f"Unknown {collection} identifiers: {sorted(unknown)}")
        chosen = set(selected)
        snapshot[collection] = [item for item in snapshot[collection] if item["id"] in chosen]
    snapshot["snapshot_kind"] = "ENGAGEMENT_CONTENT_SNAPSHOT"
    snapshot["library_package_version"] = catalog.get("version")
    return snapshot
