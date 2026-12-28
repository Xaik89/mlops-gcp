"""Shared MLflow 2.x promotion gate for the Iris lab.

Use one promotion writer. Registry stage transitions have no compare-and-swap.
Concurrent registrations are safe because every decision names an exact version.
"""
from decimal import Decimal
from hashlib import sha256
from math import isfinite
from numbers import Real

import numpy as np


def holdout_id(features, labels):
    """Fingerprint ordered Iris features and labels without logging raw rows."""
    x = np.asarray(features, dtype="<f8", order="C")
    y = np.asarray(labels, dtype="<f8", order="C")
    if y.ndim != 1 or not len(y) or x.shape != (len(y), 4):
        raise ValueError("Expected an aligned, non-empty Iris holdout")
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError("Non-finite holdout values")
    digest = sha256(b"iris-v1:sepal_length,sepal_width,petal_length,petal_width,target")
    digest.update(x.tobytes())
    digest.update(y.tobytes())
    return digest.hexdigest()


def _unit_interval(value):
    if (isinstance(value, bool) or not isinstance(value, Real)
            or not isfinite(value) or not 0 <= value <= 1):
        raise ValueError("Expected a finite metric or threshold in [0, 1]")
    return float(value)


def _score(client, model):
    if model.status != "READY" or not model.run_id:
        raise ValueError("Expected a ready model with a run ID")
    run = client.get_run(model.run_id)
    if run.info.status != "FINISHED" or run.info.run_id != model.run_id:
        raise ValueError("Run missing, mismatched or unfinished")
    fingerprint = run.data.params.get("holdout_sha256")
    if not fingerprint or len(fingerprint) != 64:
        raise ValueError("Missing holdout fingerprint. Re-evaluate before promotion.")
    return {
        "version": str(model.version),
        "run_id": model.run_id,
        "holdout": fingerprint,
        "accuracy": _unit_interval(run.data.metrics.get("accuracy")),
    }


def evaluate_candidate(client, name, version, run_id, threshold=0.01):
    """Return a JSON-compatible record. Only a confirmed empty stage is initial."""
    threshold = _unit_interval(threshold)
    if not run_id or not str(version).isdigit() or int(version) < 1:
        raise ValueError("Pass an explicit version and run ID")
    model = client.get_model_version(name, str(version))
    if model.run_id != run_id or str(model.version) != str(version) or model.name != name:
        raise ValueError("Candidate identity changed")
    candidate = _score(client, model)
    current = client.get_latest_versions(name, stages=["Production"])
    if len(current) > 1:
        raise ValueError("Ambiguous Production stage")
    baseline = _score(client, current[0]) if current else None
    if baseline and baseline["holdout"] != candidate["holdout"]:
        raise ValueError("Cannot compare different holdouts")
    if baseline:
        delta = Decimal(str(candidate["accuracy"])) - Decimal(str(baseline["accuracy"]))
        accept = delta > Decimal(str(threshold))
    else:
        # Explicit minimum for the first three-class Iris model.
        accept = candidate["accuracy"] >= 0.80
    return {"name": name, "candidate": candidate, "baseline": baseline,
            "threshold": threshold, "promote": accept}


def promote_best_model(client, decision):
    """Recheck the decision immediately before the single registry transition."""
    candidate = decision["candidate"]
    name = decision["name"]
    checked = evaluate_candidate(
        client, name, candidate["version"], candidate["run_id"], decision["threshold"]
    )
    if checked != decision:
        raise RuntimeError("Registry or metrics changed since evaluation. Re-evaluate.")
    if not checked["promote"]:
        return False
    client.transition_model_version_stage(
        name=name, version=candidate["version"], stage="Production",
        archive_existing_versions=True,
    )
    return True
