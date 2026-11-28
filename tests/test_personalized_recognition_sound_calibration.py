import hashlib
import json

import pytest

from tools.evaluate_personalized_recognition_sound_calibration import (
    _development_candidate_eligible,
    _prospective_candidate_passes,
    _verify_seal,
    _wilson_interval,
)


def _metric(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator}


def _result(name, *, false_accepts, correct, misidentified, overall):
    return {
        "name": name,
        "metrics": {
            "false_acceptance": _metric(false_accepts, 50),
            "correct_identification": _metric(correct, 15),
            "misidentification": _metric(misidentified, 15),
            "overall_decision_correct": _metric(overall, 65),
        },
    }


def test_zero_false_accepts_has_nonzero_uncertainty():
    interval = _wilson_interval(0, 104)
    assert interval["low"] == 0.0
    assert 0.035 < interval["high"] < 0.036


def test_development_gate_allows_matching_zero_false_accepts():
    control = _result(
        "control_mean5_margin_0.08", false_accepts=0,
        correct=0, misidentified=0, overall=50,
    )
    candidate = _result(
        "mean7_margin_0.04", false_accepts=0,
        correct=6, misidentified=0, overall=56,
    )
    assert _development_candidate_eligible(candidate, control, 2)


def test_prospective_gate_rejects_new_false_accept():
    control = _result(
        "control_mean5_margin_0.08", false_accepts=0,
        correct=0, misidentified=0, overall=104,
    )
    candidate = _result(
        "mean7_margin_0.04", false_accepts=1,
        correct=33, misidentified=0, overall=136,
    )
    assert not _prospective_candidate_passes(candidate, control, 6)


def test_seal_verification_rejects_manifest_mutation(tmp_path):
    development = tmp_path / "development_manifest.csv"
    prospective = tmp_path / "prospective_manifest.csv"
    development.write_text("file\na.wav\n", encoding="utf-8")
    prospective.write_text("file\nb.wav\n", encoding="utf-8")
    (tmp_path / "diagnosis.json").write_text("{}", encoding="utf-8")

    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    (tmp_path / "split_seal.json").write_text(json.dumps({
        "development_manifest_sha256": digest(development),
        "prospective_manifest_sha256": digest(prospective),
    }), encoding="utf-8")
    _verify_seal(tmp_path)
    prospective.write_text("file\nchanged.wav\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="changed after sealing"):
        _verify_seal(tmp_path)
