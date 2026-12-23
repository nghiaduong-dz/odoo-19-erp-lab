"""Thin, Odoo-free adapter. TV1/TV2/TV4 call this from erp.helpdesk.ticket / erp.helpdesk.ai.proposal.
Field names marked TODO(G0) must be aligned with the schema the group agrees at G0."""
from .service import Retriever, safe_retrieve

GROUP_MAP = {            # TODO(G0): map real res.groups xml ids -> ACL tier used by the corpus
    "erp_helpdesk_student.group_student": "portal",
    "base.group_portal": "portal",
    "erp_helpdesk_student.group_agent": "agent",   # TODO(G0): does this group exist?
    "base.group_user": "internal",
}


def user_tier(xml_ids):
    order = ["internal", "agent", "portal"]
    tiers = {GROUP_MAP[g] for g in xml_ids if g in GROUP_MAP}
    return next((t for t in order if t in tiers), "portal")      # least privilege by default


def ticket_to_context(ticket, user_group_xml_ids, product_version):
    """ticket: dict from erp.helpdesk.ticket.read(); product_version e.g. '19.0' (TODO(G0): which field holds it)."""
    return dict(ctx_id=str(ticket["id"]), text=f"{ticket.get('name', '')} {ticket.get('description', '')}".strip(),
                version=product_version, product=ticket.get("service_module", ""),
                user_group=user_tier(user_group_xml_ids))


def proposal_vals(result, ticket_id):
    """Map retrieve() output -> values for erp.helpdesk.ai.proposal (TODO(G0): final field names)."""
    return dict(ticket_id=ticket_id, task="HLP-AI-02", idempotency_key=result["idempotency_key"],
                model_version=result["model_version"], corpus_version=result.get("corpus_version"),
                state="expired" if result["state"] == "expired" else "draft",
                abstained=result["abstained"], payload=result["top5"])
