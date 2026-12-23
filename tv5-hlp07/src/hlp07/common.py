import json, re, unicodedata, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(ROOT, "data")
ART = os.path.join(ROOT, "artifacts")
REP = os.path.join(ROOT, "reports")

_TOK = re.compile(r"[a-z0-9_.\-]+")


def strip_accents(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def norm(s: str) -> str:
    return strip_accents(s).lower()


def tokens(s: str):
    return [t.strip(".-") for t in _TOK.findall(norm(s)) if t.strip(".-")]


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ACL model: which user groups may read a document
ACL_ALLOW = {
    "public": {"portal", "agent", "internal"},
    "support_agent": {"agent", "internal"},
    "internal_only": {"internal"},
}


def permitted(user_group: str, doc_acl: str) -> bool:
    return user_group in ACL_ALLOW.get(doc_acl, set())


def is_valid_doc(doc: dict, ctx_version: str) -> bool:
    return doc["status"] == "active" and doc["version"] == ctx_version
