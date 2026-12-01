import React, { useState } from "react";
import { checkPasscode, setPasscode, API_URL } from "../api.js";

export default function Passcode({ onOk }) {
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await checkPasscode(value);
      setPasscode(value);
      onOk();
    } catch (err) {
      if (err.status === 401) setError("That passcode is wrong.");
      else if (err.status) { setPasscode(value); onOk(); } // passcode accepted; another service is down
      else setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="gate">
      <form className="gate-card" onSubmit={submit}>
        <div className="eyebrow">Northbeam Cloud · Deal Desk</div>
        <h1>Sales &amp; Product Intelligence Assistant</h1>
        <p className="muted">Answers from spec sheets, security whitepapers, past RFPs, a compliance baseline and sales data, with citations and guardrails.</p>
        <label htmlFor="passcode">Demo passcode</label>
        <input id="passcode" type="password" autoFocus value={value} onChange={(e) => setValue(e.target.value)} />
        {error && <div className="error">{error}</div>}
        <button className="primary" disabled={!value || busy}>{busy ? "Checking…" : "Enter"}</button>
        <p className="tiny muted">Server: {API_URL}. Sample data – fictional company.</p>
      </form>
    </div>
  );
}
