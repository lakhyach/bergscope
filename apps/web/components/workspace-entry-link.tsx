"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

export function WorkspaceEntryLink() {
  const [signedIn, setSignedIn] = useState<boolean | null>(null);
  useEffect(() => {
    let active = true;
    let sequence = 0;
    const check = () => {
      const request = ++sequence;
      void fetch("/api/auth/me", { cache: "no-store" }).then(response => {
        if (active && request === sequence) {
          setSignedIn(response.ok ? true : response.status === 401 || response.status === 403 ? false : null);
        }
      }).catch(() => { if (active && request === sequence) setSignedIn(null); });
    };
    const onVisibility = () => { if (document.visibilityState === "visible") check(); };
    check();
    window.addEventListener("pageshow", check);
    window.addEventListener("focus", check);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      active = false;
      window.removeEventListener("pageshow", check);
      window.removeEventListener("focus", check);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);
  return <Link className="button solid" href={signedIn === false ? "/workspace/signup" : "/workspace"}>
    {signedIn === null ? "Open workspace" : signedIn ? "Enter the workspace" : "Create a workspace"} <ArrowRight size={17}/>
  </Link>;
}
