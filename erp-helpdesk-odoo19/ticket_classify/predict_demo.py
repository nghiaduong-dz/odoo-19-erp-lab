import json
import sys
from pathlib import Path

import joblib
import numpy as np

sys.stdout.reconfigure(encoding="utf-8")

ARTIFACT_PATH = Path("artifacts/baseline_b2.joblib")
BUNDLE = joblib.load(ARTIFACT_PATH)


def predict_ticket(text: str) -> dict:
    vec = BUNDLE["vectorizer"]
    clfs = BUNDLE["classifiers"]
    labels = BUNDLE["labels"]
    queues = BUNDLE["queues"]
    label_th = BUNDLE["label_th"]
    abstain_th = BUNDLE["abstain_th"]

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
        "text": text,
        "predicted_labels": pred_labels,
        "target_queue": target_queue,
        "abstained": abstained,
        "needs_human_review": abstained,
        "confidence": round(max_prob, 4),
        "scores": {lb: round(float(p), 4) for lb, p in zip(labels, probs)},
    }


if __name__ == "__main__":
    samples = [
        "Không đăng nhập được tài khoản do lỗi mã OTP 2FA.",
        "Phát hiện IP lạ truy cập admin lúc nửa đêm, nghi lộ mật khẩu.",
        "Bấm thanh toán hóa đơn bị trừ tiền rồi nhưng trang văng lỗi 500.",
        "Cho mình hỏi chiều nay phòng họp tầng 3 có ai đặt chưa?",
    ]
    for s in samples:
        res = predict_ticket(s)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        print("-" * 50)