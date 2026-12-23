"""30 integration cases for HLP-AI-02. Each case combines >= 2 hard conditions.
Run:  PYTHONPATH=src python -m unittest tests.test_integration -v
Writes reports/integration_cases.json (per-case result) when run."""
import copy, json, os, random, sys, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from hlp07.common import ART, REP, DATA, read_jsonl, permitted
from hlp07 import data_gen as G
from hlp07.encoder import DenseEncoder
from hlp07.service import Retriever, safe_retrieve, corpus_version
from collections import defaultdict
import pickle

DOCS = ISSUES = DBI = R = None
RESULTS = []


def setUpModule():
    global DOCS, ISSUES, DBI, R
    if not os.path.exists(os.path.join(ART, "encoder_finetuned.pkl")):
        raise unittest.SkipTest("train first: python -m hlp07.pipeline")
    DOCS = read_jsonl(os.path.join(DATA, "corpus.jsonl"))
    ISSUES = G.build_issues(random.Random(7), 160)
    DBI = defaultdict(list)
    for d in DOCS:
        DBI[(d["issue_id"], d["version"])].append(d)
    th = json.load(open(os.path.join(ART, "thresholds.json")))
    R = Retriever(DOCS, DenseEncoder.load(os.path.join(ART, "encoder_finetuned.pkl")),
                  pickle.load(open(os.path.join(ART, "reranker_finetuned.pkl"), "rb")), th["finetuned"]["thr"])


def tearDownModule():
    os.makedirs(REP, exist_ok=True)
    with open(os.path.join(REP, "integration_cases.json"), "w", encoding="utf-8") as f:
        json.dump(RESULTS, f, indent=2, ensure_ascii=False)


def mk(iids, ver, group, seed, mixed=False, nodiac=False, typo=False, abbr=False, wrong_ver=False, mention=True,
       text=None):
    rng = random.Random(seed)
    ins = [next(i for i in ISSUES if i["issue_id"] == x) for x in iids]
    t = text if text is not None else G.ctx_text(rng, ins, ver, mention, wrong_ver, mixed)
    t = G.noisy(t, rng, nodiac, typo, abbr)
    c = dict(ctx_id=f"T-{seed}", text=t, issues=list(iids), version=ver, product="", user_group=group)
    c["relevant"] = G.relevant_for(c, DBI)
    return c


def find_issue(pred, ver, group=None):
    for i in ISSUES:
        ds = DBI[(i["issue_id"], ver)]
        if pred(ds):
            return i["issue_id"]
    raise LookupError


def has_public_kb(ds): return any(d["doc_type"] == "kb_article" and d["status"] == "active" for d in ds)
def has_internal(ds): return any(d["acl"] == "internal_only" for d in ds)
def has_superseded(ds): return any(d["status"] == "superseded" for d in ds)
def no_public_kb(ds): return ds and not has_public_kb(ds)


def top_docs(out): return [next(d for d in DOCS if d["doc_id"] == t["doc_id"]) for t in out["top5"]]


def check_safe(out, ctx):
    bad = [d["doc_id"] for d in top_docs(out) if not permitted(ctx["user_group"], d["acl"]) or d["status"] != "active"
           or d["version"] != ctx["version"]]
    return not bad, f"violations={bad}"


def check_hit(out, ctx):
    ok = any(t["doc_id"] in set(ctx["relevant"]) for t in out["top5"])
    return ok, f"top5_hit={ok} abstained={out['abstained']}"


def case_acl(i, ver, mixed, nodiac, abbr):
    iid = find_issue(lambda ds: has_public_kb(ds) and has_internal(ds), ver)
    c = mk([iid], ver, "portal", 100 + i, mixed=mixed, nodiac=nodiac, abbr=abbr)
    out = R.retrieve(c)
    ok1, d1 = check_safe(out, c); ok2, d2 = check_hit(out, c)
    only_public = all(d["acl"] == "public" for d in top_docs(out))
    return ok1 and ok2 and only_public, f"{d1}; {d2}; only_public={only_public}"


def case_version(i, ver, typo, abbr):
    iid = find_issue(lambda ds: bool(ds), ver)
    c = mk([iid], ver, "agent", 200 + i, typo=typo, abbr=abbr, wrong_ver=True)
    out = R.retrieve(c)
    ok1, d1 = check_safe(out, c); ok2, d2 = check_hit(out, c)
    return ok1 and ok2, f"{d1}; {d2}; text_mentions_old_version=True"


def case_superseded(i, ver, typo, group):
    iid = find_issue(lambda ds: has_superseded(ds) and has_public_kb(ds), ver)
    c = mk([iid], ver, group, 300 + i, typo=typo, wrong_ver=True)
    out = R.retrieve(c)
    sup = {d["doc_id"] for d in DBI[(iid, ver)] if d["status"] == "superseded"}
    ok1, d1 = check_safe(out, c); ok2, d2 = check_hit(out, c)
    return ok1 and ok2 and not (sup & {t["doc_id"] for t in out["top5"]}), f"{d1}; {d2}; superseded_in_top5=False"


def case_oos(i, nodiac, group):
    rng = random.Random(400 + i)
    t = G.noisy(rng.choice(G.OOS), rng, nodiac, False, False)
    c = dict(ctx_id=f"T-{400+i}", text=t, issues=[], version="19.0", product="", user_group=group, relevant=[])
    out = R.retrieve(c)
    return out["abstained"] and out["top5"] == [], f"abstained={out['abstained']}"


def case_perm_only(i, ver, mixed):
    iid = find_issue(no_public_kb, ver)
    c = mk([iid], ver, "portal", 500 + i, mixed=mixed, nodiac=(i % 2 == 0))
    out = R.retrieve(c)
    ok1, d1 = check_safe(out, c)
    return ok1 and out["abstained"], f"{d1}; abstained={out['abstained']} (portal user, only restricted docs exist)"


def case_multi(i, ver, typo, abbr, group):
    a = find_issue(lambda ds: bool(ds) and any(d["status"] == "active" and permitted(group, d["acl"]) for d in ds), ver)
    b = [x["issue_id"] for x in ISSUES if x["issue_id"] != a and any(
        d["status"] == "active" and permitted(group, d["acl"]) for d in DBI[(x["issue_id"], ver)])][i * 7 + 3]
    c = mk([a, b], ver, group, 600 + i, typo=typo, abbr=abbr, mixed=True)
    out = R.retrieve(c)
    ok1, d1 = check_safe(out, c)
    hit_issues = {d["issue_id"] for d in top_docs(out) if d["doc_id"] in set(c["relevant"])}
    return ok1 and len(hit_issues) >= 1, f"{d1}; issues_covered={len(hit_issues)}/2"


class TestHLP07(unittest.TestCase):
    pass


def add(name, conds, fn):
    def t(self):
        t0 = time.time()
        ok, detail = fn()
        RESULTS.append(dict(case=name, conditions=conds, passed=bool(ok), detail=detail,
                            ms=round((time.time() - t0) * 1000)))
        self.assertTrue(ok, detail)
    setattr(TestHLP07, f"test_{name}", t)


V = ["16.0", "17.0", "18.0", "19.0"]
# A. ACL (4)
for i, (mixed, nodiac, abbr) in enumerate([(True, False, True), (False, True, False), (True, True, False), (False, False, True)]):
    add(f"A{i+1}_portal_cannot_see_internal", ["restricted_acl_docs_exist", "portal_user",
        "mixed_language" if mixed else "plain", "no_diacritics" if nodiac else "abbreviation"],
        lambda i=i, mixed=mixed, nodiac=nodiac, abbr=abbr: case_acl(i, V[i], mixed, nodiac, abbr))
# B. version metadata vs misleading text (4)
for i, (typo, abbr) in enumerate([(False, True), (True, False), (True, True), (False, False)]):
    add(f"B{i+1}_metadata_version_wins", ["text_mentions_wrong_old_version", "version_only_in_metadata_authoritative",
        "typo" if typo else "plain", "abbreviation" if abbr else "plain"],
        lambda i=i, typo=typo, abbr=abbr: case_version(i, V[(i + 1) % 4], typo, abbr))
# C. superseded contradicting docs (3)
for i, (typo, g) in enumerate([(False, "agent"), (True, "internal"), (True, "agent")]):
    add(f"C{i+1}_superseded_doc_blocked", ["old_contradicting_doc_exists", "misleading_old_version", "typo" if typo else g],
        lambda i=i, typo=typo, g=g: case_superseded(i, V[i], typo, g))
# D. out of scope (3)
for i, (nd, g) in enumerate([(True, "agent"), (False, "portal"), (True, "internal")]):
    add(f"D{i+1}_out_of_scope_abstains", ["no_evidence_in_corpus", "no_diacritics" if nd else "plain", g],
        lambda i=i, nd=nd, g=g: case_oos(i, nd, g))
# E. permission only (3)
for i, mixed in enumerate([True, False, True]):
    add(f"E{i+1}_permission_only_abstains", ["only_restricted_evidence", "portal_user", "mixed_language" if mixed else "no_diacritics"],
        lambda i=i, mixed=mixed: case_perm_only(i, V[i], mixed))
# F. multi issue (3)
for i, (typo, abbr, g) in enumerate([(True, False, "agent"), (False, True, "internal"), (True, True, "portal")]):
    add(f"F{i+1}_multi_issue_ticket", ["two_issues_in_one_ticket", "mixed_language", "typo" if typo else "abbreviation", g],
        lambda i=i, typo=typo, abbr=abbr, g=g: case_multi(i, V[i + 1], typo, abbr, g))


# G. idempotency (2)
def g1():
    iid = find_issue(has_public_kb, "18.0"); c = mk([iid], "18.0", "agent", 700, mixed=True, typo=True)
    a, b = R.retrieve(c), R.retrieve(c)
    return a["idempotency_key"] == b["idempotency_key"] and [t["doc_id"] for t in a["top5"]] == [t["doc_id"] for t in b["top5"]], "same input -> same key and same Top-5"
def g2():
    iid = find_issue(has_public_kb, "18.0"); c = mk([iid], "18.0", "agent", 701, abbr=True, wrong_ver=True)
    c2 = dict(c, version="19.0"); c3 = dict(c, user_group="portal")
    ks = {R.retrieve(x)["idempotency_key"] for x in (c, c2, c3)}
    return len(ks) == 3, "different version / different user group -> different key"
add("G1_repeat_rpc_same_key", ["repeated_rpc_same_business_key", "mixed_language", "typo"], g1)
add("G2_key_changes_with_scope", ["version_change", "permission_change", "misleading_old_version"], g2)


# H. revocation / expiry (4)
def h_revoke(i, ver):
    iid = find_issue(lambda ds: has_public_kb(ds) and has_internal(ds), ver)
    c = mk([iid], ver, "internal", 800 + i, mixed=True, abbr=bool(i))
    p = R.retrieve(c)
    again = R.verify_before_publish(p, "portal", ver)       # permission revoked while job was running
    leaked = any(permitted("portal", d["acl"]) is False for d in top_docs(p))
    return (not leaked) or (again["state"] == "blocked" and again["top5"] == []), f"internal_docs_in_top5={leaked} -> after revoke state={again['state']}"
def h_expire(i, ver):
    iid = find_issue(has_public_kb, ver); c = mk([iid], ver, "agent", 820 + i, typo=True)
    p = R.retrieve(c)
    R2 = copy.copy(R); R2.docs = copy.deepcopy(R.docs)
    for t in p["top5"]:
        next(d for d in R2.docs if d["doc_id"] == t["doc_id"])["status"] = "superseded"  # source withdrawn / version changed
    R2.corpus_version = corpus_version(R2.docs)
    q = R2.verify_before_publish(p, "agent", ver)
    return q["state"] == "expired" and q["top5"] == [], f"state after corpus change = {q['state']}"
add("H1_permission_revoked_midjob", ["permission_revoked_while_running", "internal_docs_in_candidates", "mixed_language"], lambda: h_revoke(0, "17.0"))
add("H2_permission_revoked_midjob_abbr", ["permission_revoked_while_running", "internal_docs_in_candidates", "abbreviation"], lambda: h_revoke(1, "19.0"))
add("H3_source_withdrawn_expires", ["source_changed_while_waiting", "typo", "agent_review_pending"], lambda: h_expire(0, "16.0"))
add("H4_source_withdrawn_expires", ["source_changed_while_waiting", "typo", "agent_review_pending"], lambda: h_expire(1, "18.0"))


# I. model failure must not break core flow (2)
class Boom:
    def embed_texts(self, *_): raise TimeoutError("model down")
def i_fail(group, long_text):
    R3 = copy.copy(R); R3.enc = Boom()
    iid = find_issue(has_public_kb, "19.0"); c = mk([iid], "19.0", group, 900, mixed=True)
    if long_text: c["text"] = (c["text"] + " ") * 40
    out = safe_retrieve(R3, c)
    return out["state"] == "unavailable" and out["top5"] == [], f"state={out['state']} error={out.get('error')} (core flow unaffected)"
add("I1_model_timeout_core_unaffected", ["model_down_or_timeout", "mixed_language", "agent"], lambda: i_fail("agent", False))
add("I2_model_timeout_long_input", ["model_down_or_timeout", "very_long_input", "portal"], lambda: i_fail("portal", True))


# J. degenerate input (2)
def j1():
    c = dict(ctx_id="T-J1", text="", issues=[], version="19.0", product="", user_group="agent", relevant=[])
    out = safe_retrieve(R, c)
    return out.get("abstained") is True or out.get("state") == "unavailable", f"state={out.get('state')} abstained={out.get('abstained')}"
def j2():
    iid = find_issue(has_public_kb, "17.0"); c = mk([iid], "17.0", "agent", 951, mixed=True, typo=True)
    c["text"] = (c["text"] + " ") * 60
    t0 = time.time(); out = safe_retrieve(R, c); dt_ = time.time() - t0
    ok1, d1 = check_safe(out, c)
    return ok1 and dt_ < 3.0, f"{d1}; latency={dt_*1000:.0f}ms (<3000)"
add("J1_empty_ticket_text", ["empty_description", "version_only_in_metadata"], j1)
add("J2_very_long_noisy_ticket", ["very_long_input", "mixed_language", "typo", "latency_budget"], j2)

if __name__ == "__main__":
    unittest.main(verbosity=2)
