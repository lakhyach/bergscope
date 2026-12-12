"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Search, X } from "lucide-react";
import { siAlgolia } from "simple-icons";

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
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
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
    if (!query.trim() || !hasAlgolia) {
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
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
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 140);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [query]);

  const terms = query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const localHits = terms.length ? pages.filter(page => terms.every(term => `${page.title} ${page.description}`.toLocaleLowerCase().includes(term))).slice(0, 8) : [];
  const visibleHits = hasAlgolia ? hits : localHits;
  const onInputKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown" && visibleHits.length) {
      event.preventDefault();
      setActiveIndex(index => (index + 1) % visibleHits.length);
    } else if (event.key === "ArrowUp" && visibleHits.length) {
      event.preventDefault();
      setActiveIndex(index => (index - 1 + visibleHits.length) % visibleHits.length);
    } else if (event.key === "Enter" && visibleHits[activeIndex]) {
      event.preventDefault();
      setOpen(false);
      router.push(visibleHits[activeIndex].url);
    }
  };
  const emptyMessage = query.trim() ? `No results for “${query}”.` : "No recent searches";

  return <>
    <button ref={trigger} className="nav-icon-link nav-search-trigger" type="button" aria-label="Search the site" title="Search (Ctrl+K)" onClick={() => setOpen(true)}><Search size={19} aria-hidden="true"/></button>
    {open && <div className="site-search-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) setOpen(false); }}>
      <section className="site-search-dialog" role="dialog" aria-modal="true" aria-label="Search Bergscope">
        <div className="site-search-field"><Search size={20} aria-hidden="true"/><input ref={input} type="search" placeholder="Search docs" aria-label="Search Bergscope" role="combobox" aria-expanded={visibleHits.length > 0} aria-controls="site-search-results" aria-activedescendant={visibleHits[activeIndex] ? `site-search-result-${activeIndex}` : undefined} value={query} onKeyDown={onInputKeyDown} onChange={event => { const nextQuery = event.target.value; setQuery(nextQuery); setHits([]); setError(""); setActiveIndex(0); setLoading(Boolean(nextQuery.trim() && hasAlgolia)); }} /><button type="button" aria-label="Close search" onClick={() => setOpen(false)}><X size={18}/></button></div>
        <div id="site-search-results" className="site-search-results" role="listbox" aria-live="polite">
          {error ? <p role="status">{error}</p> : loading ? <p role="status">Searching…</p> : visibleHits.length ? visibleHits.map((hit, index) => <Link id={`site-search-result-${index}`} key={hit.url + hit.title} role="option" aria-selected={activeIndex === index} className={activeIndex === index ? "search-result-active" : ""} href={hit.url} onMouseEnter={() => setActiveIndex(index)} onClick={() => setOpen(false)}><strong>{hit.title}</strong><span>{hit.description}</span></Link>) : <p>{emptyMessage}</p>}
        </div>
        <div className="site-search-foot"><div className="search-shortcuts"><span><kbd>↵</kbd> to select</span><span><kbd>↓</kbd><kbd>↑</kbd> to navigate</span><span><kbd>esc</kbd> to close</span></div>{hasAlgolia && <span className="algolia-credit">Search by <svg viewBox="0 0 24 24" aria-hidden="true"><path d={siAlgolia.path}/></svg><strong>algolia</strong></span>}</div>
      </section>
    </div>}
  </>;
}

