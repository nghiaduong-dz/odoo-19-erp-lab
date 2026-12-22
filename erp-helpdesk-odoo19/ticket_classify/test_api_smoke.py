import json
import urllib.request

BASE = "http://127.0.0.1:8000"


def post_json(path, payload):
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 200
        return json.loads(resp.read().decode("utf-8"))


if __name__ == "__main__":
    with urllib.request.urlopen(f"{BASE}/health", timeout=5) as r:
        assert r.status == 200
        print("OK /health:", json.loads(r.read().decode("utf-8"))["status"])

    cases = [
        ("multi_label", {"ticket_id": "T1", "subject": "Lỗi thanh toán", "description": "Bấm thanh toán hóa đơn bị trừ tiền rồi nhưng trang văng lỗi 500"}, False),
        ("security", {"ticket_id": "T2", "subject": "Cảnh báo bảo mật", "description": "Phát hiện IP lạ đăng nhập admin lúc 2h sáng, nghi lộ API key"}, False),
        ("unknown", {"ticket_id": "T3", "subject": "Hỏi lịch", "description": "Cho hỏi phòng họp tầng 3 chiều nay có trống không?"}, True),
        ("empty", {"ticket_id": "T4", "subject": "", "description": ""}, True),
    ]
    for name, body, expect_abstain in cases:
        res = post_json("/predict", body)
        assert res["abstained"] == expect_abstain, f"FAIL {name}: {res}"
        if expect_abstain:
            assert res["target_queue"] == "queue_triage_manual"
        print(f"OK {name:12s} -> queue={res['target_queue']} | labels={res['predicted_labels']} | conf={res['confidence']}")
    print("PASS all smoke tests!")