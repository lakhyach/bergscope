"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

export function WorkspaceEntryLink() {
  const [signedIn, setSignedIn] = useState(false);
  useEffect(() => {
    let active = true;
    const check = () => {
      void fetch("/api/auth/me", { cache: "no-store" }).then(response => {
        if (active && (response.ok || response.status === 401 || response.status === 403)) {
          setSignedIn(response.ok);
        }
      }).catch(() => { /* Keep the public entry point available during outages. */ });
    };
    check();
    window.addEventListener("pageshow", check);
    window.addEventListener("focus", check);
    return () => {
      active = false;
      window.removeEventListener("pageshow", check);
      window.removeEventListener("focus", check);
    };
  }, []);
  return <Link className="button solid" href={signedIn ? "/workspace" : "/workspace/signup"}>
    {signedIn ? "Enter the workspace" : "Create a workspace"} <ArrowRight size={17}/>
  </Link>;
}
