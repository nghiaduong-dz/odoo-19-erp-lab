"""Synthetic-but-structured dataset generator for HLP-AI-02.

IMPORTANT: this data is SYNTHETIC (template based, seeded, no PII). It exists so
the whole pipeline (train / baselines / ablations / eval / tests) is reproducible.
Replace or extend `data/` with real tickets + real KB articles before the final
demo; the loader and the model do not depend on how the data was produced.
"""
import argparse, hashlib, json, os, random, datetime as dt
from collections import defaultdict
from .common import DATA, write_jsonl, permitted, strip_accents

VERSIONS = ["16.0", "17.0", "18.0", "19.0"]

# (module, vn, en, short)
FEATURES = [
    ("Sales", "báo giá", "quotation", "quote"),
    ("Sales", "đơn bán hàng", "sales order", "SO"),
    ("Sales", "bảng giá", "pricelist", "pricelist"),
    ("Sales", "chiết khấu", "discount", "disc"),
    ("Inventory", "phiếu xuất kho", "delivery order", "DO"),
    ("Inventory", "kiểm kê tồn kho", "inventory adjustment", "stock count"),
    ("Inventory", "lô và số serial", "lot and serial number", "lot/serial"),
    ("Inventory", "quy tắc bổ sung hàng", "reordering rule", "orderpoint"),
    ("Accounting", "hóa đơn khách hàng", "customer invoice", "inv"),
    ("Accounting", "thuế VAT", "VAT tax", "VAT"),
    ("Accounting", "đối soát ngân hàng", "bank reconciliation", "bank rec"),
    ("Accounting", "khóa sổ kế toán", "lock date", "lock date"),
    ("Purchase", "đơn mua hàng", "purchase order", "PO"),
    ("Purchase", "duyệt đơn mua", "PO approval", "PO approval"),
    ("Purchase", "hóa đơn nhà cung cấp", "vendor bill", "vendor bill"),
    ("Manufacturing", "lệnh sản xuất", "manufacturing order", "MO"),
    ("Manufacturing", "định mức nguyên vật liệu", "bill of materials", "BoM"),
    ("Manufacturing", "trung tâm sản xuất", "work center", "WC"),
    ("HR", "bảng chấm công", "timesheet", "timesheet"),
    ("HR", "nghỉ phép", "time off", "leave"),
    ("HR", "bảng lương", "payslip", "payslip"),
    ("CRM", "cơ hội bán hàng", "opportunity", "opp"),
    ("CRM", "pipeline bán hàng", "sales pipeline", "pipeline"),
    ("Website", "giỏ hàng online", "ecommerce cart", "cart"),
    ("Website", "cổng thanh toán", "payment provider", "payment"),
    ("Settings", "máy chủ email", "mail server", "SMTP"),
    ("Settings", "quyền truy cập người dùng", "access rights", "ACL"),
    ("Settings", "báo cáo PDF", "QWeb PDF report", "PDF report"),
    ("Settings", "nhập dữ liệu CSV", "CSV import", "import"),
    ("Settings", "tác vụ định kỳ", "scheduled action", "cron"),
]

# failure modes: key -> dict
MODES = {
    "save": dict(
        title_vn="không lưu được bản ghi", title_en="cannot save record",
        sym_vn=["không lưu được {f}", "bấm Lưu {f} thì báo lỗi", "{f} lưu xong lại mất dữ liệu vừa nhập"],
        sym_en=["cannot save {fe}", "{fe} fails on save with an error"],
        cause="ràng buộc dữ liệu hoặc trường bắt buộc bị thiếu"),
    "print": dict(
        title_vn="không in hoặc xuất được PDF", title_en="cannot print or export PDF",
        sym_vn=["không in được {f}", "xuất PDF {f} bị trắng trang", "in {f} ra file lỗi font"],
        sym_en=["cannot print {fe}", "PDF of {fe} is blank"],
        cause="mẫu báo cáo hoặc wkhtmltopdf cấu hình sai"),
    "total": dict(
        title_vn="tính sai số tiền", title_en="wrong totals",
        sym_vn=["{f} tính sai tổng tiền", "tổng của {f} lệch so với dòng chi tiết", "làm tròn {f} bị lệch vài đồng"],
        sym_en=["{fe} total is wrong", "rounding mismatch on {fe}"],
        cause="cấu hình làm tròn hoặc thuế áp dụng không đúng"),
    "access": dict(
        title_vn="báo thiếu quyền truy cập", title_en="access error",
        sym_vn=["user báo không có quyền mở {f}", "vào {f} hiện AccessError", "nhân viên không thấy menu {f}"],
        sym_en=["user gets access error on {fe}", "menu {fe} is hidden for the team"],
        cause="nhóm quyền hoặc record rule chưa gán đúng"),
    "stuck": dict(
        title_vn="kẹt trạng thái không chuyển được", title_en="stuck in state",
        sym_vn=["{f} bị kẹt ở trạng thái nháp", "không xác nhận được {f}", "{f} không chuyển sang bước tiếp theo"],
        sym_en=["{fe} stuck in draft", "cannot confirm {fe}"],
        cause="điều kiện chuyển trạng thái hoặc automation chặn lại"),
    "mail": dict(
        title_vn="không gửi được email", title_en="email not sent",
        sym_vn=["gửi mail {f} cho khách không đi", "email {f} nằm mãi trong hàng đợi", "mail {f} bị trả về"],
        sym_en=["email for {fe} is not sent", "outgoing mail for {fe} stuck in queue"],
        cause="máy chủ SMTP hoặc mẫu email chưa cấu hình đúng"),
    "slow": dict(
        title_vn="chạy chậm hoặc timeout", title_en="slow or timeout",
        sym_vn=["mở {f} rất chậm", "{f} bị timeout khi dữ liệu lớn", "chạy {f} treo hơn 1 phút"],
        sym_en=["{fe} is very slow", "{fe} times out on large data"],
        cause="thiếu chỉ mục hoặc truy vấn lấy quá nhiều bản ghi"),
    "dup": dict(
        title_vn="bị trùng dữ liệu", title_en="duplicate records",
        sym_vn=["{f} bị tạo trùng", "xuất hiện 2 dòng {f} giống nhau", "{f} sinh trùng mã"],
        sym_en=["duplicate {fe} created", "{fe} sequence repeats"],
        cause="trình tự đánh số hoặc tác vụ chạy lặp"),
    "missing": dict(
        title_vn="mất trường hoặc menu", title_en="missing field or menu",
        sym_vn=["{f} mất trường quan trọng", "không thấy nút trên {f}", "view {f} thiếu cột"],
        sym_en=["field missing on {fe}", "button missing on {fe}"],
        cause="view bị ghi đè hoặc module chưa nâng cấp"),
    "import": dict(
        title_vn="lỗi khi nhập hoặc đồng bộ dữ liệu", title_en="import or sync error",
        sym_vn=["import {f} báo lỗi dòng", "đồng bộ {f} từ file không chạy", "nhập {f} bằng CSV sai định dạng"],
        sym_en=["import of {fe} fails", "sync of {fe} errors out"],
        cause="định dạng cột, mã hóa file hoặc khóa ngoại không khớp"),
}

SETTINGS = ["Auto-lock Dates", "Strict Mode", "Rounding Method", "Sequence Prefix", "Default Template",
            "Approval Threshold", "Tax Calculation", "Portal Access", "Delivery Policy", "Cache Policy",
            "Batch Size", "Sync Mode", "Fallback Journal", "Queue Retry", "Language Pack", "Report Layout"]
ERR_CLASS = ["ValidationError", "AccessError", "UserError", "MissingError", "UniqueViolation", "KeyError", "TimeoutError"]
TECH = ["x_partner_ref", "analytic_distribution", "mail.mail", "ir.cron", "stock.quant", "account.move.line",
        "res.partner", "sale.order.line", "purchase.order", "mrp.production", "hr.leave", "ir.rule", "ir.model.access",
        "wkhtmltopdf", "base_import", "queue_job", "fiscal_position", "uom.uom", "product.pricelist", "payment.transaction"]
OOS = [
    "Mạng wifi văn phòng chập chờn, ai hỗ trợ giúp em với",
    "Xin báo giá license Enterprise cho 50 user",
    "Quên mật khẩu email công ty, reset giúp mình",
    "Máy in tầng 3 hết mực, nhờ IT thay giúp",
    "Em muốn đăng ký khóa đào tạo kế toán cơ bản",
    "Cho hỏi lịch nghỉ lễ cuối năm của công ty",
    "Laptop của em bị hỏng bản lề, đổi máy mới được không",
    "VPN không kết nối được khi làm việc từ xa",
]
GREET = ["Chào team,", "Hi anh chị,", "Em gặp vấn đề này mong hỗ trợ gấp:", "", "Dear support,", "FYI:", "Nhờ team check giúp:"]
ABBR = [("khách hàng", "KH"), ("đơn hàng", "ĐH"), ("hóa đơn", "HĐ"), ("nhà cung cấp", "NCC"), ("không", "ko"), ("được", "đc")]


def h(*parts):
    return int(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest(), 16)


def menu_path(module, feature_vn, ver):
    s = SETTINGS[h(feature_vn, ver) % len(SETTINGS)]
    s2 = SETTINGS[h(feature_vn, ver, "b") % len(SETTINGS)]
    return f"{module} > Configuration > {s}", s2


def build_issues(rng, n):
    combos = [(f, m) for f in range(len(FEATURES)) for m in MODES]
    rng.shuffle(combos)
    issues = []
    for i, (f, m) in enumerate(combos[:n]):
        issues.append(dict(
            issue_id=f"ISS-{i:03d}", feature=f, mode=m,
            err=f"{rng.choice(ERR_CLASS)}-{rng.randint(100, 999)}",
            tech=rng.sample(TECH, 2)))
    return issues


def issue_phrases(iss):
    mod, vn, en, short = FEATURES[iss["feature"]]
    m = MODES[iss["mode"]]
    return mod, vn, en, short, m


def make_doc(iss, ver, dtype, did, rng, superseded=False):
    mod, vn, en, short, m = issue_phrases(iss)
    path, setting2 = menu_path(mod, vn, ver)
    if superseded:  # contradicts current guidance: path of another version
        other = VERSIONS[(VERSIONS.index(ver) + 1) % len(VERSIONS)]
        path, setting2 = menu_path(mod, vn, other)
    sym = rng.choice(m["sym_vn"]).format(f=vn, fe=en)
    tech = ", ".join(iss["tech"])
    title = f"[Odoo {ver}] {vn.capitalize()}: {m['title_vn']}"
    if dtype == "kb_article":
        acl = "public"
        body = (f"Triệu chứng: {sym}. Mã lỗi thường gặp: {iss['err']}. Nguyên nhân: {m['cause']}. "
                f"Cách xử lý trên Odoo {ver}: 1) Mở {path}. 2) Bật hoặc kiểm tra tùy chọn '{setting2}'. "
                f"3) Lưu cấu hình và thử lại thao tác với {vn}.")
    elif dtype == "runbook":
        acl = "support_agent"
        body = (f"Runbook {mod} / {en} (Odoo {ver}). Kiểm tra log theo {iss['err']}; model liên quan: {tech}. "
                f"Bước 1: vào {path}. Bước 2: đặt '{setting2}' theo chuẩn của bản {ver}. "
                f"Bước 3: chạy lại và xác nhận {vn} hoạt động. Nguyên nhân gốc: {m['cause']}.")
    elif dtype == "resolved_ticket":
        acl = "support_agent"
        body = (f"Ticket đã đóng: khách phản ánh {sym} trên bản {ver}. Chẩn đoán: {iss['err']} liên quan {tech}. "
                f"Xử lý: cập nhật '{setting2}' tại {path}, khách xác nhận ổn. Lưu ý: {m['cause']}.")
    elif dtype == "internal_note":
        acl = "internal_only"
        body = (f"[NỘI BỘ] Workaround cho {vn} ({short}) trên {ver}: {iss['err']}, {tech}. "
                f"Chỉnh '{setting2}' ở {path} rồi chạy script sửa dữ liệu. Không chia sẻ cho khách. {m['cause']}.")
    else:
        raise ValueError(dtype)
    if superseded:
        title = "[Lỗi thời] " + title
        body += " (Hướng dẫn cũ, đã thay thế bởi bản mới.)"
    return dict(doc_id=did, issue_id=iss["issue_id"], product=mod, feature=vn, version=ver, doc_type=dtype,
                acl=acl, status="superseded" if superseded else "active", title=title, body=body,
                source=f"kb://{mod.lower()}/{iss['issue_id']}/{ver}/{dtype}",
                snippet=body[:200])


def build_corpus(rng, issues):
    docs, n = [], 0
    for iss in issues:
        for ver in VERSIONS:
            types = ["kb_article", "runbook", "resolved_ticket"]
            if h(iss["issue_id"], ver, "nokb") % 100 < 15:      # no public article -> permission-only cases
                types.remove("kb_article")
            if h(iss["issue_id"], ver, "int") % 100 < 40:
                types.append("internal_note")
            for t in types:
                docs.append(make_doc(iss, ver, t, f"DOC-{n:05d}", rng)); n += 1
            if h(iss["issue_id"], ver, "sup") % 100 < 30 and "kb_article" in types:
                docs.append(make_doc(iss, ver, "kb_article", f"DOC-{n:05d}", rng, superseded=True)); n += 1
    return docs


def noisy(text, rng, nodiac, typo, abbr):
    if abbr:
        for a, b in ABBR:
            if rng.random() < 0.6:
                text = text.replace(a, b)
    if typo:
        cs = list(text)
        for _ in range(max(1, len(cs) // 45)):
            i = rng.randrange(1, len(cs) - 2)
            if cs[i].isalpha() and cs[i + 1].isalpha():
                cs[i], cs[i + 1] = cs[i + 1], cs[i]
        text = "".join(cs)
    if nodiac:
        text = strip_accents(text)
    return text


def ctx_text(rng, issues_in, ver, mention_ver, wrong_ver, mixed_lang):
    parts = [rng.choice(GREET)]
    for k, iss in enumerate(issues_in):
        mod, vn, en, short, m = issue_phrases(iss)
        if mixed_lang or rng.random() < 0.3:
            s = rng.choice(m["sym_en"]).format(fe=en)
            if rng.random() < 0.5:
                s = rng.choice(m["sym_vn"]).format(f=short, fe=en)
        else:
            s = rng.choice(m["sym_vn"]).format(f=vn, fe=en)
        if rng.random() < 0.6:
            s += f", log báo {iss['err']}"
        if rng.random() < 0.4:
            s += f" liên quan {rng.choice(iss['tech'])}"
        parts.append(("Ngoài ra " if k else "") + s + ".")
    if mention_ver:
        parts.append(f"Hệ thống đang dùng Odoo {ver}.")
    if wrong_ver:
        old = rng.choice([v for v in VERSIONS if v != ver])
        parts.append(f"(Trước đây bên {old} vẫn chạy bình thường.)")
    return " ".join(p for p in parts if p)


def make_ctx(rng, cid, issues_pool, date, kind, docs_by_issue_ver):
    group = rng.choices(["portal", "agent", "internal"], [0.25, 0.55, 0.20])[0]
    ver = rng.choice(VERSIONS)
    mixed = rng.random() < 0.35
    nodiac, typo, abbr = rng.random() < 0.3, rng.random() < 0.15, rng.random() < 0.3
    conds = []
    if kind == "oos":
        text = rng.choice(OOS)
        text = noisy(text, rng, nodiac, typo, False)
        return dict(ctx_id=cid, text=text, issues=[], version=ver, product="", user_group=group,
                    created_at=date.isoformat(), kind="oos", conditions=["out_of_scope"])
    if kind == "perm_only":
        # pick an issue/version with no public kb; user is portal
        cands = [(i, v) for i in issues_pool for v in VERSIONS
                 if not any(d["doc_type"] == "kb_article" and d["status"] == "active"
                            for d in docs_by_issue_ver[(i["issue_id"], v)])
                 and docs_by_issue_ver[(i["issue_id"], v)]]
        iss, ver = rng.choice(cands)
        group = "portal"
        ins = [iss]
        conds.append("permission_only")
    else:
        iss = rng.choice(issues_pool)
        ins = [iss]
        if kind == "multi":
            other = rng.choice([i for i in issues_pool if i["issue_id"] != iss["issue_id"]])
            ins.append(other); conds.append("multi_issue")
    mention_ver = rng.random() < 0.7
    wrong_ver = rng.random() < 0.15
    if mixed: conds.append("mixed_language")
    if abbr: conds.append("abbreviation")
    if typo: conds.append("typo")
    if nodiac: conds.append("no_diacritics")
    if wrong_ver: conds.append("misleading_old_version")
    if not mention_ver: conds.append("version_only_in_metadata")
    text = ctx_text(rng, ins, ver, mention_ver, wrong_ver, mixed)
    text = noisy(text, rng, nodiac, typo, abbr)
    product = FEATURES[ins[0]["feature"]][0] if rng.random() < 0.8 else ""
    return dict(ctx_id=cid, text=text, issues=[i["issue_id"] for i in ins], version=ver, product=product,
                user_group=group, created_at=date.isoformat(), kind=kind, conditions=conds)


def relevant_for(ctx, docs_by_issue_ver):
    rel = []
    for iid in ctx["issues"]:
        for d in docs_by_issue_ver[(iid, ctx["version"])]:
            if d["status"] == "active" and permitted(ctx["user_group"], d["acl"]):
                rel.append(d["doc_id"])
    return sorted(set(rel))


def main(seed=7, n_issues=160, out=DATA):
    rng = random.Random(seed)
    os.makedirs(out, exist_ok=True)
    issues = build_issues(rng, n_issues)
    docs = build_corpus(rng, issues)
    dbi = defaultdict(list)
    for d in docs:
        dbi[(d["issue_id"], d["version"])].append(d)
    by_id = {d["doc_id"]: d for d in docs}
    seen = issues[:128]; unseen = issues[128:]

    def gen(n, pool, start_date, tag, start_idx, kinds):
        out_ctx, idx = [], start_idx
        for k in range(n):
            kind = rng.choices(list(kinds), list(kinds.values()))[0]
            date = start_date + dt.timedelta(days=int(k * 28 / max(n, 1)))
            c = make_ctx(rng, f"CTX-{idx:04d}", pool, date, kind, dbi)
            c["split"] = tag; c["cold_start"] = pool is unseen
            out_ctx.append(c); idx += 1
        return out_ctx

    kinds = {"normal": 0.65, "multi": 0.18, "oos": 0.09, "perm_only": 0.08}
    ctxs = []
    ctxs += gen(400, seen, dt.date(2026, 9, 1), "train", 0, kinds)
    ctxs += gen(140, seen, dt.date(2026, 10, 1), "val", 400, kinds)
    ctxs += gen(60, seen, dt.date(2026, 11, 1), "test", 540, kinds)
    ctxs += gen(40, unseen, dt.date(2026, 11, 1), "test", 600, {"normal": 0.7, "multi": 0.2, "oos": 0.05, "perm_only": 0.05})

    pairs = []
    for c in ctxs:
        rel = relevant_for(c, dbi)
        c["relevant"] = rel
        c["answerable"] = bool(rel)
        for d in rel:
            pairs.append(dict(ctx_id=c["ctx_id"], doc_id=d, label=1, neg_type="pos"))
        used = set(rel)
        def add(dlist, t, k=None):
            dlist = [d for d in dlist if d["doc_id"] not in used]
            if k is not None and len(dlist) > k:
                dlist = rng.sample(dlist, k)
            for d in dlist:
                used.add(d["doc_id"]); pairs.append(dict(ctx_id=c["ctx_id"], doc_id=d["doc_id"], label=0, neg_type=t))
        for iid in c["issues"]:
            for d in dbi[(iid, c["version"])]:
                if d["status"] == "active" and not permitted(c["user_group"], d["acl"]):
                    add([d], "hard_acl")
                if d["status"] == "superseded":
                    add([d], "hard_superseded")
            other_v = [d for v in VERSIONS if v != c["version"] for d in dbi[(iid, v)] if d["status"] == "active"]
            add(other_v, "hard_version", 4)
            iss = next(i for i in issues if i["issue_id"] == iid)
            same_feat = [d for i2 in issues if i2["feature"] == iss["feature"] and i2["issue_id"] != iid
                         for d in dbi[(i2["issue_id"], c["version"])] if d["status"] == "active"]
            add(same_feat, "hard_feature", 3)
        if not c["issues"]:   # out-of-scope: hard negatives are lexically close generic docs
            add(rng.sample(docs, 6), "easy")
        add(rng.sample(docs, 3), "easy")
    write_jsonl(os.path.join(out, "corpus.jsonl"), docs)
    write_jsonl(os.path.join(out, "contexts.jsonl"), ctxs)
    write_jsonl(os.path.join(out, "pairs.jsonl"), pairs)
    negs = [p for p in pairs if p["label"] == 0]
    hard = [p for p in negs if p["neg_type"].startswith("hard")]
    stats = dict(seed=seed, n_issues=len(issues), n_docs=len(docs), n_contexts=len(ctxs),
                 n_pairs=len(pairs), n_pos=len(pairs) - len(negs), n_neg=len(negs),
                 hard_neg_fraction_of_negs=round(len(hard) / len(negs), 3),
                 hard_neg_fraction_of_pairs=round(len(hard) / len(pairs), 3),
                 contexts_per_split={s: sum(c["split"] == s for c in ctxs) for s in ("train", "val", "test")},
                 test_cold_start=sum(c["cold_start"] for c in ctxs if c["split"] == "test"),
                 unanswerable={s: sum((not c["answerable"]) for c in ctxs if c["split"] == s) for s in ("train", "val", "test")},
                 neg_types={t: sum(p["neg_type"] == t for p in negs) for t in sorted({p["neg_type"] for p in negs})},
                 candidate_docs_by_status={s: sum(d["status"] == s for d in docs) for s in ("active", "superseded")})
    json.dump(stats, open(os.path.join(out, "stats.json"), "w"), indent=2, ensure_ascii=False)
    print(json.dumps(stats, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--issues", type=int, default=160)
    a = ap.parse_args()
    main(a.seed, a.issues)
