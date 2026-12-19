"use client";

import { useEffect, useState, type FormEvent } from "react";
import { api, jsonPost } from "@/lib/report";

export function RunFeedback({ endpoint }: { endpoint: string }) {
  const [message, setMessage] = useState("");
  const [rating, setRating] = useState("");
  const [status, setStatus] = useState("");
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    api<{ feedback: { message: string; rating: number | null } | null }>(endpoint)
      .then(result => {
        if (!active) return;
        setMessage(result.feedback?.message ?? "");
        setRating(result.feedback?.rating?.toString() ?? "");
        setReady(true);
      }).catch(() => { if (active) setStatus("Feedback could not be loaded. Refresh to try again."); });
    return () => { active = false; };
  }, [endpoint]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setStatus("");
    try {
      await api(endpoint, { ...jsonPost({ message, rating: rating ? Number(rating) : null }), method: "PUT" });
      setStatus("Feedback saved for this run. You can update it here.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not save feedback.");
    } finally {
      setBusy(false);
    }
  }
  return <details className="inline-note">
    <summary>Share feedback on this evidence run</summary>
    <p>Your feedback is private to Bergscope and linked to this run. Avoid credentials and customer data.</p>
    <form className="contact-form" onSubmit={submit}>
      <label>Usefulness (optional)<select value={rating} onChange={event => setRating(event.target.value)}>
        <option value="">No rating</option>
        {[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>{n} / 5</option>)}
      </select></label>
      <label>What worked or needs improvement?
        <textarea value={message} onChange={event => setMessage(event.target.value)} minLength={12} maxLength={3000} required rows={3}/>
      </label>
      <button className="button outline-button compact" disabled={!ready || busy}>{busy ? "Saving…" : "Save feedback"}</button>
      {status && <p role="status">{status}</p>}
    </form>
  </details>;
}
