import requests

AI_URL = "http://127.0.0.1:8000/predict"
FALLBACK_QUEUE = "queue_triage_manual"


def classify_ticket(ticket_id: str, subject: str, description: str, timeout: float = 3.0) -> dict:
    try:
        r = requests.post(
            AI_URL,
            json={"ticket_id": ticket_id, "subject": subject or "", "description": description or ""},
            timeout=timeout,
        )
        r.raise_for_status()
        return r.json()
    except Exception:
        # API lỗi/timeout -> đẩy về triage thủ công, không tự gán SLA
        return {
            "ticket_id": ticket_id,
            "predicted_labels": [],
            "target_queue": FALLBACK_QUEUE,
            "abstained": True,
            "needs_human_review": True,
            "confidence": 0.0,
            "scores": {},
            "model_version": "fallback_offline",
        }