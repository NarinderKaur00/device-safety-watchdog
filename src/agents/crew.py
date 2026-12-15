"""
Phase 3 — the AI agent crew (the heart of the project).

A team of specialized AI agents investigates ONE hospital device and decides
whether it is dangerous (recalled). Each agent is the local LLM given a role.

The flow:

    device
      │
      ▼
   Intake        → turn the device into good search queries
      │
      ▼
   Investigator  → use RAG to pull the most relevant real recalls (evidence)
      │
      ▼
   Risk          → judge how serious, using the FDA recall class
      │
      ▼
   Regulatory    → decide the ACTION + cite the exact recalls (with guardrails)
      │
      ▼
   Critic        → review the work; if weak, send it BACK (self-correction loop)
      │
      ▼
   final verdict  (+ a full trace of every step, for the UI)

Guardrail: the Regulatory agent may only raise an ALERT when the evidence truly
matches THIS device (same maker/product). A loose manufacturer-wide match is not
enough — this is what prevents false alarms.
"""
from __future__ import annotations

import json
import operator
from functools import lru_cache
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, StateGraph

from src.agents.llm import chat_json, chat_with_tools
from src.agents.tools import (
    ADVERSE_EVENTS_SCHEMA,
    SEARCH_RECALLS_SCHEMA,
    get_adverse_event_trend,
)
from src.rag.vector_store import search

MAX_REVISIONS = 2  # how many times the Critic may send the work back


# ---------------------------------------------------------------------------
# Agent 1 — Intake: normalise the device into search queries
# ---------------------------------------------------------------------------
def intake_agent(state: dict[str, Any]) -> dict[str, Any]:
    device = state["device"]
    system = (
        "You are a hospital biomedical-engineering assistant. "
        "Given a medical device, produce short search queries to find FDA safety "
        "recalls about it. Respond ONLY as JSON: "
        '{"queries": ["...", "..."], "summary": "one short sentence"}'
    )
    user = (
        f"Device: {device['device_name']}\n"
        f"Manufacturer: {device['manufacturer']}\n"
        f"Model: {device.get('model', '')}\n\n"
        "Give 2-3 queries that would surface recalls for this exact device."
    )
    out = chat_json(system, user)
    queries = out.get("queries") or [f"{device['manufacturer']} {device['device_name']}"]
    return {"queries": queries, "intake_summary": out.get("summary", "")}


# ---------------------------------------------------------------------------
# Agent 2 — Investigator: pull real recall evidence via RAG
# ---------------------------------------------------------------------------
def investigator_agent(state: dict[str, Any], top_k: int = 5) -> dict[str, Any]:
    """
    Tool-calling agent: the LLM decides which searches to run via the
    search_recalls tool (genuine function calling). We capture the full records
    it retrieves, then deterministically label and rank them. A fallback search
    guarantees we always have evidence even if tool-calling misfires.
    """
    device = state["device"]
    collected: dict[str, dict] = {}

    def _collect(rec: dict) -> None:
        key = rec.get("recall_number") or rec.get("product", "")[:40]
        if key not in collected or rec["score"] > collected[key]["score"]:
            collected[key] = rec

    # The real tool the LLM calls. It records full records and returns a compact
    # view to the model.
    def search_recalls(query: str, limit: int = top_k) -> list[dict]:
        compact = []
        for rec in search(query, limit=limit):
            _collect(rec)
            compact.append({
                "recall_number": rec.get("recall_number"),
                "product": rec.get("product", "")[:70],
                "firm": rec.get("firm", ""),
                "classification": rec.get("classification"),
                "status": rec.get("status"),
            })
        return compact

    system = (
        "You are a medical-device safety investigator. Use the search_recalls tool "
        "to find FDA recalls that could affect the given device. Run 1-2 focused "
        "queries (device name and manufacturer). Then stop and give a one-line summary."
    )
    user = (f"Device: {device['device_name']} by {device['manufacturer']} "
            f"(model {device.get('model', '')}). Find any recalls affecting it.")

    tool_log: list[dict] = []
    try:
        _, tool_log = chat_with_tools(
            system, user,
            tools=[SEARCH_RECALLS_SCHEMA, ADVERSE_EVENTS_SCHEMA],
            tool_functions={"search_recalls": search_recalls,
                            "get_adverse_event_trend": get_adverse_event_trend},
        )
    except Exception:  # noqa: BLE001
        tool_log = []

    # Fallback: if the LLM didn't search usefully, do it deterministically.
    if not collected:
        for q in [f"{device['manufacturer']} {device['device_name']}",
                  device["device_name"], device.get("model", "")]:
            if q:
                for rec in search(q, limit=top_k):
                    _collect(rec)

    rank = {"verified": 0, "weak": 1, "unrelated": 2}
    for rec in collected.values():
        rec["match"] = _match_strength(device, rec)
    evidence = sorted(collected.values(), key=lambda r: (rank[r["match"]], -r["score"]))[:6]
    return {"evidence": evidence, "tool_calls": tool_log}


# ---------------------------------------------------------------------------
# Agent 3 — Risk: how serious is it?
# ---------------------------------------------------------------------------
def risk_agent(state: dict[str, Any]) -> dict[str, Any]:
    device = state["device"]
    evidence = _evidence_for_prompt(state["evidence"])
    system = (
        "You are a medical-device safety analyst. Judge the risk to patients for "
        "the given hospital device, based ONLY on the recall evidence provided.\n"
        "Each evidence item has a match label:\n"
        "  match=VERIFIED -> the recall is for this SAME manufacturer and product "
        "type; it APPLIES to this device and you must take it seriously.\n"
        "  match=WEAK     -> only partly related; consider with caution.\n"
        "  match=UNRELATED-> ignore it.\n"
        "Using the VERIFIED items, set risk from the FDA class: "
        "Class I = High, Class II = Medium, Class III = Low. "
        "If there are no VERIFIED or WEAK items, risk is None.\n"
        'Respond ONLY as JSON: {"risk_level": "None|Low|Medium|High", '
        '"reason": "one or two sentences citing the match label and class"}'
    )
    feedback = _critique_note(state)
    user = (
        f"Device: {device['device_name']} by {device['manufacturer']} "
        f"(model {device.get('model','')}).\n\n"
        f"Recall evidence:\n{evidence}\n{feedback}"
    )
    out = chat_json(system, user)
    return {"risk": {"level": out.get("risk_level", "None"), "reason": out.get("reason", "")}}


# ---------------------------------------------------------------------------
# Agent 4 — Regulatory: decide the action + cite evidence (with guardrails)
# ---------------------------------------------------------------------------
def regulatory_agent(state: dict[str, Any]) -> dict[str, Any]:
    device = state["device"]
    evidence = _evidence_for_prompt(state["evidence"])
    system = (
        "You are a hospital regulatory/compliance officer. Decide what the hospital "
        "should do about this device, using the evidence match labels.\n"
        "Rules:\n"
        "  - 'ALERT - remove from use': when a VERIFIED match is Class I or Class II.\n"
        "  - 'Monitor': when there is a VERIFIED Class III match, or only WEAK matches.\n"
        "  - 'No action': when all evidence is UNRELATED.\n"
        "Always cite the recall_number(s) of the VERIFIED matches you relied on. "
        "Never cite UNRELATED items.\n"
        'Respond ONLY as JSON: {"action": "No action|Monitor|ALERT - remove from use", '
        '"alert": true/false, "justification": "short", "citations": ["recall_number", ...]}'
    )
    feedback = _critique_note(state)
    user = (
        f"Device: {device['device_name']} by {device['manufacturer']} "
        f"(model {device.get('model','')}).\n"
        f"Risk assessment: {state['risk']['level']} — {state['risk']['reason']}\n\n"
        f"Recall evidence:\n{evidence}\n{feedback}"
    )
    out = chat_json(system, user)
    decision = {
        "action": out.get("action", "No action"),
        "alert": bool(out.get("alert", False)),
        "justification": out.get("justification", ""),
        "citations": out.get("citations", []) or [],
    }
    decision = _apply_guardrails(decision, state)
    return {"decision": decision}


# ---------------------------------------------------------------------------
# Agent 5 — Critic: review the work; send it back if weak
# ---------------------------------------------------------------------------
def critic_agent(state: dict[str, Any]) -> dict[str, Any]:
    device = state["device"]
    evidence = _evidence_for_prompt(state["evidence"])
    system = (
        "You are a senior reviewer checking another analyst's decision. "
        "Judge ONLY the recalls that were actually CITED (ignore evidence that was "
        "not cited). Approve (approved=true) if ALL of these hold:\n"
        "  - every CITED recall has match=VERIFIED in the evidence, and\n"
        "  - the action fits the risk (ALERT for Class I/II verified; Monitor for "
        "Class III/weak; No action if nothing verified was cited).\n"
        "Only set approved=false if a CITED recall is not VERIFIED, or the action "
        "clearly contradicts the risk. Do not nitpick wording.\n"
        'Respond ONLY as JSON: {"approved": true/false, "issues": "what to fix, or empty"}'
    )
    user = (
        f"Device: {device['device_name']} by {device['manufacturer']}.\n"
        f"Risk: {state['risk']['level']} — {state['risk']['reason']}\n"
        f"Decision: {state['decision']['action']} "
        f"(cites {state['decision']['citations']})\n"
        f"Justification: {state['decision']['justification']}\n\n"
        f"Evidence:\n{evidence}"
    )
    out = chat_json(system, user)
    return {"critique": {"approved": bool(out.get("approved", True)), "issues": out.get("issues", "")}}


# ---------------------------------------------------------------------------
# Orchestrator — run the crew, including the critic loop
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Orchestration — a LangGraph state graph
#
#   intake → investigator → risk → regulatory → critic ──(approved?)──► finalize → END
#                                        ▲                     │ no
#                                        └──────── bump ◄──────┘  (critic loop)
#
# The agent functions above are the graph's nodes. LangGraph carries the shared
# state between them and runs the conditional critic loop.
# ---------------------------------------------------------------------------
class _State(TypedDict, total=False):
    device: dict
    queries: list
    intake_summary: str
    evidence: list
    tool_calls: list
    risk: dict
    decision: dict
    critique: dict
    revisions: int
    trace: Annotated[list, operator.add]   # reducer: node trace entries accumulate


# Node names must not collide with state keys (so "risk" -> "assess_risk", etc.)
_NODE_DISPLAY = {"intake": "Intake", "investigate": "Investigator", "assess_risk": "Risk",
                 "decide": "Regulatory", "review": "Critic", "finalize": "Finalize"}


def _wrap(name: str, fn):
    """Turn an agent function into a graph node (records a trace entry + latency)."""
    def node(state: dict) -> dict:
        import time
        t0 = time.time()
        updates = fn(state)
        try:                                  # observability: record agent latency
            from src import db
            db.record_metric(name, (time.time() - t0) * 1000)
        except Exception:                     # never let metrics break the pipeline
            pass
        return {**updates, "trace": [{"agent": name, "output": updates}]}
    return node


def _finalize_node(state: dict) -> dict:
    tmp = {"evidence": state.get("evidence", [])}
    _finalize(tmp)
    out = {"risk": tmp["risk"], "decision": tmp["decision"]}
    return {**out, "trace": [{"agent": "Finalize", "output": out}]}


def _bump_node(state: dict) -> dict:
    return {"revisions": state.get("revisions", 0) + 1}


def _route_after_critic(state: dict) -> str:
    if state["critique"]["approved"] or state.get("revisions", 0) >= MAX_REVISIONS:
        return "finalize"
    return "revise"


@lru_cache(maxsize=1)
def _get_app():
    """Build and compile the LangGraph once."""
    g = StateGraph(_State)
    g.add_node("intake", _wrap("Intake", intake_agent))
    g.add_node("investigate", _wrap("Investigator", investigator_agent))
    g.add_node("assess_risk", _wrap("Risk", risk_agent))
    g.add_node("decide", _wrap("Regulatory", regulatory_agent))
    g.add_node("review", _wrap("Critic", critic_agent))
    g.add_node("bump", _bump_node)
    g.add_node("finalize", _finalize_node)

    g.set_entry_point("intake")
    g.add_edge("intake", "investigate")
    g.add_edge("investigate", "assess_risk")
    g.add_edge("assess_risk", "decide")
    g.add_edge("decide", "review")
    g.add_conditional_edges("review", _route_after_critic,
                            {"finalize": "finalize", "revise": "bump"})
    g.add_edge("bump", "assess_risk")   # critic sent it back → try again
    g.add_edge("finalize", END)
    return g.compile()


def investigate(device: dict[str, Any], verbose: bool = True, on_step=None) -> dict[str, Any]:
    """
    Run the full agent crew on one device via the LangGraph state graph, and
    return the final merged state (+ a full trace of every step).

    on_step: optional callback(name, updates, state) called after each agent,
    so a UI can show the investigation live.
    """
    app = _get_app()
    init: dict[str, Any] = {"device": device, "revisions": 0, "trace": []}
    final: dict[str, Any] = {"device": device, "trace": [], "revisions": 0}

    for chunk in app.stream(init, stream_mode="updates"):
        for node_name, updates in chunk.items():
            if not updates:
                continue
            for k, v in updates.items():
                if k == "trace":
                    final["trace"].extend(v)
                else:
                    final[k] = v
            display = _NODE_DISPLAY.get(node_name)
            if display:
                visible = {k: v for k, v in updates.items() if k != "trace"}
                if verbose:
                    print(f"  [{display}] -> {json.dumps(visible, default=str)[:160]}")
                if on_step:
                    on_step(display, visible, final)
    return final


def _finalize(state: dict[str, Any]) -> None:
    """
    Produce the FINAL, consistent safety verdict from the verified evidence.

    Why deterministic: in a healthcare safety tool you cannot let a small model's
    run-to-run randomness decide patient safety. The agents investigate, explain,
    and critique (all shown in the trace/UI), but the verdict itself is a clear,
    auditable rule over the FDA data — and the justification quotes the REAL
    recall reason, so it is always grounded in evidence.
    """
    severity = {"Class I": 3, "Class II": 2, "Class III": 1}

    def is_active(rec: dict[str, Any]) -> bool:
        # A recall that is Terminated/Completed is already resolved.
        s = str(rec.get("status", "")).lower()
        return "terminat" not in s and "complet" not in s

    def grounded_reason(rec: dict[str, Any], note: str = "") -> str:
        return (
            f"{rec.get('classification', 'Recall')} {rec.get('recall_number', '')} "
            f"({rec.get('status', '?')}) applies to this device: "
            f"{rec.get('reason', '')[:160]}{note}"
        )

    evidence = state.get("evidence", [])
    verified = [r for r in evidence if r.get("match") == "verified"]
    weak = [r for r in evidence if r.get("match") == "weak"]
    serious = [r for r in verified if severity.get(r.get("classification", ""), 0) >= 2]
    by_sev = lambda rs: sorted(rs, key=lambda r: severity.get(r.get("classification", ""), 0), reverse=True)

    active_serious = by_sev([r for r in serious if is_active(r)])

    if active_serious:                      # active Class I/II recall -> ALERT
        top = active_serious[0]
        level = "High" if top.get("classification") == "Class I" else "Medium"
        action, alert = "ALERT - remove from use", True
        citations = [r["recall_number"] for r in active_serious if r.get("recall_number")][:3]
        reason = grounded_reason(top)
    elif serious:                           # serious but all terminated -> Monitor
        top = by_sev(serious)[0]
        level, action, alert = "Medium", "Monitor", False
        citations = [top["recall_number"]] if top.get("recall_number") else []
        reason = grounded_reason(top, " — recall is historical; verify current stock.")
    elif verified or weak:                  # Class III or partial match -> Monitor
        pool = by_sev(verified) or weak
        level, action, alert = "Low", "Monitor", False
        citations = [pool[0]["recall_number"]] if pool and pool[0].get("recall_number") else []
        reason = "Lower-severity or partial match found. Monitor and verify model/lot numbers."
    else:                                   # nothing matches -> clear
        level, action, alert = "None", "No action", False
        citations = []
        reason = "No FDA recalls were found that match this device."

    # Preserve the agents' own opinions in the trace; set the authoritative verdict.
    state["risk"] = {"level": level, "reason": reason}
    state["decision"] = {
        "action": action, "alert": alert, "justification": reason, "citations": citations
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _match_strength(device: dict[str, Any], recall: dict[str, Any]) -> str:
    """
    Deterministic check of how well a recall matches THIS device.

      verified  = same manufacturer AND same product type  (really applies)
      weak      = only one of the two matches
      unrelated = neither matches

    This is computed in plain code so the LLM cannot ignore or fabricate it.
    """
    firm = recall.get("firm", "").lower()
    product = recall.get("product", "").lower()
    score = float(recall.get("score", 0) or 0)   # semantic relevance from RAG

    maker_words = [w for w in device["manufacturer"].lower().split() if len(w) >= 4]
    type_words = [w for w in device["device_name"].lower().split() if len(w) >= 4]

    maker_match = any(w in firm for w in maker_words) or device["manufacturer"].lower() in firm
    type_match = any(w in product for w in type_words)

    # A keyword alone is not enough — the recall must also be semantically close,
    # or a generic word ("system", "bed") would match everything.
    if maker_match and type_match and score >= 0.62:
        return "verified"
    if (maker_match and type_match and score >= 0.55) or (type_match and score >= 0.64):
        return "weak"
    return "unrelated"


def _evidence_for_prompt(evidence: list[dict[str, Any]]) -> str:
    """Format recall evidence compactly for the LLM prompt."""
    if not evidence:
        return "(no recall records found)"
    lines = []
    for r in evidence:
        lines.append(
            f"- match={r.get('match','?').upper()} | "
            f"recall_number={r.get('recall_number','?')} | "
            f"class={r.get('classification','?')} | "
            f"firm={r.get('firm','?')} | "
            f"product={r.get('product','?')[:70]} | "
            f"reason={r.get('reason','?')[:120]}"
        )
    return "\n".join(lines)


def _critique_note(state: dict[str, Any]) -> str:
    """If the Critic asked for fixes, pass that feedback into the next attempt."""
    crit = state.get("critique")
    if crit and not crit.get("approved", True) and crit.get("issues"):
        return f"\nReviewer feedback to address: {crit['issues']}"
    return ""


def _apply_guardrails(decision: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    """
    Hard safety rules enforced in code (not left to the small model). Two jobs:

      1. Prevent FALSE ALARMS: an alert must cite a real, VERIFIED recall.
      2. Prevent FALSE NEGATIVES: a serious verified recall (Class I/II) must not
         be ignored — if the model under-reacted, escalate it.

    This 'deterministic rules + LLM judgment' combo is the reliability backbone.
    """
    evidence = state.get("evidence", [])
    if not evidence:
        return {"action": "No action", "alert": False,
                "justification": "No recall evidence found for this device.",
                "citations": []}

    valid = {r.get("recall_number") for r in evidence if r.get("recall_number")}
    verified = [r for r in evidence if r.get("match") == "verified"]
    verified_numbers = {r.get("recall_number") for r in verified if r.get("recall_number")}
    serious_verified = [r for r in verified if r.get("classification") in ("Class I", "Class II")]

    # Keep only citations backed by real evidence.
    decision["citations"] = [c for c in decision["citations"] if c in valid]

    # Rule 1 — an ALERT must cite at least one VERIFIED match.
    if decision["alert"] and not any(c in verified_numbers for c in decision["citations"]):
        decision["alert"] = False
        decision["action"] = "Monitor" if verified else "No action"
        decision["justification"] += " [Guardrail: alert downgraded — no verified citation.]"

    # Rule 2 — safety net: a serious verified recall must not be missed.
    if serious_verified and not decision["alert"]:
        decision["alert"] = True
        decision["action"] = "ALERT - remove from use"
        if not any(c in verified_numbers for c in decision["citations"]):
            decision["citations"] = [
                r["recall_number"] for r in serious_verified if r.get("recall_number")
            ][:3]
        decision["justification"] += (
            " [Guardrail: escalated — a verified Class I/II recall applies to this device.]"
        )

    return decision
