"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Menu, X } from "lucide-react";
import { ProductMenu } from "@/components/product-menu";

export function SiteNavigation() {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const active = pathname === "/" ? "home" : pathname.startsWith("/product") ? "product" : pathname.startsWith("/blog") ? "blog" : pathname.startsWith("/events") ? "events" : pathname.startsWith("/docs") ? "docs" : pathname.startsWith("/pricing") ? "pricing" : undefined;

  return <>
    <button
      className="mobile-menu-trigger"
      type="button"
      aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
      aria-expanded={mobileOpen}
      aria-controls="primary-navigation"
      onClick={() => setMobileOpen(open => !open)}
    >{mobileOpen ? <X size={19} aria-hidden="true" /> : <Menu size={19} aria-hidden="true" />}</button>
    <nav id="primary-navigation" className={`primary-nav${mobileOpen ? " is-mobile-open" : ""}`} aria-label="Main navigation">
      <Link href="/" className={active === "home" ? "is-active" : undefined} aria-current={active === "home" ? "page" : undefined} onClick={event => {
        setMobileOpen(false);
        if (pathname === "/") event.preventDefault();
        requestAnimationFrame(() => requestAnimationFrame(() => window.scrollTo({ top: 0, left: 0, behavior: "instant" })));
      }}>Home</Link>
      <ProductMenu isCurrent={active === "product"} onNavigate={() => setMobileOpen(false)} />
      <Link href="/blog" className={active === "blog" ? "is-active" : undefined} aria-current={active === "blog" ? "page" : undefined} onClick={() => setMobileOpen(false)}>Blog</Link>
      <Link href="/events" className={active === "events" ? "is-active" : undefined} aria-current={active === "events" ? "page" : undefined} onClick={() => setMobileOpen(false)}>Events</Link>
      <Link href="/docs" className={active === "docs" ? "is-active" : undefined} aria-current={active === "docs" ? "page" : undefined} onClick={() => setMobileOpen(false)}>Documentation</Link>
      <Link href="/pricing" className={active === "pricing" ? "is-active" : undefined} aria-current={active === "pricing" ? "page" : undefined} onClick={() => setMobileOpen(false)}>Pricing</Link>
    </nav>
  </>;
}
