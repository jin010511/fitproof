"""The fit engine: arithmetic on published measurements, with explicit rules."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.fit import FIT_TARGETS, recommend, summary_line, validate_measurements

CATALOGUE = json.loads((Path(__file__).resolve().parent.parent / "data" / "garments.json").read_text())
GARMENTS = {garment["id"]: garment for garment in CATALOGUE["garments"]}

BODY = {"chest": 98, "waist": 82, "hip": 100, "inseam": 78, "height": 175}


def garment(garment_id: str) -> dict:
    return GARMENTS[garment_id]


def test_catalogue_has_the_expected_shape():
    assert len(GARMENTS) == 6
    for item in GARMENTS.values():
        assert item["sizes"]
        assert item["landmarks"]
        for size in item["sizes"]:
            for landmark in item["landmarks"]:
                assert isinstance(size[landmark], (int, float))


def test_missing_measurement_is_named_not_defaulted():
    problems = validate_measurements({"waist": 82}, garment("northwind-oxford-shirt"))
    assert any("Chest is needed" in problem for problem in problems)


def test_non_numeric_and_absurd_values_are_caught():
    problems = validate_measurements(
        {"chest": "ninety-eight", "waist": 400}, garment("northwind-oxford-shirt")
    )
    assert any("must be a number" in problem for problem in problems)
    assert any("typo" in problem for problem in problems)


def test_invalid_input_returns_problems_and_no_recommendation():
    result = recommend(garment("northwind-oxford-shirt"), {"waist": 82})
    assert result["ok"] is False
    assert result["recommended"] is None
    assert result["per_size"] == []
    assert result["problems"]


def test_oxford_shirt_picks_the_smallest_size_with_room_at_the_chest():
    result = recommend(garment("northwind-oxford-shirt"), BODY, "regular")
    assert result["ok"] is True
    assert result["recommended"] == "S"
    chest = next(item for item in result["per_size"][0]["landmarks"] if item["landmark"] == "chest")
    assert chest["ease_cm"] == pytest.approx(10.0)
    assert chest["label"] == "fits"
    assert result["deciding_landmark"] in {"chest", "waist"}


def test_every_size_is_scored_with_ease_and_label():
    result = recommend(garment("northwind-oxford-shirt"), BODY, "regular")
    assert [size["size"] for size in result["per_size"]] == ["S", "M", "L", "XL"]
    for size in result["per_size"]:
        for item in size["landmarks"]:
            assert item["ease_cm"] == pytest.approx(item["garment_cm"] - item["body_cm"], abs=0.05)
            assert item["label"] in {"fits", "snug", "loose", "too tight", "good", "short", "long"}


def test_a_relaxed_preference_recommends_a_larger_size():
    dress = garment("atelier-nine-linen-dress")
    regular = recommend(dress, BODY, "regular")
    relaxed = recommend(dress, BODY, "relaxed")
    assert regular["recommended"] == "M"
    assert relaxed["recommended"] == "L"
    assert FIT_TARGETS["relaxed"] > FIT_TARGETS["regular"]


def test_a_close_preference_never_recommends_a_size_that_is_too_tight():
    dress = garment("atelier-nine-linen-dress")
    result = recommend(dress, BODY, "close")
    assert result["recommended"] is not None
    for size in result["per_size"]:
        if size["size"] == result["recommended"]:
            assert size["violations"] == 0


def test_stretch_allows_negative_ease_but_still_prefers_the_right_size():
    result = recommend(garment("atelier-nine-ribbed-tee"), BODY, "regular")
    assert result["recommended"] in {"S", "M"}
    for size in result["per_size"]:
        if size["size"] == "S":
            chest = next(item for item in size["landmarks"] if item["landmark"] == "chest")
            assert chest["ease_cm"] < 0
            assert chest["hard_violation"] is False


def test_no_size_fits_is_reported_instead_of_guessing():
    result = recommend(garment("atelier-nine-linen-dress"), {"chest": 128, "waist": 112, "hip": 130})
    assert result["ok"] is True
    assert result["recommended"] is None
    assert result["confidence"] == "low"
    assert result["return_risk"] == "high"
    assert any("No size in this range fits" in note for note in result["notes"])


def test_denim_waist_too_large_for_the_range():
    result = recommend(garment("field-fold-wide-leg-denim"), {"waist": 88, "hip": 104, "inseam": 78})
    assert result["recommended"] is None
    assert result["return_risk"] == "high"


def test_inseam_is_compared_as_a_length_not_as_ease():
    result = recommend(garment("northwind-pleated-trousers"), BODY, "regular")
    assert result["recommended"] is not None
    chosen = next(size for size in result["per_size"] if size["size"] == result["recommended"])
    inseam = next(item for item in chosen["landmarks"] if item["landmark"] == "inseam")
    assert inseam["target_cm"] == 0.0
    assert inseam["label"] in {"good", "short", "long"}


def test_confidence_is_high_when_the_margin_is_clear():
    result = recommend(garment("atelier-nine-linen-dress"), BODY, "regular")
    assert result["recommended"] == "M"
    assert result["confidence"] in {"high", "medium"}
    assert result["margin"] is not None


def test_notes_explain_the_deciding_measurement():
    result = recommend(garment("northwind-oxford-shirt"), BODY, "regular")
    assert result["notes"]
    assert "ease at the" in result["notes"][0]


def test_unknown_preference_falls_back_to_regular():
    result = recommend(garment("northwind-oxford-shirt"), BODY, "whatever")
    assert result["preference"] == "regular"


def test_summary_line():
    result = recommend(garment("northwind-oxford-shirt"), BODY, "regular")
    assert summary_line(result).startswith("Size S")
    assert summary_line({"ok": False}) == "Add your measurements to get a size."
    assert "No size" in summary_line({"ok": True, "recommended": None})
