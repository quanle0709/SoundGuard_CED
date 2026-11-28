"""Versioned mobile wrapper; legacy JSON remains byte-structure round-trippable."""
from __future__ import annotations
import copy
import json
import os
import re
from pathlib import Path
from personalization.profile_validator import validate_profile, UNIVERSAL_MIN_PRIORITY
from personalization.sound_labels import canonicalize_label


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value):
        raise ValueError("invalid_id")
    return value


def validate(payload, owner):
    if not isinstance(payload, dict) or set(payload) - {"schema_version", "profile_id", "owner", "revision", "context", "legacy", "context_priorities", "familiar_sounds", "familiar_voices"}:
        raise ValueError("profile_fields")
    p = copy.deepcopy(payload)
    if type(p.get("schema_version")) is not int or p.get("schema_version") != 1 or p.get("owner") != owner:
        raise ValueError("profile_schema_owner")
    identifier(p["profile_id"])
    if type(p.get("revision")) is not int or p["revision"] < 0:
        raise ValueError("profile_revision")
    if p.get("context") not in ("neutral", "indoor", "outdoor"):
        raise ValueError("profile_context")
    # Keep original legacy structure; safety floors are applied at runtime.
    validate_profile(p["legacy"])
    overrides = p.setdefault("context_priorities", {})
    if not isinstance(overrides, dict):
        raise ValueError("overrides")
    for context, values in overrides.items():
        if context not in ("neutral", "indoor", "outdoor") or not isinstance(values, dict):
            raise ValueError("override_context")
        canonical_seen = set()
        for label, priority in values.items():
            canonical = canonicalize_label(label)
            if not canonical or canonical in canonical_seen or type(priority) is not int or not 1 <= priority <= 5:
                raise ValueError("override_priority")
            if priority < UNIVERSAL_MIN_PRIORITY.get(canonical, 1):
                raise ValueError("universal_critical_floor")
            canonical_seen.add(canonical)
    for field in ("familiar_sounds", "familiar_voices"):
        if type(p.setdefault(field, False)) is not bool:
            raise ValueError("feature_flag")
    return p


def migrate(legacy, owner="demo", profile_id="default"):
    return validate({"schema_version": 1, "owner": owner, "profile_id": profile_id,
                     "revision": 0, "context": "neutral", "legacy": copy.deepcopy(legacy),
                     "context_priorities": {}}, owner)


class MobilePriority:
    def __init__(self, profile):
        self.profile = profile

    def get_priority(self, label, context="neutral"):
        canonical = canonicalize_label(label)
        if not canonical:
            return None
        overrides = {canonicalize_label(k): v for k, v in self.profile["context_priorities"].get(context, {}).items()}
        base = validate_profile(self.profile["legacy"]).priority_profile
        value = overrides.get(canonical, base.get(canonical))
        return max(value or 1, UNIVERSAL_MIN_PRIORITY[canonical]) if canonical in UNIVERSAL_MIN_PRIORITY else value


class Profiles:
    def __init__(self, root: Path):
        self.root = root

    def path(self, owner, profile_id):
        return self.root / identifier(owner) / (identifier(profile_id) + ".json")

    def get(self, owner, profile_id):
        path = self.path(owner, profile_id)
        if path.exists():
            return validate(json.loads(path.read_text("utf-8")), owner)
        source = Path(__file__).resolve().parents[2] / "personalization/default_profile.json"
        return migrate(json.loads(source.read_text("utf-8")), owner, profile_id)

    def apply(self, owner, profile_id, payload, expected_revision):
        current = self.get(owner, profile_id)
        if current["revision"] != expected_revision:
            raise ValueError("revision_conflict")
        updated = validate(payload, owner)
        if updated["profile_id"] != profile_id or updated["revision"] != expected_revision:
            raise ValueError("profile_identity_revision")
        updated["revision"] += 1
        self.write(owner,profile_id,updated)
        return updated

    def write(self,owner,profile_id,updated):
        path = self.path(owner, profile_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as stream:
            json.dump(updated, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
