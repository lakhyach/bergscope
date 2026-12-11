"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowRight } from "lucide-react";

export function SandboxNavAction() {
  const pathname = usePathname();

  return <Link className="nav-action nav-sandbox-action" href="/#sandbox" onClick={() => {
    if (pathname === "/") window.dispatchEvent(new Event("bergscope-sandbox-run"));
    else window.sessionStorage.setItem("bergscope-run-sandbox", "1");
  }}>Run the sandbox <ArrowRight size={14}/></Link>;
}
