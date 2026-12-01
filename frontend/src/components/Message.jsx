import React, { useMemo } from "react";
import { renderAnswer } from "./markdown.js";

const ROUTE_LABEL = { docs: "Documents", sql: "Sales data", hybrid: "Documents + sales data", chat: "Chat" };

function GuardBadge({ g }) {
  if (!g) return null;
  if (g.action === "BLOCKED") return <span className="badge bad" title={g.reason}>Blocked · {g.policy}</span>;
  if (g.action === "MASKED") return <span className="badge warn" title={g.reason}>PII masked</span>;
  return <span className="badge good">Guardrails passed</span>;
}

export default function Message({ msg, selected, onSelect, onCite }) {
  const r = msg.result;
  const cited = useMemo(() => new Set((r?.citations || []).map((c) => c.n)), [r]);
  const html = useMemo(() => (r ? renderAnswer(r.answer, cited) : ""), [r, cited]);

  if (msg.role === "user") return <div className="msg user"><div className="bubble">{msg.text}</div></div>;
  if (msg.pending) {
    return (
      <div className="msg bot">
        <div className="bubble pending"><span className="dot" /><span className="dot" /><span className="dot" />
          <span className="muted"> Checking guardrails, routing, searching and querying… {msg.elapsed}s</span></div>
      </div>
    );
  }
  if (msg.error) return <div className="msg bot"><div className="bubble error-bubble">{msg.error}</div></div>;

  const s = r.scores || {};
  return (
    <div className={`msg bot ${selected ? "selected" : ""}`} onClick={onSelect}>
      <div
        className="bubble answer"
        dangerouslySetInnerHTML={{ __html: html }}
        onClick={(e) => {
          const b = e.target.closest("button.cite");
          if (b) { e.stopPropagation(); onSelect(); onCite(Number(b.dataset.n)); }
        }}
      />
      <div className="meta">
        {r.route && <span className="badge">{ROUTE_LABEL[r.route] || r.route}</span>}
        <GuardBadge g={r.guardrail} />
        {s.grounding != null && (
          <span className="badge" title="Judge-model scores, 0–1">grounding {s.grounding} · relevance {s.relevance}</span>
        )}
        <span className="badge plain">{(r.latency_ms / 1000).toFixed(1)} s</span>
        <span className="badge plain">{r.tokens.in + r.tokens.out} tokens</span>
        {r.citations?.length > 0 && <span className="badge plain">{r.citations.length} sources</span>}
        {r.trace_url && <a className="badge plain link" href={r.trace_url} target="_blank" rel="noreferrer">trace ↗</a>}
      </div>
      {r.guardrail?.action === "BLOCKED" && r.guardrail.reason && <div className="reason">Why: {r.guardrail.reason}</div>}
      {r.notes?.length > 0 && <div className="reason">{r.notes.join(" · ")}</div>}
    </div>
  );
}
