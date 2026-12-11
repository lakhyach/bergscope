"use client";

import { useState } from "react";
import { ArrowRight, ShieldCheck } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { api } from "@/lib/report";
import { trackAnalyticsEvent } from "@/lib/analytics";

type Result = { valid?: boolean; trustedIssuer?: boolean; registered?: boolean; issuedAt?: string; observedAt?: string | null;
  source?: string; fingerprint?: string };

export function VerifyForm() {
  const reduceMotion = useReducedMotion();
  const [file, setFile] = useState<File>();
  const [timestamp, setTimestamp] = useState<File>();
  const [timeResult, setTimeResult] = useState<{ valid: boolean; timestamp?: string }>();
  const [fingerprint, setFingerprint] = useState("");
  const [result, setResult] = useState<Result>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(mode: "file" | "hash") {
    setBusy(true); setError(""); setResult(undefined); setTimeResult(undefined);
    try {
      const checked = mode === "hash" ? await api<Result>("verify/" + encodeURIComponent(fingerprint.trim().toLowerCase())) :
        await api<Result>("verify", { method: "POST", headers: { "content-type": "application/json" }, body: file });
      setResult(checked);
      trackAnalyticsEvent("report_verification", { mode, outcome: checked.valid ? "valid" : checked.valid === false ? "invalid" : checked.registered ? "receipt_found" : "not_found" });
      if (mode === "file" && timestamp && checked.valid && checked.fingerprint) {
        if (timestamp.size > 65536) throw new Error("Timestamp responses must be smaller than 64 KiB.");
        const bytes = new Uint8Array(await timestamp.arrayBuffer());
        const response = btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(""));
        setTimeResult(await api("verify-timestamp", { method: "POST", headers: { "content-type": "application/json" },
          body: JSON.stringify({ fingerprint: checked.fingerprint, response }) }));
      }
    } catch (error) { setError(error instanceof Error ? error.message : "Unable to verify the report."); }
    finally { setBusy(false); }
  }

  return <div>
    <div className="calculator-grid">
      <form className="surface form-stack" onSubmit={event => { event.preventDefault(); void run("file"); }}>
        <h2>Check exported JSON</h2>
        <label>Report file<input type="file" accept=".json,application/json" onChange={event => setFile(event.target.files?.[0])}/></label>
        <label>Independent RFC 3161 timestamp response (optional)<input type="file" accept=".tsr,application/timestamp-reply" onChange={event => setTimestamp(event.target.files?.[0])}/></label>
        <button className="button solid" disabled={!file || busy}>Verify signature <ShieldCheck size={17}/></button>
      </form>
      <form className="surface form-stack" onSubmit={event => { event.preventDefault(); void run("hash"); }}>
        <h2>Look up a fingerprint</h2>
        <label>SHA-256 fingerprint<input placeholder="64 hexadecimal characters" value={fingerprint} onChange={event => setFingerprint(event.target.value)} pattern="[a-fA-F0-9]{64}" required/></label>
        <button className="button outline-button" disabled={busy}>Look up receipt <ArrowRight size={17}/></button>
      </form>
    </div>
    <div aria-live="polite">
      {error && <p className="errors" role="alert">{error}</p>}
      <AnimatePresence mode="wait" initial={false}>{result && <motion.div key={result.fingerprint ?? result.source ?? String(result.registered)} className="surface verifier-result"
        initial={reduceMotion ? { opacity: 0 } : { opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: reduceMotion ? 0 : -4 }} transition={{ duration: reduceMotion ? .08 : .2, ease: [.2, .75, .25, 1] }}>
        <h2>{result.valid === true ? "Signature valid" : result.valid === false ? "Signature invalid" :
          result.registered ? "Receipt found" : "No public receipt found"}</h2>
        {result.valid && <p>{result.trustedIssuer ? "Issuer key matches Bergscope's trusted key set." : "The signature verifies against the embedded key. Verify issuer identity separately."}</p>}
        {result.issuedAt && <p>Signed issuance time <time dateTime={result.issuedAt}>{result.issuedAt}</time></p>}
        {result.observedAt && <p>Bergscope receipt recorded at <time dateTime={result.observedAt}>{result.observedAt}</time></p>}
        {result.source && <p>Receipt source: {result.source}</p>}
        {timeResult && <p>{timeResult.valid ? "Independent timestamp verified: " + (timeResult.timestamp ?? "Time unavailable") : "Independent timestamp did not verify."}</p>}
        {result.fingerprint && <code>{result.fingerprint}</code>}
      </motion.div>}</AnimatePresence>
    </div>
    <p className="inline-note">The issued time is signed by the issuer. A published receipt records when Bergscope observed that fingerprint.</p>
  </div>;
}
