import React, { useEffect, useState } from "react";
import { fileUrl, listSources, upload } from "../api.js";

const DOC_TYPES = [
  ["rfp_response", "Past RFP response"],
  ["product_spec", "Product spec sheet"],
  ["security_whitepaper", "Security whitepaper"],
  ["compliance_baseline", "Compliance requirements"],
];

function Searched({ result }) {
  const r = result?.retrieved || [];
  if (!r.length) return null;
  return (
    <div className="searched">
      <div className="label">Documents searched for this answer (best match first)</div>
      <ol>
        {r.map((d, i) => (
          <li key={i}><span>{d.source}</span> <span className="muted">p. {d.page} · relevance {Number(d.score).toFixed(2)}</span></li>
        ))}
      </ol>
    </div>
  );
}

function Sources({ result, active, setActive }) {
  const cites = result?.citations || [];
  if (!result) return <p className="muted pad">Ask a question, then click a numbered citation to see the exact source.</p>;
  if (!cites.length) return <div><p className="muted pad">This answer has no citations.</p><Searched result={result} /></div>;
  const current = cites.find((c) => c.n === active) || cites[0];
  return (
    <div className="sources">
      <ol className="cite-list">
        {cites.map((c) => (
          <li key={c.n}>
            <button type="button" className={`cite-row ${c.n === current.n ? "on" : ""}`} onClick={() => setActive(c.n)}>
              <span className="num">{c.n}</span>
              <span className="cite-name">{c.kind === "sql" ? "Sales database (SQL)" : c.source}</span>
              <span className="muted">{c.kind === "sql" ? "query" : `p. ${c.page}`}</span>
            </button>
          </li>
        ))}
      </ol>
      <div className="quote-card">
        <div className="label">{current.kind === "sql" ? "SQL that produced this number" : `Quoted passage · page ${current.page}`}</div>
        {current.kind === "sql" ? <pre>{current.quote}</pre> : <blockquote>{current.quote}</blockquote>}
      </div>
      <Searched result={result} />
      {current.kind === "doc" && (
        <div className="pdf">
          <div className="pdf-head">
            <span>{current.source} · page {current.page}</span>
            <a href={fileUrl(current.source, current.page)} target="_blank" rel="noreferrer">Open PDF ↗</a>
          </div>
          <iframe key={`${current.source}-${current.page}`} title="Source PDF" src={fileUrl(current.source, current.page)} />
        </div>
      )}
    </div>
  );
}

function Sql({ result }) {
  if (!result?.sql) return <p className="muted pad">No SQL for this answer. Number questions (revenue, discounts, prices) show their query here.</p>;
  const rows = result.rows || [];
  const cols = rows.length ? Object.keys(rows[0]) : [];
  return (
    <div className="pad">
      <div className="label">Generated SQL (read-only, validated)</div>
      <pre>{result.sql}</pre>
      <div className="label">Result · {rows.length} row{rows.length === 1 ? "" : "s"}</div>
      {rows.length ? (
        <div className="table-wrap">
          <table>
            <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{rows.slice(0, 100).map((r, i) => <tr key={i}>{cols.map((c) => <td key={c}>{String(r[c] ?? "")}</td>)}</tr>)}</tbody>
          </table>
        </div>
      ) : <p className="muted">No rows.</p>}
    </div>
  );
}

function Library() {
  const [docs, setDocs] = useState(null);
  const [error, setError] = useState("");
  const [file, setFile] = useState(null);
  const [docType, setDocType] = useState("rfp_response");
  const [progress, setProgress] = useState(null);
  const [status, setStatus] = useState("");

  const load = () => listSources().then((d) => setDocs(d.sources)).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  async function send(e) {
    e.preventDefault();
    if (!file) return;
    setStatus(""); setError(""); setProgress(0);
    try {
      const r = await upload(file, docType, (p) => setProgress(p));
      setProgress(100);
      setStatus(`Indexed ${r.file}: ${r.pages} pages, ${r.chunks} chunks. You can ask about it now.`);
      setFile(null);
      e.target.reset();
      load();
    } catch (err) {
      setError(err.message);
    } finally {
      setProgress(null);
    }
  }

  return (
    <div className="pad">
      <form className="upload" onSubmit={send}>
        <div className="label">Add a document</div>
        <input id="upload-file" type="file" accept="application/pdf" onChange={(e) => setFile(e.target.files[0] || null)} />
        <select id="upload-type" value={docType} onChange={(e) => setDocType(e.target.value)}>
          {DOC_TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <button className="primary" disabled={!file || progress !== null}>
          {progress === null ? "Upload and index" : progress < 100 ? `Uploading ${progress}%` : "Indexing…"}
        </button>
        <p className="tiny muted">PDF up to 10 MB. Indexing takes 10–60 seconds.</p>
      </form>
      {status && <div className="ok">{status}</div>}
      {error && <div className="error">{error}</div>}
      <div className="label">Knowledge base</div>
      {!docs ? <p className="muted">Loading…</p> : (
        <ul className="doc-list">
          {docs.map((d) => (
            <li key={d.source}>
              <a href={fileUrl(d.source)} target="_blank" rel="noreferrer">{d.source}</a>
              <span className="muted">{d.doc_type.replace(/_/g, " ")}{d.pages ? ` · ${d.pages} p.` : ""}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function Inspector({ result, active, setActive, tab, setTab }) {
  const tabs = [["sources", "Sources"], ["sql", "SQL"], ["library", "Documents"]];
  return (
    <aside className="inspector">
      <div className="tabs" role="tablist">
        {tabs.map(([k, l]) => (
          <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>
        ))}
      </div>
      <div className="tab-body">
        {tab === "sources" && <Sources result={result} active={active} setActive={setActive} />}
        {tab === "sql" && <Sql result={result} />}
        {tab === "library" && <Library />}
      </div>
    </aside>
  );
}
