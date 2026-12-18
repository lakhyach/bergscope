"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, Share2 } from "lucide-react";

export function FieldNoteActions({ slug }: { slug: string }) {
  const [shareUrl, setShareUrl] = useState("");
  const [copied, setCopied] = useState(false);
  async function share() {
    const url = new URL("/blog/" + encodeURIComponent(slug), window.location.origin).href;
    setShareUrl(url);
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }
  return <section className="field-note-actions" aria-label="Next steps">
    <h2>Apply this to your Iceberg scope</h2>
    <p>Explore a sample or ask us to review a specific retention or storage question.</p>
    <div>
      <Link className="button solid" href="/#sandbox">Explore the sandbox <ArrowRight size={16}/></Link>
      <Link className="button outline-button" href="/contact?context=scoped-review">Request a review <ArrowRight size={16}/></Link>
      <button type="button" className="button outline-button" onClick={() => void share()}><Share2 size={16}/> Copy article link</button>
    </div>
    <div role="status">{copied ? "Article link copied." : shareUrl ? <label>Copy this link <input readOnly value={shareUrl} onFocus={event => event.currentTarget.select()}/></label> : null}</div>
  </section>;
}
