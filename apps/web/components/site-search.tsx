"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Search, X } from "lucide-react";

type SearchHit = { title: string; url: string; description: string };

const pages: SearchHit[] = [
  { title: "Platform overview", url: "/product", description: "How Bergscope traces Iceberg metadata into storage evidence." },
  { title: "Reference architecture", url: "/#architecture", description: "The evidence path from catalog metadata to retained bytes." },
  { title: "Storage recovery calculator", url: "/calculator", description: "Estimate eligible storage and potential recovery cost." },
  { title: "Investigating Iceberg orphan files", url: "/guides/iceberg-orphan-files", description: "Reachability, failed writes, S3 versions, and cleanup guardrails." },
  { title: "Iceberg snapshot retention", url: "/guides/iceberg-snapshot-retention", description: "Snapshot expiration, retained object versions, and deletion evidence." },
  { title: "Documentation", url: "/docs", description: "Inspection workflows, evidence boundaries, and integrations." },
  { title: "Events and office hours", url: "/events", description: "Technical sessions and product discussions." },
  { title: "Sample audit report", url: "/reports/polaris", description: "Explore a synthetic, replayable evidence report." },
  { title: "Security boundary", url: "/trust", description: "Read-only access, data handling, and evidence limitations." },
];

const algolia = {
  appId: process.env.NEXT_PUBLIC_ALGOLIA_APP_ID,
  apiKey: process.env.NEXT_PUBLIC_ALGOLIA_SEARCH_API_KEY,
  index: process.env.NEXT_PUBLIC_ALGOLIA_INDEX_NAME,
};
const hasAlgolia = Boolean(algolia.appId && algolia.apiKey && algolia.index);

export function SiteSearch() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[]>(pages.slice(0, 5));
  const [error, setError] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const onShortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen(true);
      }
    };
    document.addEventListener("keydown", onShortcut);
    return () => document.removeEventListener("keydown", onShortcut);
  }, []);

  useEffect(() => {
    if (!open) return;
    const searchTrigger = trigger.current;
    input.current?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      searchTrigger?.focus();
    };
  }, [open]);

  useEffect(() => {
    if (!query.trim() || !hasAlgolia) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
          const endpoint = `https://${algolia.appId}-dsn.algolia.net/1/indexes/${encodeURIComponent(algolia.index!)}/query`;
          const response = await fetch(endpoint, {
            method: "POST",
            headers: { "content-type": "application/json", "x-algolia-api-key": algolia.apiKey!, "x-algolia-application-id": algolia.appId! },
            body: JSON.stringify({ query: query.trim(), hitsPerPage: 8 }),
            signal: controller.signal,
          });
          if (!response.ok) throw new Error("Search is temporarily unavailable.");
          const result = await response.json() as { hits?: Array<{ title?: string; url?: string; description?: string; hierarchy?: Record<string, string> }> };
          setHits((result.hits ?? []).map(hit => ({
            title: hit.title ?? hit.hierarchy?.lvl1 ?? "Search result",
            url: hit.url ?? "/docs",
            description: hit.description ?? "",
          })).filter(hit => hit.url.startsWith("/") || hit.url.startsWith("https://bergscope.com/")));
        setError("");
      } catch (cause) {
        if (!controller.signal.aborted) {
          setHits([]);
          setError(cause instanceof Error ? cause.message : "Search is temporarily unavailable.");
        }
      }
    }, 140);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [query]);

  const terms = query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const localHits = terms.length ? pages.filter(page => terms.every(term => `${page.title} ${page.description}`.toLocaleLowerCase().includes(term))).slice(0, 8) : pages.slice(0, 5);
  const visibleHits = hasAlgolia ? (query.trim() ? hits : pages.slice(0, 5)) : localHits;

  return <>
    <button ref={trigger} className="nav-icon-link nav-search-trigger" type="button" aria-label="Search the site" title="Search (Ctrl+K)" onClick={() => setOpen(true)}><Search size={19} aria-hidden="true"/></button>
    {open && <div className="site-search-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) setOpen(false); }}>
      <section className="site-search-dialog" role="dialog" aria-modal="true" aria-label="Search Bergscope">
        <div className="site-search-field"><Search size={20} aria-hidden="true"/><input ref={input} type="search" placeholder="Search Bergscope" aria-label="Search Bergscope" value={query} onChange={event => { setQuery(event.target.value); setHits([]); setError(""); }} /><button type="button" aria-label="Close search" onClick={() => setOpen(false)}><X size={18}/></button></div>
        <div className="site-search-results" aria-live="polite">
          {error ? <p role="status">{error}</p> : visibleHits.length ? visibleHits.map(hit => <Link key={hit.url + hit.title} href={hit.url} onClick={() => setOpen(false)}><strong>{hit.title}</strong><span>{hit.description}</span></Link>) : <p>No results for “{query}”.</p>}
        </div>
        <div className="site-search-foot"><span><kbd>Esc</kbd> to close</span>{hasAlgolia && <span className="algolia-credit">Search by <strong>Algolia</strong></span>}</div>
      </section>
    </div>}
  </>;
}
