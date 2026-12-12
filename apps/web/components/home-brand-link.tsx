"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BergscopeMark } from "@/components/brand-mark";

export function HomeBrandLink() {
  const pathname = usePathname();
  return <Link className="brand" href="/" aria-label="Bergscope home" onClick={event => {
    if (pathname === "/") event.preventDefault();
    requestAnimationFrame(() => requestAnimationFrame(() => window.scrollTo({ top: 0, left: 0, behavior: "instant" })));
  }}>
    <span className="brand-mark"><BergscopeMark /></span>
    <span className="brand-wordmark">Berg<span className="brand-light">scope</span></span>
  </Link>;
}
