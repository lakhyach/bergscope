"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Menu, X } from "lucide-react";
import { ProductMenu } from "@/components/product-menu";

const sectionLinks = [
  { id: "architecture", label: "Architecture" },
  { id: "solutions", label: "Solutions" },
  { id: "in-product", label: "In the product" },
];

export function SiteNavigation() {
  const pathname = usePathname();
  const [observedSection, setObservedSection] = useState<{ pathname: string; id: string } | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const routeDefault = pathname === "/" ? "home" : pathname === "/product" ? "product" : pathname.startsWith("/reports") ? "sample" : undefined;
  const active = observedSection?.pathname === pathname ? observedSection.id : routeDefault;

  useEffect(() => {
    const targets = sectionLinks.map(({ id }) => document.getElementById(id)).filter((node): node is HTMLElement => Boolean(node));
    if (!targets.length || !["/", "/product"].includes(pathname)) return;

    const observer = new IntersectionObserver((entries) => {
      const visible = entries.filter((entry) => entry.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (visible[0]) setObservedSection({ pathname, id: visible[0].target.id });
      else if (entries.length) setObservedSection(null);
    }, { rootMargin: "-18% 0px -68% 0px", threshold: 0 });
    targets.forEach((target) => observer.observe(target));
    return () => observer.disconnect();
  }, [pathname]);

  const sectionHref = (id: string) => `/#${id}`;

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
      <Link href="/#product" className={active === "home" ? "is-active" : undefined} aria-current={active === "home" ? "page" : undefined} onClick={() => setMobileOpen(false)}>Home</Link>
      <ProductMenu isCurrent={active === "product"} onNavigate={() => setMobileOpen(false)} />
      {sectionLinks.map(({ id, label }) => <Link key={id} href={sectionHref(id)} className={active === id ? "is-active" : undefined} aria-current={active === id ? "location" : undefined} onClick={() => setMobileOpen(false)}>{label}</Link>)}
      <Link href="/reports/polaris" className={active === "sample" ? "is-active" : undefined} aria-current={active === "sample" ? "page" : undefined} onClick={() => setMobileOpen(false)}>Sample report</Link>
    </nav>
  </>;
}
