"""Prospective calibration audit for HearVis Familiar Sounds.

This staged evaluator first diagnoses the already-observed UrbanSound8K result,
then seals new source-disjoint manifests, and only then permits candidate scoring.
Raw datasets, embeddings, profiles, and generated reports stay in ignored paths.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from personalization.recognition import (
    EmbeddingClient,
    RecognitionError,
    build_centroid,
    l2_normalize,
    open_set_match,
    validate_audio_bytes,
)
from tools.evaluate_personalized_recognition_dataset import (
    TimedEmbedder,
    classification_metrics,
    distribution,
    repo_path,
    snapshot_real_user_data,
    write_csv,
    write_json,
)
from tools.evaluate_personalized_recognition_domain_shift import (
    ALL_NEGATIVES,
    TARGETS,
    URBANSOUND8K_MD5,
    _apply_policy,
    _prototype,
    measure_background_preload,
    tracker_metrics,
    load_urbansound8k,
)


OLD_RUN = ROOT / "benchmark_results" / "personalized_recognition_domain_shift" / "20260914T202306+0700"
URBAN_ROOT = (
    ROOT / "benchmark_data" / "external" / "personalized_recognition_domain_shift"
    / "urbansound8k" / "UrbanSound8K"
)
WORKER_PYTHON = (
    ROOT / "benchmark_data" / "external" / "personalized_recognition_venv"
    / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
)
SEAL_SEED = 20260915
DEVELOPMENT_UNKNOWN_COUNTS = {
    "air_conditioner": 7,
    "children_playing": 8,
    "drilling": 7,
    "engine_idling": 7,
    "gun_shot": 7,
    "jackhammer": 7,
    "street_music": 7,
}
PROSPECTIVE_UNKNOWN_COUNTS = {
    "air_conditioner": 12,
    "children_playing": 16,
    "drilling": 16,
    "engine_idling": 16,
    "gun_shot": 16,
    "jackhammer": 12,
    "street_music": 16,
}


def _read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def _stats(values) -> dict:
    values = [float(value) for value in values]
    return distribution(values)


def _pearson(left: list[float], right: list[float]) -> float | None:
    if len(left) < 2 or np.std(left) == 0 or np.std(right) == 0:
        return None
    return float(np.corrcoef(left, right)[0, 1])


def diagnose_existing(output: Path, python_path: Path = WORKER_PYTHON) -> dict:
    manifest_rows = _read_csv(OLD_RUN / "sound_split_manifest.csv")
    predictions = _read_csv(OLD_RUN / "sound_frozen_predictions.csv")
    metrics = json.loads((OLD_RUN / "sound_metrics.json").read_text(encoding="utf-8"))
    by_path = {row["path"]: row for row in manifest_rows}

    observed_rows = []
    for prediction in predictions:
        source = by_path[prediction["path"]]
        raw = (ROOT / prediction["path"]).read_bytes()
        _, sample_rate, quality = validate_audio_bytes(raw, "sound")
        observed_rows.append({
            **prediction,
            "score": float(prediction["score"]),
            "runner_up_score": float(prediction["runner_up_score"]),
            "runner_up_margin": float(prediction["runner_up_margin"]),
            "threshold": float(prediction["threshold"]),
            "margin_required": float(prediction["margin_required"]),
            "fold": int(source["fold"]),
            "fs_id": source["fs_id"],
            "salience": int(source["salience"]),
            "duration_seconds": quality["duration_seconds"],
            "sample_rate_hz": sample_rate,
            "rms": quality["rms"],
            "clipping_ratio": quality["clipping_ratio"],
        })

    enrollment = [row for row in manifest_rows if row["split"] == "enrollment"]
    client = EmbeddingClient(python_path)
    tracker = TimedEmbedder(client)
    vectors = {}
    try:
        for row in enrollment:
            tracker.stage = "diagnosis_enrollment"
            vector, _ = tracker.embed("sound", ROOT / row["path"])
            vectors[row["path"]] = l2_normalize(vector)
    finally:
        client.close()

    profile_ids = metrics["production_profile_build"]["profile_ids"]
    profile_root = (
        ROOT / "benchmark_data" / "external" / "personalized_recognition_domain_shift_runs"
        / "20260914T202306+0700" / "profiles" / "familiar_sounds" / "profiles"
    )
    enrollment_consistency = {}
    for label in sorted(profile_ids):
        rows = [row for row in enrollment if row["expected_label"] == label]
        matrix = np.stack([vectors[row["path"]] for row in rows])
        pairwise = matrix @ matrix.T
        off_diagonal = pairwise[np.triu_indices(len(rows), 1)]
        centroid = build_centroid(list(matrix))
        centroid_scores = matrix @ centroid
        stored = l2_normalize(np.load(profile_root / profile_ids[label] / "prototype.npy"))
        enrollment_consistency[label] = {
            "sample_count": len(rows),
            "distinct_fs_ids": len({row["fs_id"] for row in rows}),
            "files": [row["file"] for row in rows],
            "pairwise_cosine": _stats(off_diagonal),
            "sample_to_centroid_cosine": _stats(centroid_scores),
            "rebuilt_to_stored_prototype_cosine": float(centroid @ stored),
        }

    known = [row for row in observed_rows if row["expected_label"] != "UNKNOWN"]
    unknown = [row for row in observed_rows if row["expected_label"] == "UNKNOWN"]

    def aggregate(rows: list[dict]) -> dict:
        return {
            "count": len(rows),
            "top1_correct": sum(
                row["top1_label"] == row["expected_label"] for row in rows
            ),
            "score_pass": sum(row["score"] >= row["threshold"] for row in rows),
            "margin_pass": sum(
                row["runner_up_margin"] >= row["margin_required"] for row in rows
            ),
            "accepted": sum(row["accepted"] == "True" for row in rows),
            "score": _stats(row["score"] for row in rows),
            "runner_up_score": _stats(row["runner_up_score"] for row in rows),
            "margin": _stats(row["runner_up_margin"] for row in rows),
            "reasons": dict(Counter(row["reason"] for row in rows)),
        }

    per_profile = {
        label: aggregate([row for row in known if row["expected_label"] == label])
        for label in sorted({row["expected_label"] for row in known})
    }
    numeric = {
        "duration_seconds": [row["duration_seconds"] for row in known],
        "sample_rate_hz": [row["sample_rate_hz"] for row in known],
        "rms": [row["rms"] for row in known],
        "clipping_ratio": [row["clipping_ratio"] for row in known],
    }
    correlations = {
        key: _pearson(values, [row["runner_up_margin"] for row in known])
        for key, values in numeric.items()
    }
    sample_rate_groups = {
        str(rate): aggregate([row for row in known if row["sample_rate_hz"] == rate])
        for rate in sorted({row["sample_rate_hz"] for row in known})
    }

    result = {
        "schema_version": "1.0",
        "source_run": repo_path(OLD_RUN),
        "frozen_thresholds": {"score": 0.72, "margin": 0.08},
        "known": aggregate(known),
        "unknown": aggregate(unknown),
        "per_profile": per_profile,
        "enrollment_consistency": enrollment_consistency,
        "known_clip_decisions": known,
        "closest_unknowns_by_margin": sorted(
            unknown, key=lambda row: row["runner_up_margin"], reverse=True
        )[:20],
        "audio_properties": {
            "known_sample_rates": dict(Counter(row["sample_rate_hz"] for row in known)),
            "known_salience": dict(Counter(row["salience"] for row in known)),
            "known_duration_seconds": _stats(row["duration_seconds"] for row in known),
            "known_rms": _stats(row["rms"] for row in known),
            "margin_correlations": correlations,
            "sample_rate_groups": sample_rate_groups,
        },
        "observed_cause": (
            "All 30 known clips passed the 0.72 score threshold and all 30 failed "
            "only the 0.08 runner-up margin. Validation did not reject any evaluated "
            "clip. The aggregate 29/30 top-1 result comprises 10/10 dog bark, 10/10 "
            "car horn, and 9/10 siren."
        ),
        "interpretation_boundary": (
            "Salience, duration, RMS, original sample rate, and enrollment spread are "
            "descriptive associations, not causal tests. EfficientAT applies its pinned "
            "32 kHz preprocessing to every clip; this audit does not alter resampling. "
            "UrbanSound8K salience is only a foreground/background annotation proxy and "
            "does not measure household background noise."
        ),
        "embedding_runtime": {
            "wall_seconds": _stats(row["wall_seconds"] for row in tracker.records),
            "worker_cpu_seconds": _stats(row["cpu_seconds"] for row in tracker.records),
            "worker_rss_bytes": _stats(row["worker_rss_bytes"] for row in tracker.records),
            "worker_peak_rss_bytes": _stats(
                row["worker_peak_rss_bytes"] for row in tracker.records
            ),
            "model": {
                key: tracker.records[-1].get(key)
                for key in ("model", "revision", "sha256", "preprocessing")
            },
        },
    }
    write_json(output / "diagnosis.json", result)
    return result


def _ordered_candidates(candidates: list[dict], rng: random.Random) -> list[dict]:
    values = list(candidates)
    rng.shuffle(values)
    values.sort(key=lambda row: (
        row["salience"] != 1,
        -(row["source_end_seconds"] - row["source_start_seconds"]),
    ))
    return values


def _select_valid_sources(candidates: list[dict], *, category: str, split: str,
                          folds: set[int], count: int, used_fsids: set[str],
                          rng: random.Random, exclusions: list[dict]) -> list[dict]:
    pool = _ordered_candidates([
        row for row in candidates
        if row["category"] == category and row["fold"] in folds
        and row["fs_id"] not in used_fsids
    ], rng)
    chosen = []
    for source in pool:
        if source["fs_id"] in used_fsids:
            continue
        try:
            raw = source["_path"].read_bytes()
            _, _, quality = validate_audio_bytes(raw, "sound")
        except RecognitionError as exc:
            exclusions.append({
                "split": split,
                "category": category,
                "file": source["file"],
                "path": source["path"],
                "fold": source["fold"],
                "fs_id": source["fs_id"],
                "reason": str(exc),
            })
            continue
        row = dict(source)
        row.update({
            "split": split,
            "expected_label": TARGETS.get(category, "UNKNOWN"),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
            "duration_seconds": quality["duration_seconds"],
            "sample_rate_hz": quality["sample_rate_hz"],
            "rms": quality["rms"],
            "clipping_ratio": quality["clipping_ratio"],
        })
        row.pop("_path", None)
        chosen.append(row)
        used_fsids.add(source["fs_id"])
        if len(chosen) == count:
            return chosen
    raise RuntimeError(
        f"only {len(chosen)}/{count} valid unused sources for {category} {split}"
    )


def _manifest_checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seal_splits(output: Path) -> dict:
    prospective_path = output / "prospective_manifest.csv"
    seal_path = output / "split_seal.json"
    if prospective_path.exists() or seal_path.exists():
        raise RuntimeError("sealed prospective files already exist; refusing to overwrite")
    metadata = URBAN_ROOT / "metadata" / "UrbanSound8K.csv"
    audio = URBAN_ROOT / "audio"
    candidates, inventory = load_urbansound8k(metadata, audio)
    old_rows = _read_csv(OLD_RUN / "sound_split_manifest.csv")
    old_used = {row["fs_id"] for row in old_rows}
    used = set(old_used)
    rng = random.Random(SEAL_SEED)
    exclusions = []
    development, prospective = [], []

    for category in TARGETS:
        development.extend(_select_valid_sources(
            candidates, category=category, split="prototype_extension",
            folds={3, 4, 5}, count=2, used_fsids=used, rng=rng,
            exclusions=exclusions,
        ))
        development.extend(_select_valid_sources(
            candidates, category=category, split="development_known",
            folds={3, 4, 5}, count=5, used_fsids=used, rng=rng,
            exclusions=exclusions,
        ))
    for category in ALL_NEGATIVES:
        development.extend(_select_valid_sources(
            candidates, category=category, split="development_unknown",
            folds={3, 4, 5}, count=DEVELOPMENT_UNKNOWN_COUNTS[category],
            used_fsids=used, rng=rng, exclusions=exclusions,
        ))

    for category in TARGETS:
        prospective.extend(_select_valid_sources(
            candidates, category=category, split="prospective_known",
            folds={6, 7, 8, 9, 10}, count=20, used_fsids=used, rng=rng,
            exclusions=exclusions,
        ))
    for category in ALL_NEGATIVES:
        prospective.extend(_select_valid_sources(
            candidates, category=category, split="prospective_unknown",
            folds={6, 7, 8, 9, 10}, count=PROSPECTIVE_UNKNOWN_COUNTS[category],
            used_fsids=used, rng=rng, exclusions=exclusions,
        ))

    all_ids = [*(row["fs_id"] for row in old_rows),
               *(row["fs_id"] for row in development),
               *(row["fs_id"] for row in prospective)]
    if len(all_ids) != len(set(all_ids)):
        raise AssertionError("fsID leakage across old, development, or prospective rows")
    if len(prospective) != 164:
        raise AssertionError("prospective split must contain 60 known and 104 unknown clips")

    write_csv(output / "development_manifest.csv", development)
    write_csv(prospective_path, prospective)
    write_json(output / "quality_exclusions.json", exclusions)
    seal = {
        "schema_version": "1.0",
        "sealed_at": datetime.now().astimezone().isoformat(),
        "seed": SEAL_SEED,
        "dataset": {
            "name": "UrbanSound8K v1.0",
            "root": repo_path(URBAN_ROOT),
            "archive_md5": URBANSOUND8K_MD5,
            "inventory": inventory,
        },
        "source_prior_run": repo_path(OLD_RUN),
        "old_manifest_sha256": _manifest_checksum(OLD_RUN / "sound_split_manifest.csv"),
        "development_manifest_sha256": _manifest_checksum(
            output / "development_manifest.csv"
        ),
        "prospective_manifest_sha256": _manifest_checksum(prospective_path),
        "counts": {
            "old_rows": len(old_rows),
            "old_distinct_fs_ids": len(old_used),
            "development": dict(Counter(row["split"] for row in development)),
            "prospective": dict(Counter(row["split"] for row in prospective)),
            "prospective_by_category": dict(Counter(
                row["category"] for row in prospective
            )),
            "quality_exclusions": len(exclusions),
        },
        "leakage_audit": {
            "all_selected_fs_ids_distinct": True,
            "old_vs_development_overlap": 0,
            "old_vs_prospective_overlap": 0,
            "development_vs_prospective_overlap": 0,
        },
        "selection": {
            "development_folds": [3, 4, 5],
            "prospective_folds": [6, 7, 8, 9, 10],
            "preference": "foreground salience first, then longer duration, seeded ties",
            "quality_gate": "production validate_audio_bytes(sound)",
            "prospective_predictions_examined_before_seal": False,
        },
    }
    write_json(seal_path, seal)
    return seal


def _wilson_interval(numerator: int, denominator: int, z: float = 1.959963984540054) -> dict:
    if denominator == 0:
        return {"low": None, "high": None, "confidence": 0.95}
    proportion = numerator / denominator
    z2 = z * z
    center = (proportion + z2 / (2 * denominator)) / (1 + z2 / denominator)
    radius = z * math.sqrt(
        proportion * (1 - proportion) / denominator + z2 / (4 * denominator ** 2)
    ) / (1 + z2 / denominator)
    low = max(0.0, center - radius)
    if low < 1e-15:
        low = 0.0
    return {
        "low": low,
        "high": min(1.0, center + radius),
        "confidence": 0.95,
    }


def _metrics_with_intervals(predictions: list[dict]) -> dict:
    metrics = classification_metrics(predictions)
    for name in (
        "correct_identification", "known_acceptance", "unknown_rejection",
        "false_acceptance", "false_rejection", "misidentification",
        "top1_known", "overall_decision_correct",
    ):
        value = metrics[name]
        value["wilson_95"] = _wilson_interval(value["numerator"], value["denominator"])
    return metrics


def _rows_with_paths(rows: list[dict]) -> list[dict]:
    values = []
    for source in rows:
        row = dict(source)
        row["_path"] = ROOT / row["path"]
        row["fold"] = int(row["fold"])
        row["salience"] = int(row["salience"])
        values.append(row)
    return values


def _embed(rows: list[dict], tracker: TimedEmbedder, stage: str) -> dict[str, np.ndarray]:
    vectors = {}
    for row in rows:
        tracker.stage = stage
        vector, _ = tracker.embed("sound", row["_path"])
        vectors[row["path"]] = l2_normalize(vector)
    return vectors


def _candidate_profiles(name: str, enrollment: list[dict], extension: list[dict],
                        vectors: dict[str, np.ndarray], margin: float) -> list[dict]:
    profiles = []
    for label in sorted(TARGETS.values()):
        base = [row for row in enrollment if row["expected_label"] == label]
        extra = [row for row in extension if row["expected_label"] == label]
        if len(base) != 5 or len(extra) != 2:
            raise AssertionError("candidate profile source counts are not 5+2")
        selected = base + extra if name == "mean7_margin_0.04" else base
        method = {
            "control_mean5_margin_0.08": "mean5",
            "mean5_margin_0.04": "mean5",
            "medoid5_margin_0.04": "medoid5",
            "trimmed5_margin_0.04": "trimmed5",
            "mean7_margin_0.04": "mean7",
        }[name]
        embedding = (
            build_centroid([vectors[row["path"]] for row in selected])
            if method in {"mean5", "mean7"}
            else _prototype([vectors[row["path"]] for row in selected], method)
        )
        profiles.append({
            "id": label,
            "display_name": label,
            "enabled": True,
            "priority": 3,
            "threshold": 0.72,
            "margin": margin,
            "embedding": embedding,
        })
    return profiles


def _raw_predictions(rows: list[dict], vectors: dict[str, np.ndarray],
                     profiles: list[dict], candidate: str, phase: str,
                     margin: float) -> list[dict]:
    thresholds = {profile["display_name"]: 0.72 for profile in profiles}
    margins = {profile["display_name"]: margin for profile in profiles}
    raw = []
    for row in rows:
        match = open_set_match(vectors[row["path"]], profiles, threshold=0.0, margin=0.0)
        raw.append({
            "candidate": candidate,
            "phase": phase,
            "file": row["file"],
            "path": row["path"],
            "fs_id": row["fs_id"],
            "fold": row["fold"],
            "dataset_label": row["category"],
            "expected_label": row["expected_label"],
            "top1_label": match["display_name"],
            "score": match["score"],
            "runner_up_score": match["runner_up_score"],
            "runner_up_margin": match["margin"],
        })
    return _apply_policy(raw, thresholds, margins)


def _metric_count(metrics: dict, name: str) -> int:
    return int(metrics[name]["numerator"])


def _development_candidate_eligible(candidate: dict, control: dict,
                                    minimum_known_gain: int) -> bool:
    return (
        candidate["name"] != control["name"]
        and _metric_count(candidate["metrics"], "false_acceptance")
        <= _metric_count(control["metrics"], "false_acceptance")
        and _metric_count(candidate["metrics"], "correct_identification")
        >= _metric_count(control["metrics"], "correct_identification")
        + minimum_known_gain
        and _metric_count(candidate["metrics"], "misidentification")
        <= _metric_count(control["metrics"], "misidentification")
        and _metric_count(candidate["metrics"], "overall_decision_correct")
        > _metric_count(control["metrics"], "overall_decision_correct")
    )


def _prospective_candidate_passes(candidate: dict | None, control: dict,
                                  minimum_known_gain: int) -> bool:
    return bool(candidate) and (
        _metric_count(candidate["metrics"], "false_acceptance")
        <= _metric_count(control["metrics"], "false_acceptance")
        and _metric_count(candidate["metrics"], "correct_identification")
        >= _metric_count(control["metrics"], "correct_identification")
        + minimum_known_gain
        and _metric_count(candidate["metrics"], "misidentification")
        <= _metric_count(control["metrics"], "misidentification")
    )


def _verify_seal(output: Path) -> tuple[dict, Path, Path]:
    seal = json.loads((output / "split_seal.json").read_text(encoding="utf-8"))
    prospective_path = output / "prospective_manifest.csv"
    development_path = output / "development_manifest.csv"
    if _manifest_checksum(prospective_path) != seal["prospective_manifest_sha256"]:
        raise RuntimeError("prospective manifest changed after sealing")
    if _manifest_checksum(development_path) != seal["development_manifest_sha256"]:
        raise RuntimeError("development manifest changed after sealing")
    if not (output / "diagnosis.json").is_file():
        raise RuntimeError("diagnosis must be recorded before candidate evaluation")
    return seal, development_path, prospective_path


def select_development(output: Path, python_path: Path = WORKER_PYTHON) -> dict:
    seal, development_path, _ = _verify_seal(output)
    if (output / "candidate_selection.json").exists():
        raise RuntimeError("development selection has already been frozen")
    if (output / "prospective_predictions.csv").exists():
        raise RuntimeError("prospective validation has already been run")

    old_rows = _rows_with_paths(_read_csv(OLD_RUN / "sound_split_manifest.csv"))
    enrollment = [row for row in old_rows if row["split"] == "enrollment"]
    development = _rows_with_paths(_read_csv(development_path))
    extension = [row for row in development if row["split"] == "prototype_extension"]
    development_eval = [row for row in development if row["split"] != "prototype_extension"]
    real_before = snapshot_real_user_data()
    client = EmbeddingClient(python_path)
    tracker = TimedEmbedder(client)
    try:
        vectors = _embed(enrollment, tracker, "calibration_enrollment")
        vectors.update(_embed(extension, tracker, "calibration_extension"))
        vectors.update(_embed(development_eval, tracker, "calibration_development"))

        definitions = [
            ("control_mean5_margin_0.08", 0.08),
            ("mean5_margin_0.04", 0.04),
            ("medoid5_margin_0.04", 0.04),
            ("trimmed5_margin_0.04", 0.04),
            ("mean7_margin_0.04", 0.04),
        ]
        development_results = []
        development_predictions = []
        for name, margin in definitions:
            profiles = _candidate_profiles(name, enrollment, extension, vectors, margin)
            predictions = _raw_predictions(
                development_eval, vectors, profiles, name, "development", margin
            )
            metrics = _metrics_with_intervals(predictions)
            development_results.append({
                "name": name,
                "prototype": name.split("_margin_")[0],
                "enrollment_examples_per_profile": 7 if name.startswith("mean7") else 5,
                "score_threshold": 0.72,
                "margin_threshold": margin,
                "metrics": metrics,
            })
            development_predictions.extend(predictions)

        control = development_results[0]
        minimum_gain = max(2, math.ceil(
            0.10 * control["metrics"]["holdout_counts"]["known"]
        ))
        for candidate in development_results:
            candidate["eligible"] = _development_candidate_eligible(
                candidate, control, minimum_gain
            )
        eligible = [row for row in development_results if row["eligible"]]
        preference = {
            "mean5_margin_0.04": 4,
            "medoid5_margin_0.04": 3,
            "trimmed5_margin_0.04": 2,
            "mean7_margin_0.04": 1,
        }
        selected = max(eligible, key=lambda row: (
            _metric_count(row["metrics"], "correct_identification"),
            -_metric_count(row["metrics"], "false_acceptance"),
            -_metric_count(row["metrics"], "misidentification"),
            preference[row["name"]],
        ), default=None)
        selection = {
            "prespecified_candidates": definitions,
            "candidate_justification": (
                "Before new-development scoring, 0.04 was fixed from the recorded old "
                "diagnosis: it is above the old unknown maximum margin 0.0366663 and "
                "below the old known median margin 0.0471338. This finite-sample gap is "
                "not a guarantee of real-world false-accept safety. Mean, medoid, trimmed "
                "five-sample prototypes and a mean with two unused sources were the only "
                "prototype variants considered; score threshold and preprocessing stay fixed."
            ),
            "objective": (
                "development-only: false accepts may match but not exceed the frozen "
                "control; gain at least two correctly accepted known clips; do not "
                "increase misidentification; improve overall correct decisions"
            ),
            "minimum_known_gain": minimum_gain,
            "results": development_results,
            "selected": selected["name"] if selected else None,
            "selection_frozen_before_prospective_embeddings": True,
        }
        write_csv(output / "development_predictions.csv", development_predictions)
        write_json(output / "candidate_selection.json", selection)
    finally:
        client.close()
    real_after = snapshot_real_user_data()
    result = {
        "schema_version": "1.0",
        "seal_sha256": _manifest_checksum(output / "split_seal.json"),
        "prospective_manifest_sha256": seal["prospective_manifest_sha256"],
        "selection": selection,
        "performance": tracker_metrics(tracker.records)["sound"],
        "privacy": {
            "real_user_data_before": real_before,
            "real_user_data_after": real_after,
            "real_user_data_unchanged": real_before == real_after,
        },
    }
    write_json(output / "development_results.json", result)
    return result


def evaluate_prospective(output: Path, python_path: Path = WORKER_PYTHON) -> dict:
    seal, development_path, prospective_path = _verify_seal(output)
    selection_path = output / "candidate_selection.json"
    if not selection_path.is_file():
        raise RuntimeError("development selection must be frozen before prospective scoring")
    if (output / "prospective_predictions.csv").exists():
        raise RuntimeError("prospective validation has already been run")
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    selection_sha256 = _manifest_checksum(selection_path)
    old_rows = _rows_with_paths(_read_csv(OLD_RUN / "sound_split_manifest.csv"))
    enrollment = [row for row in old_rows if row["split"] == "enrollment"]
    development = _rows_with_paths(_read_csv(development_path))
    extension = [row for row in development if row["split"] == "prototype_extension"]
    prospective = _rows_with_paths(_read_csv(prospective_path))
    definitions = [
        ("control_mean5_margin_0.08", 0.08),
        ("mean5_margin_0.04", 0.04),
        ("medoid5_margin_0.04", 0.04),
        ("trimmed5_margin_0.04", 0.04),
        ("mean7_margin_0.04", 0.04),
    ]
    selected_name = selection["selected"]
    selected_definition = next(
        (item for item in definitions if item[0] == selected_name), None
    )
    prospective_definitions = [definitions[0]]
    if selected_definition:
        prospective_definitions.append(selected_definition)

    real_before = snapshot_real_user_data()
    client = EmbeddingClient(python_path)
    tracker = TimedEmbedder(client)
    try:
        vectors = _embed(enrollment, tracker, "prospective_enrollment")
        vectors.update(_embed(extension, tracker, "prospective_extension"))
        vectors.update(_embed(prospective, tracker, "sealed_prospective"))
        prospective_results, prospective_predictions = [], []
        for name, margin in prospective_definitions:
            profiles = _candidate_profiles(name, enrollment, extension, vectors, margin)
            predictions = _raw_predictions(
                prospective, vectors, profiles, name, "sealed_prospective", margin
            )
            metrics = _metrics_with_intervals(predictions)
            prospective_results.append({"name": name, "metrics": metrics})
            prospective_predictions.extend(predictions)
    finally:
        client.close()

    prospective_control = prospective_results[0]
    prospective_candidate = prospective_results[1] if len(prospective_results) == 2 else None
    prospective_minimum_gain = max(6, math.ceil(
        0.10 * prospective_control["metrics"]["holdout_counts"]["known"]
    ))
    passes = _prospective_candidate_passes(
        prospective_candidate, prospective_control, prospective_minimum_gain
    )
    prior_store = (
        ROOT / "benchmark_data" / "external" / "personalized_recognition_domain_shift_runs"
        / "20260914T202306+0700" / "profiles"
    )
    from personalization.recognition import RecognitionStore
    preload = measure_background_preload(
        RecognitionStore(prior_store), python_path, prospective[0]["_path"]
    )
    real_after = snapshot_real_user_data()
    result = {
        "schema_version": "1.0",
        "seal_sha256": _manifest_checksum(output / "split_seal.json"),
        "prospective_manifest_sha256": seal["prospective_manifest_sha256"],
        "development_selection_sha256": selection_sha256,
        "development_selection": selection,
        "prospective": {
            "results": prospective_results,
            "minimum_known_gain": prospective_minimum_gain,
            "candidate_passes_safety_gate": passes,
            "retention_decision": (
                "eligible only for a clearly labeled default-off UrbanSound8K experiment; "
                "do not change the universal household default from this dataset alone"
                if passes else "keep frozen production configuration"
            ),
        },
        "performance": {
            "embedding": tracker_metrics(tracker.records)["sound"],
            "preload": preload,
            "queue_drops": {
                key: value for key, value in preload["runtime_counters"].items()
                if key.endswith("_dropped")
            },
        },
        "privacy": {
            "real_user_data_before": real_before,
            "real_user_data_after": real_after,
            "real_user_data_unchanged": real_before == real_after,
            "prospective_audio_committed": False,
            "embeddings_committed": False,
        },
    }
    write_csv(output / "prospective_predictions.csv", prospective_predictions)
    write_json(output / "prospective_results.json", result)
    (output / "reproduction.md").write_text(
        "# Reproduction\n\n"
        "The prospective manifest is immutable after sealing. With the verified local "
        "UrbanSound8K archive/extraction and pinned EfficientAT worker, run:\n\n"
        "```powershell\n"
        f".\\.venv\\Scripts\\python.exe tools\\evaluate_personalized_recognition_sound_calibration.py --evaluate --output {repo_path(output)}\n"
        "```\n",
        encoding="utf-8",
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--python", default=str(WORKER_PYTHON))
    parser.add_argument("--diagnose", action="store_true")
    parser.add_argument("--seal", action="store_true")
    parser.add_argument("--select", action="store_true")
    parser.add_argument("--evaluate", action="store_true")
    args = parser.parse_args()
    output = Path(args.output)
    if not output.is_absolute():
        output = ROOT / output
    output.mkdir(parents=True, exist_ok=True)
    if args.diagnose:
        result = diagnose_existing(output, Path(args.python))
        summary = {
            "diagnosis": repo_path(output / "diagnosis.json"),
            "known_score_pass": result["known"]["score_pass"],
            "known_margin_pass": result["known"]["margin_pass"],
            "known_top1": result["known"]["top1_correct"],
        }
    elif args.seal:
        result = seal_splits(output)
        summary = {
            "seal": repo_path(output / "split_seal.json"),
            "prospective_manifest_sha256": result["prospective_manifest_sha256"],
            "counts": result["counts"],
        }
    elif args.select:
        result = select_development(output, Path(args.python))
        summary = {
            "development_results": repo_path(output / "development_results.json"),
            "selected": result["selection"]["selected"],
            "real_user_data_unchanged": result["privacy"]["real_user_data_unchanged"],
        }
    elif args.evaluate:
        result = evaluate_prospective(output, Path(args.python))
        summary = {
            "prospective_results": repo_path(output / "prospective_results.json"),
            "selected": result["development_selection"]["selected"],
            "candidate_passes_safety_gate": result["prospective"][
                "candidate_passes_safety_gate"
            ],
            "retention_decision": result["prospective"]["retention_decision"],
            "real_user_data_unchanged": result["privacy"]["real_user_data_unchanged"],
        }
    else:
        parser.error("choose --diagnose, --seal, --select, or --evaluate")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
