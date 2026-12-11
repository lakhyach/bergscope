"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowRight, ArrowUpRight, Boxes, Calculator, ChevronDown, FileCheck2, Layers3, ScanSearch, ShieldCheck } from "lucide-react";
import { BergscopeMark } from "@/components/brand-mark";

const items = [
  { href: "/#architecture", icon: Layers3, title: "Reference architecture", detail: "Follow metadata into object storage" },
  { href: "/#solutions", icon: ScanSearch, title: "Storage leak scanner", detail: "Find orphan bytes and hidden versions" },
  { href: "/#solutions", icon: FileCheck2, title: "Deletion evidence", detail: "Replay signed, bounded workpapers" },
  { href: "/workspace", icon: Boxes, title: "Workspace monitor", detail: "Track scopes and policy drift" },
];

export function ProductMenu({ isCurrent = false, onNavigate }: { isCurrent?: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const lastPointer = useRef<"mouse" | "touch" | "pen">("mouse");
  const navigate = () => { setOpen(false); onNavigate?.(); };

  useEffect(() => {
    const dismiss = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        root.current?.querySelector("button")?.focus();
      }
    };
    document.addEventListener("pointerdown", dismiss);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", dismiss);
      document.removeEventListener("keydown", escape);
    };
  }, []);

  return <div className={`nav-dropdown${open ? " is-open" : ""}${isCurrent ? " is-current" : ""}`} ref={root}
    onPointerDown={event => { lastPointer.current = event.pointerType as "mouse" | "touch" | "pen"; }}
    onPointerEnter={event => { lastPointer.current = event.pointerType as "mouse" | "touch" | "pen"; if (event.pointerType === "mouse") setOpen(true); }}
    onPointerLeave={event => { if (event.pointerType === "mouse") setOpen(false); }}>
    <button className="nav-product-trigger" type="button" aria-haspopup="true" aria-expanded={open} aria-current={isCurrent ? "page" : undefined} aria-controls="product-menu" onClick={event => {
      if (event.detail === 0) setOpen(value => !value);
      else if (lastPointer.current === "touch") setOpen(value => !value);
      else setOpen(true);
    }}>
      Product <ChevronDown size={14} aria-hidden="true" />
    </button>
    <div className="nav-dropdown-menu" id="product-menu" aria-label="Product menu" aria-hidden={!open}>
      <Link className="mega-intro" href="/product#product" aria-label="Explore the Bergscope platform" onClick={navigate}><span className="mega-kicker">BERGSCOPE PLATFORM</span><span className="mega-brand-lockup"><BergscopeMark/><span>Berg<span>scope</span></span></span><h2>Storage certainty, from catalog to evidence.</h2><p>Read-only visibility for Iceberg data teams and their auditors.</p><span className="mega-intro-action">Explore the platform <ArrowRight size={14}/></span></Link>
      <div className="mega-links">{items.map(({href, icon: Icon, title, detail}) => <Link key={title} href={pathname === "/product" ? href.replace("/#", "/product#") : href} onClick={navigate}><span><Icon size={18}/></span><span><strong>{title}</strong><small>{detail}</small></span><ArrowUpRight className="mega-arrow" size={14}/></Link>)}
        <div className="mega-wide-tools"><span className="mega-tools-icon"><Calculator size={19}/></span><span className="mega-tools-copy"><strong>Recovery estimates &amp; report verification</strong><small>Estimate recoverable S3 spend or independently check an audit fingerprint.</small></span><span className="mega-tools-actions"><Link href="/calculator" onClick={navigate}>Cost calculator <ArrowUpRight size={13}/></Link><Link href="/verify" onClick={navigate}>Public verifier <ArrowUpRight size={13}/></Link></span></div>
      </div>
      <div className="mega-footer"><span><ShieldCheck size={15}/> Read-only by design · no row data copied</span><Link className="mega-footer-cta" href="/#sandbox" onClick={navigate}>Try the sandbox <ArrowRight size={13}/></Link></div>
    </div>
  </div>;
}
