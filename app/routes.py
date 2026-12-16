"""Routes: the shop, the fitting room, the lookbook and the credit ledger."""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

from . import services
from .catalogue import get as get_garment
from .clothsy import ClothsyError
from .fit import FIT_TARGET_LABELS, FIT_TARGETS, recommend, summary_line, validate_measurements
from .images import PhotoError, prepare_photo
from .providers import MockProvider
from .store import now_iso

bp = Blueprint("main", __name__)

MEASUREMENT_FIELDS = ("height", "chest", "waist", "hip", "inseam")


def _services():
    return services(current_app)


def _garment_or_404(garment_id: str) -> dict:
    garment = get_garment(_services().catalogue, garment_id)
    if not garment:
        abort(404, description=f"There is no garment {garment_id} in the catalogue.")
    return garment


def _body_from_form(form) -> dict:
    body = {}
    for field in MEASUREMENT_FIELDS:
        raw = (form.get(field) or "").strip()
        if raw:
            body[field] = raw
    return body


def _preference_from_form(form) -> str:
    preference = (form.get("preference") or "regular").strip()
    return preference if preference in FIT_TARGETS else "regular"


def _body_as_numbers(body: dict) -> dict:
    numbers = {}
    for key, value in body.items():
        try:
            numbers[key] = float(value)
        except (TypeError, ValueError):
            numbers[key] = value
    return numbers


def _fit(garment: dict, body: dict, preference: str) -> dict:
    if not body:
        return {"ok": False, "problems": [], "garment_id": garment["id"], "recommended": None, "per_size": [], "preference": preference}
    return recommend(garment, _body_as_numbers(body), preference)


def _garment_for_api(garment: dict) -> tuple[bytes, str, str]:
    """Return (bytes, content type, file name) for the garment image upload."""
    relative = garment.get("photo") or garment["image"]
    path = Path(current_app.static_folder) / relative
    content_type = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    return path.read_bytes(), content_type, path.name


def _credits_left() -> int:
    config = current_app.config
    return max(config["MAX_CREDITS"] - _services().store.credits_spent(), 0)


@bp.app_context_processor
def inject_globals():
    svc = _services()
    return {
        "provider_label": svc.provider_label,
        "live": svc.live,
        "credits_left": _credits_left(),
        "max_credits": current_app.config["MAX_CREDITS"],
        "brand_name": "FitProof",
    }


@bp.get("/")
def index():
    svc = _services()
    return render_template(
        "index.html",
        garments=svc.catalogue["garments"],
        looks=svc.store.recent_looks(3),
        live=svc.live,
    )


@bp.get("/garments/<garment_id>")
def garment_detail(garment_id: str):
    garment = _garment_or_404(garment_id)
    body = session.get("measurements", {})
    preference = session.get("preference", "regular")
    fit = _fit(garment, body, preference)
    return render_template(
        "garment.html",
        garment=garment,
        fit=fit,
        body=body,
        preference=preference,
        body_json=json.dumps(body),
        fit_targets=FIT_TARGETS,
        fit_target_labels=FIT_TARGET_LABELS,
        summary=summary_line(fit) if body else None,
    )


@bp.post("/garments/<garment_id>/fit")
def garment_fit(garment_id: str):
    garment = _garment_or_404(garment_id)
    body = _body_from_form(request.form)
    preference = _preference_from_form(request.form)

    problems = validate_measurements(_body_as_numbers(body), garment)
    if problems:
        for problem in problems:
            flash(problem, "error")
        return render_template(
            "garment.html",
            garment=garment,
            fit={"ok": False, "problems": problems, "recommended": None, "per_size": [], "preference": preference},
            body=body,
            preference=preference,
            body_json=json.dumps(body),
            fit_targets=FIT_TARGETS,
            fit_target_labels=FIT_TARGET_LABELS,
            summary=None,
        ), 400

    session["measurements"] = body
    session["preference"] = preference
    fit = _fit(garment, body, preference)
    return render_template(
        "garment.html",
        garment=garment,
        fit=fit,
        body=body,
        preference=preference,
        body_json=json.dumps(body),
        fit_targets=FIT_TARGETS,
        fit_target_labels=FIT_TARGET_LABELS,
        summary=summary_line(fit),
    )


@bp.post("/try-on")
def create_tryon():
    svc = _services()
    garment = _garment_or_404(request.form.get("garment_id", ""))
    size = (request.form.get("size") or "").strip()
    labels = [item["label"] for item in garment["sizes"]]
    if size not in labels:
        flash("Choose one of the sizes shown for this garment.", "error")
        return redirect(url_for("main.garment_detail", garment_id=garment["id"]))

    if request.form.get("consent") != "on":
        flash(
            "The try-on cannot run without your agreement: your photo is sent to the "
            "try-on service for this one request.",
            "error",
        )
        return redirect(url_for("main.garment_detail", garment_id=garment["id"]))
    if request.form.get("adult") != "on":
        flash("The try-on is only available for adults, and only with your own photo.", "error")
        return redirect(url_for("main.garment_detail", garment_id=garment["id"]))

    uploaded = request.files.get("photo")
    if not uploaded or not uploaded.filename:
        flash("Choose a photo first — full length, facing the camera.", "error")
        return redirect(url_for("main.garment_detail", garment_id=garment["id"]))

    try:
        person_jpeg, person_hash = prepare_photo(uploaded.read())
    except PhotoError as error:
        flash(str(error), "error")
        return redirect(url_for("main.garment_detail", garment_id=garment["id"]))

    body = _body_from_form(request.form) or session.get("measurements", {})
    preference = _preference_from_form(request.form) or session.get("preference", "regular")
    if body:
        session["measurements"] = body
        session["preference"] = preference

    cache_key = hashlib.sha256(
        f"{person_hash}:{garment['id']}:{size}:{svc.provider.name}".encode()
    ).hexdigest()

    cached = svc.store.find_by_cache_key(cache_key)
    if cached:
        svc.store.add_ledger(
            "cache_hit",
            garment["id"],
            0,
            f"same photo and size as {cached['id']}; no credit used",
        )
        flash("This exact try-on already exists, so it was loaded instead of generated again. No credit used.", "info")
        return redirect(url_for("main.tryon_result", tryon_id=cached["id"]))

    if svc.live and _credits_left() <= 0:
        return render_template(
            "error.html",
            title="The try-on budget for this demo is used up",
            message=(
                "This app is running on a fixed credit budget so the demo cannot overspend. "
                "The ledger page shows where the credits went."
            ),
            detail=f"0 of {current_app.config['MAX_CREDITS']} credits left.",
        ), 402

    # The try-on service wants a product photo of the garment. The catalogue's flat
    # illustration is the fallback (and what the demo composite overlays), because a
    # real API rejects an illustration as "no garment visible".
    garment_image, garment_mime, garment_filename = _garment_for_api(garment)
    idempotency_key = hashlib.sha256(f"{cache_key}:{uuid.uuid4().hex}".encode()).hexdigest()[:48]

    try:
        result = svc.provider.render(
            person_jpeg=person_jpeg,
            garment=garment,
            size=size,
            garment_image=garment_image,
            garment_mime=garment_mime,
            garment_filename=garment_filename,
            idempotency_key=idempotency_key,
        ) if svc.live else svc.provider.render(person_jpeg, garment, size, garment_image)
    except ClothsyError as error:
        svc.store.add_ledger("error", garment["id"], 0, f"{error.code}: {error.message}")
        return render_template(
            "error.html",
            title="The try-on service said no",
            message=error.message,
            detail=f"Code: {error.code}"
            + (" · this kind of error is worth retrying with the same photo." if error.retryable else ""),
        ), 502

    tryon_id = uuid.uuid4().hex
    result_path = None
    if result.image:
        target = svc.results_dir / f"{tryon_id}.jpg"
        target.write_bytes(result.image)
        result_path = str(target.relative_to(svc.results_dir))

    svc.store.insert_tryon(
        {
            "id": tryon_id,
            "created_at": now_iso(),
            "garment_id": garment["id"],
            "size": size,
            "person_hash": person_hash,
            "cache_key": cache_key,
            "provider": result.provider,
            "status": "success" if result.image else "failed",
            "result_path": result_path,
            "credits": result.credits,
            "latency_ms": result.latency_ms,
            "note": result.note,
            "error_code": None if result.image else "TRYON_FAILED",
        }
    )
    svc.store.add_ledger(
        "tryon" if result.provider != MockProvider.name else "mock",
        garment["id"],
        result.credits,
        result.note or f"{garment['name']} size {size} in {result.latency_ms} ms",
    )

    if not result.image:
        return render_template(
            "error.html",
            title="The try-on did not finish",
            message=result.note or "The service returned no image.",
            detail="The credit was returned by the service; nothing was charged.",
        ), 502

    return redirect(url_for("main.tryon_result", tryon_id=tryon_id))


@bp.get("/try-on/<tryon_id>")
def tryon_result(tryon_id: str):
    svc = _services()
    record = svc.store.get_tryon(tryon_id)
    if not record or record["status"] == "deleted":
        abort(404, description="That try-on is gone — photos are deleted on request.")
    garment = _garment_or_404(record["garment_id"])
    body = session.get("measurements", {})
    preference = session.get("preference", "regular")
    fit = _fit(garment, body, preference)
    return render_template(
        "result.html",
        record=record,
        garment=garment,
        fit=fit,
        summary=summary_line(fit) if body else None,
        size=record["size"],
        has_result=bool(record.get("result_path")),
        fit_targets=FIT_TARGETS,
        fit_target_labels=FIT_TARGET_LABELS,
    )


@bp.post("/try-on/<tryon_id>/delete")
def delete_tryon(tryon_id: str):
    svc = _services()
    record = svc.store.get_tryon(tryon_id)
    if not record:
        abort(404)
    if record.get("result_path"):
        target = svc.results_dir / record["result_path"]
        if target.exists():
            target.unlink()
    svc.store.insert_tryon(dict(record, status="deleted", result_path=None))
    svc.store.add_ledger("delete", record["garment_id"], 0, f"photo and result for {tryon_id} deleted")
    flash("Your photo and the result were deleted from this app.", "success")
    return redirect(url_for("main.index"))


@bp.get("/result/<tryon_id>.jpg")
def result_image(tryon_id: str):
    svc = _services()
    record = svc.store.get_tryon(tryon_id)
    if not record or record["status"] != "success" or not record.get("result_path"):
        abort(404)
    path = svc.results_dir / record["result_path"]
    if not path.exists():
        abort(404)
    response = send_file(path, mimetype="image/jpeg", max_age=0)
    response.headers["Cache-Control"] = "no-store, private"
    return response


@bp.post("/looks")
def save_look():
    svc = _services()
    tryon_id = request.form.get("tryon_id", "")
    record = svc.store.get_tryon(tryon_id)
    if not record or record["status"] != "success":
        abort(404)
    garment = _garment_or_404(record["garment_id"])
    body = session.get("measurements", {})
    fit = _fit(garment, body, session.get("preference", "regular")) if body else None
    token = uuid.uuid4().hex[:12]
    title = (request.form.get("title") or f"{garment['brand']} {garment['name']}").strip()[:80]
    svc.store.save_look(
        {
            "token": token,
            "created_at": now_iso(),
            "title": title,
            "garment_id": garment["id"],
            "size": record["size"],
            "tryon_id": tryon_id,
            "fit": {
                "recommended": fit.get("recommended") if fit else None,
                "confidence": fit.get("confidence") if fit else None,
                "return_risk": fit.get("return_risk") if fit else None,
                "notes": (fit.get("notes") or [])[:4] if fit else [],
            }
            if fit
            else None,
        }
    )
    return redirect(url_for("main.look", token=token))


@bp.get("/look/<token>")
def look(token: str):
    svc = _services()
    saved = svc.store.get_look(token)
    if not saved:
        abort(404, description="That look link is not valid.")
    record = svc.store.get_tryon(saved["tryon_id"])
    garment = _garment_or_404(saved["garment_id"])
    return render_template("look.html", saved=saved, record=record, garment=garment)


@bp.get("/admin/credits")
def credits():
    svc = _services()
    ledger = svc.store.recent_ledger(60)
    spent = svc.store.credits_spent()
    return render_template(
        "admin.html",
        ledger=ledger,
        spent=spent,
        remaining=max(current_app.config["MAX_CREDITS"] - spent, 0),
        tryons=svc.store.count_tryons(),
        provider=svc.provider_label,
        live=svc.live,
    )


@bp.get("/privacy")
def privacy():
    return render_template("privacy.html", retention_days=current_app.config["RETENTION_DAYS"])


@bp.get("/api/health")
def health():
    svc = _services()
    return jsonify(
        {
            "ok": True,
            "provider": svc.provider_label,
            "live": svc.live,
            "garments": len(svc.catalogue["garments"]),
            "credits_spent": svc.store.credits_spent(),
            "credits_remaining": _credits_left(),
            "tryons": svc.store.count_tryons(),
        }
    )


@bp.app_errorhandler(404)
def not_found(error):
    return render_template("error.html", title="Not found", message=getattr(error, "description", "Page not found."), detail=""), 404


@bp.app_errorhandler(413)
def too_large(error):
    return (
        render_template(
            "error.html",
            title="That upload is too large",
            message="The photo limit is 4 MB for the try-on service; this app accepts up to 6 MB before resizing.",
            detail="Try a smaller photo, or the same photo exported at a lower resolution.",
        ),
        413,
    )
