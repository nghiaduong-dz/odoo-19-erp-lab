import json
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)

TAXONOMY_PATH = Path("configs/g0_draft_taxonomy.json")
OUT_PATH = Path("data/sandbox_tickets.jsonl")

TEMPLATES = {
    "login_auth": [
        "Không đăng nhập được hệ thống, báo sai mật khẩu dù đã đổi.",
        "Tài khoản bị khóa sau khi nhập mã OTP 2FA nhiều lần.",
        "Lỗi SSO không xác thực được khi vào cổng nhân viên.",
        "Quên mật khẩu nhưng không nhận được email đặt lại.",
    ],
    "billing_payment": [
        "Hóa đơn tháng này bị tính trùng 2 lần, cần kiểm tra hoàn tiền.",
        "Đã chuyển khoản thanh toán nhưng trạng thái vẫn báo chưa trả.",
        "Cần xuất lại hóa đơn VAT công ty do sai mã số thuế.",
        "Thẻ bị trừ tiền nhưng gói dịch vụ chưa được gia hạn.",
    ],
    "bug_crash": [
        "Bấm xuất báo cáo Excel thì màn hình trắng và văng lỗi 500.",
        "App bị treo đứng khi tải file đính kèm nặng hơn 5MB.",
        "Lưu đơn hàng báo lỗi NullPointerException, không tạo được phiếu.",
        "Trang dashboard load mãi không hiện biểu đồ doanh thu.",
    ],
    "config_setup": [
        "Nhờ hướng dẫn phân quyền cho nhân viên mới vào nhóm kế toán.",
        "Cần cấu hình thêm email thông báo tự động khi có đơn mới.",
        "Làm sao đổi múi giờ và định dạng tiền tệ VND trong cài đặt?",
        "Muốn tích hợp webhook sang Slack nhưng chưa rõ chỗ nhập token.",
    ],
    "feature_request": [
        "Đề xuất thêm nút lọc báo cáo theo từng chi nhánh.",
        "Mong hệ thống hỗ trợ giao diện dark mode cho đỡ mỏi mắt.",
        "Có thể thêm tính năng xuất file PDF gộp nhiều hóa đơn không?",
        "Góp ý bổ sung cảnh báo trước 3 ngày khi sắp hết hạn hợp đồng.",
    ],
    "security_incident": [
        "Phát hiện IP lạ từ nước ngoài đăng nhập tài khoản admin lúc 2h sáng.",
        "Nghi ngờ lộ API key trên GitHub công khai, cần thu hồi gấp.",
        "Có email giả mạo nội bộ gửi link phishing tới toàn bộ phòng ban.",
    ],
    "unknown": [
        "Cho mình hỏi lịch nghỉ lễ 30/4 của công ty năm nay thế nào?",
        "Nhờ đặt giúp phòng họp tầng 3 chiều mai lúc 14h.",
        "Wifi tầng 2 chỗ bàn mình hôm nay hơi yếu, ai xem giúp với.",
        "Gửi nhầm tin nhắn, bỏ qua giúp mình nhé.",
    ],
}

MULTI_COMBOS = [
    (["login_auth", "bug_crash"], "Đăng nhập SSO xong bị văng lỗi 500 liên tục."),
    (["billing_payment", "bug_crash"], "Bấm thanh toán hóa đơn thì trang bị treo, trừ tiền rồi."),
    (["login_auth", "security_incident"], "Tài khoản bị đổi mật khẩu trái phép và có IP lạ đăng nhập."),
    (["config_setup", "feature_request"], "Muốn cấu hình duyệt 2 cấp nhưng hệ thống chưa có, đề xuất thêm."),
]

def main():
    tax = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    queues = tax["queues"]
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Tạo 80 người dùng để sau này chia group split không bị rò rỉ dữ liệu
    requesters = [f"user_{i:03d}" for i in range(1, 81)]
    start_time = datetime(2026, 1, 1, 8, 0, 0)

    weights = {
        "login_auth": 110,
        "billing_payment": 100,
        "bug_crash": 120,
        "config_setup": 110,
        "feature_request": 70,
        "security_incident": 25,  # nhãn hiếm
        "unknown": 45,            # ngoài phạm vi -> reject/abstain
        "multi": 60,              # đa nhãn
    }

    pool = []
    for k, n in weights.items():
        pool.extend([k] * n)
    random.shuffle(pool)

    rows = []
    for idx, kind in enumerate(pool, start=1):
        created_at = start_time + timedelta(hours=idx * 2, minutes=random.randint(0, 59))
        requester_id = random.choice(requesters)
        noise = random.choice(["", " Gấp ạ.", " Nhờ IT xem sớm.", f" (Mã tham chiếu #{1000+idx})"])

        if kind == "multi":
            labels, text = random.choice(MULTI_COMBOS)
            is_unknown = False
            primary = "security_incident" if "security_incident" in labels else labels[0]
        elif kind == "unknown":
            labels = []
            text = random.choice(TEMPLATES["unknown"])
            is_unknown = True
            primary = "unknown"
        else:
            labels = [kind]
            text = random.choice(TEMPLATES[kind])
            is_unknown = False
            primary = kind

        rows.append({
            "ticket_id": f"TKT-{idx:04d}",
            "requester_id": requester_id,
            "created_at": created_at.isoformat(),
            "text": text + noise,
            "labels": labels,
            "target_queue": queues[primary],
            "is_unknown": is_unknown,
        })

    # Sắp xếp theo thời gian để phục vụ time-split
    rows.sort(key=lambda r: r["created_at"])

    with OUT_PATH.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Đã tạo {len(rows)} tickets tại: {OUT_PATH}")

if __name__ == "__main__":
    main()