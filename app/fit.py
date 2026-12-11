"""
The fit engine.

One idea: a size is a set of garment circumferences, a body is a set of body
circumferences, and the difference between them — the ease — is what makes a
garment feel tight, fitted or loose. Everything here is arithmetic on the
measurement chart the brand published, so every recommendation can be explained,
checked by hand, and tested.

It is not a model trained on returns, and the app never calls it one. It is a
measurement comparison with an explicit preference and an explicit tolerance for
stretch. When the data is not there, it says so instead of guessing.
"""

from __future__ import annotations

FIT_TARGETS = {"close": 2.0, "regular": 7.0, "relaxed": 13.0}
FIT_TARGET_LABELS = {
    "close": "close to the body",
    "regular": "a regular fit",
    "relaxed": "a relaxed fit",
}

# How much negative ease a fabric can take before it is uncomfortable, in cm.
STRETCH_TOLERANCE = {"none": 0.0, "low": 2.0, "high": 6.0}

LENGTH_LANDMARKS = {"length": 3.0, "inseam": 3.0}
LANDMARK_WEIGHT = {"chest": 1.0, "waist": 0.9, "hip": 0.8, "inseam": 0.6, "length": 0.4}
LANDMARK_NAMES = {
    "chest": "Chest",
    "waist": "Waist",
    "hip": "Hip",
    "inseam": "Inseam",
    "length": "Length",
}
BODY_LIMITS = {
    "chest": (60.0, 180.0),
    "waist": (50.0, 180.0),
    "hip": (60.0, 190.0),
    "inseam": (50.0, 105.0),
    "height": (130.0, 220.0),
}

VIOLATION_PENALTY = 100.0


def landmark_name(key: str) -> str:
    return LANDMARK_NAMES.get(key, key.capitalize())


def validate_measurements(body: dict, garment: dict) -> list[str]:
    """Return a list of human-readable problems; empty means the input is usable."""
    problems: list[str] = []
    required = list(garment.get("landmarks") or [])
    for landmark in required:
        value = body.get(landmark)
        if value is None or value == "":
            problems.append(f"{landmark_name(landmark)} is needed for this garment.")
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            problems.append(f"{landmark_name(landmark)} must be a number in centimetres.")
            continue
        low, high = BODY_LIMITS.get(landmark, (30.0, 250.0))
        if not (low <= number <= high):
            problems.append(
                f"{landmark_name(landmark)} of {number:g} cm looks like a typo "
                f"(expected {low:g}–{high:g} cm)."
            )
    height = body.get("height")
    if height not in (None, ""):
        try:
            number = float(height)
            low, high = BODY_LIMITS["height"]
            if not (low <= number <= high):
                problems.append(f"Height of {number:g} cm looks like a typo.")
        except (TypeError, ValueError):
            problems.append("Height must be a number in centimetres.")
    return problems


def _evaluate_landmark(landmark: str, body_cm: float, garment_cm: float, target: float, tolerance: float) -> dict:
    """Compare one circumference (or length) and label the result."""
    weight = LANDMARK_WEIGHT.get(landmark, 0.7)
    if landmark in LENGTH_LANDMARKS:
        difference = garment_cm - body_cm
        slack = LENGTH_LANDMARKS[landmark]
        if difference < -slack:
            label = "short"
        elif difference > slack:
            label = "long"
        else:
            label = "good"
        return {
            "landmark": landmark,
            "name": landmark_name(landmark),
            "body_cm": round(body_cm, 1),
            "garment_cm": round(garment_cm, 1),
            "ease_cm": round(difference, 1),
            "target_cm": 0.0,
            "label": label,
            "penalty": round(weight * abs(difference), 2),
            "hard_violation": False,
        }

    ease = garment_cm - body_cm
    minimum = -tolerance
    hard_violation = ease < minimum
    if hard_violation:
        label = "too tight"
        penalty = VIOLATION_PENALTY + (minimum - ease)
    elif ease < minimum + 0.25 * target:
        label = "snug"
        penalty = weight * abs(ease - target)
    elif ease <= 1.6 * target:
        label = "fits"
        penalty = weight * abs(ease - target)
    else:
        label = "loose"
        penalty = weight * abs(ease - target)

    return {
        "landmark": landmark,
        "name": landmark_name(landmark),
        "body_cm": round(body_cm, 1),
        "garment_cm": round(garment_cm, 1),
        "ease_cm": round(ease, 1),
        "target_cm": round(target, 1),
        "label": label,
        "penalty": round(penalty, 2),
        "hard_violation": hard_violation,
    }


def score_size(garment: dict, size: dict, body: dict, preference: str) -> dict:
    target = FIT_TARGETS[preference]
    tolerance = STRETCH_TOLERANCE.get(garment.get("stretch", "none"), 0.0)
    details = []
    total = 0.0
    violations = []

    for landmark in garment["landmarks"]:
        measurement = size.get(landmark)
        if measurement is None:
            continue
        result = _evaluate_landmark(
            landmark,
            float(body[landmark]),
            float(measurement),
            target,
            tolerance,
        )
        details.append(result)
        total += result["penalty"]
        if result["hard_violation"]:
            violations.append(result)

    if violations:
        verdict = "too tight"
    elif any(item["label"] in {"loose", "long"} for item in details):
        verdict = "loose"
    else:
        verdict = "fits"

    hardest = max(details, key=lambda item: (item["hard_violation"], item["penalty"])) if details else None

    return {
        "size": size["label"],
        "penalty": round(total, 2),
        "violations": len(violations),
        "verdict": verdict,
        "landmarks": details,
        "deciding": hardest["landmark"] if hardest else None,
    }


def recommend(garment: dict, body: dict, preference: str = "regular") -> dict:
    """
    Recommend a size and explain it.

    Returns a dict with: recommended (size label or None), confidence,
    return_risk, per_size, notes, deciding_landmark, preference.
    """
    if preference not in FIT_TARGETS:
        preference = "regular"

    problems = validate_measurements(body, garment)
    if problems:
        return {
            "ok": False,
            "problems": problems,
            "garment_id": garment["id"],
            "preference": preference,
            "per_size": [],
            "recommended": None,
        }

    sizes = garment["sizes"]
    scored = [score_size(garment, size, body, preference) for size in sizes]

    ordered = sorted(
        enumerate(scored),
        key=lambda pair: (pair[1]["violations"], pair[1]["penalty"], pair[0]),
    )
    best_index, best = ordered[0]
    second = ordered[1][1] if len(ordered) > 1 else None
    margin = round(second["penalty"] - best["penalty"], 2) if second else None

    if best["violations"] > 0:
        return {
            "ok": True,
            "garment_id": garment["id"],
            "preference": preference,
            "recommended": None,
            "confidence": "low",
            "return_risk": "high",
            "margin": margin,
            "per_size": scored,
            "deciding_landmark": best["deciding"],
            "notes": [
                f"No size in this range fits: even size {best['size']} is "
                f"{abs(min(item['ease_cm'] for item in best['landmarks'])):g} cm short at the "
                f"{landmark_name(best['deciding']).lower()}.",
                "Consider a different cut of this garment, or ask the brand whether it runs small.",
            ],
        }

    confidence = "high" if (margin is None or margin >= 2.0) else "medium"

    deciding = best["deciding"]
    deciding_detail = next(item for item in best["landmarks"] if item["landmark"] == deciding)
    notes = [
        f"Size {best['size']} gives {deciding_detail['ease_cm']:g} cm of ease at the "
        f"{deciding_detail['name'].lower()}, against {FIT_TARGETS[preference]:g} cm for "
        f"{FIT_TARGET_LABELS[preference]}."
    ]
    for item in best["landmarks"]:
        if item["label"] == "loose":
            notes.append(
                f"The {item['name'].lower()} is roomy ({item['ease_cm']:g} cm of ease); "
                "that is the intended cut for this piece."
            )
        if item["label"] == "snug":
            notes.append(
                f"The {item['name'].lower()} is close ({item['ease_cm']:g} cm of ease). "
                "Fine if the fabric gives; tight if it does not."
            )
        if item["label"] in {"short", "long"}:
            notes.append(
                f"The {item['name'].lower()} will sit {abs(item['ease_cm']):g} cm "
                f"{'above' if item['label'] == 'short' else 'below'} where you measure it."
            )
    neighbours = [
        item for item in scored if item["size"] != best["size"] and item["violations"] == 0
    ]
    order = {size["label"]: index for index, size in enumerate(sizes)}
    if neighbours:
        smaller = [item for item in neighbours if order[item["size"]] < best_index]
        if smaller:
            closest = max(smaller, key=lambda item: item["penalty"])
            notes.append(
                f"One size down ({closest['size']}) is also possible if you want it closer "
                f"to the body; it scores {closest['penalty']:g} against {best['penalty']:g}."
            )

    return_risk = "low"
    if any(item["label"] in {"snug", "loose"} for item in best["landmarks"]):
        return_risk = "medium"
    if confidence == "medium":
        return_risk = "medium"
    if any(item["label"] in {"short", "long"} for item in best["landmarks"]):
        return_risk = "medium"

    return {
        "ok": True,
        "garment_id": garment["id"],
        "preference": preference,
        "recommended": best["size"],
        "confidence": confidence,
        "return_risk": return_risk,
        "margin": margin,
        "per_size": scored,
        "deciding_landmark": deciding,
        "notes": notes,
    }


def summary_line(result: dict) -> str:
    """One sentence for a card or a page header."""
    if not result.get("ok"):
        return "Add your measurements to get a size."
    if result["recommended"] is None:
        return "No size in this range fits these measurements."
    return f"Size {result['recommended']} · {result['confidence']} confidence"
