from pathlib import Path
from typing import Optional

import joblib
import numpy as np
from fastapi import FastAPI
from pydantic import BaseModel

ARTIFACT_PATH = Path("artifacts/baseline_b2.joblib")
BUNDLE = joblib.load(ARTIFACT_PATH)

app = FastAPI(title="Helpdesk AI-01 API", version="0.1.0")


class TicketRequest(BaseModel):
    ticket_id: Optional[str] = None
    subject: str = ""
    description: str = ""


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": "baseline_b2_sandbox",
        "labels": BUNDLE["labels"],
        "label_th": BUNDLE["label_th"],
        "abstain_th": BUNDLE["abstain_th"],
    }


@app.post("/predict")
def predict(req: TicketRequest):
    text = f"{req.subject} {req.description}".strip()
    vec = BUNDLE["vectorizer"]
    clfs = BUNDLE["classifiers"]
    labels = BUNDLE["labels"]
    queues = BUNDLE["queues"]
    label_th = BUNDLE["label_th"]
    abstain_th = BUNDLE["abstain_th"]

    if not text:
        return {
            "ticket_id": req.ticket_id,
            "predicted_labels": [],
            "target_queue": queues["unknown"],
            "abstained": True,
            "needs_human_review": True,
            "confidence": 0.0,
            "scores": {lb: 0.0 for lb in labels},
            "model_version": "baseline_b2_sandbox",
        }

    X = vec.transform([text])
    probs = np.array([clf.predict_proba(X)[0, 1] for clf in clfs])
    max_prob = float(probs.max())

    pred_labels = [labels[i] for i, p in enumerate(probs) if p >= label_th]
    abstained = (max_prob < abstain_th) or (len(pred_labels) == 0)

    if abstained:
        target_queue = queues["unknown"]
        pred_labels = []
    elif "security_incident" in pred_labels:
        target_queue = queues["security_incident"]
    else:
        target_queue = queues[labels[int(np.argmax(probs))]]

    return {
        "ticket_id": req.ticket_id,
        "predicted_labels": pred_labels,
        "target_queue": target_queue,
        "abstained": abstained,
        "needs_human_review": abstained,
        "confidence": round(max_prob, 4),
        "scores": {lb: round(float(p), 4) for lb, p in zip(labels, probs)},
        "model_version": "baseline_b2_sandbox",
    }