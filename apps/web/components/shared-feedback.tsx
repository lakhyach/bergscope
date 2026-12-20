"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/report";

type Entry = { id: string; run_id: string; rating: number | null; message: string; updated_at: string };
type Page = { items: Entry[]; has_more: boolean };

export function SharedFeedback({ root, openRun }: { root: string; openRun: (id: string) => void }) {
  const [items, setItems] = useState<Entry[]>([]);
  const [more, setMore] = useState(false);
  const [status, setStatus] = useState("Loading feedback…");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    api<Page>(root + "feedback").then(page => {
      if (!active) return;
      setItems(page.items); setMore(page.has_more); setStatus("");
    }).catch(() => { if (active) setStatus("Feedback could not be loaded. Refresh to try again."); });
    return () => { active = false; };
  }, [root]);
  async function loadMore() {
    setBusy(true);
    try {
      const page = await api<Page>(root + "feedback?offset=" + items.length);
      setItems(previous => [...previous, ...page.items.filter(item => !previous.some(p => p.id === item.id))]);
      setMore(page.has_more); setStatus("");
    } catch { setStatus("Older feedback could not be loaded. Try again."); }
    finally { setBusy(false); }
  }
  return <section className="surface"><h2>Shared run feedback</h2>
    <p>Only feedback explicitly shared with workspace administrators appears here.</p>
    {status && <p role="status">{status}</p>}
    {!status && !items.length && <p>No feedback has been shared with administrators.</p>}
    {items.map(item => <article className="run-row" key={item.id}><div>
      <strong>{item.rating == null ? "No rating" : item.rating + " / 5"}</strong>
      <small>{new Date(item.updated_at).toLocaleString()}</small>
      <p style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{item.message}</p>
      <button type="button" className="button outline-button compact" onClick={() => openRun(item.run_id)}>Open evidence run</button>
    </div></article>)}
    {more && <button type="button" className="button outline-button compact" disabled={busy} onClick={() => void loadMore()}>Older feedback</button>}
  </section>;
}
