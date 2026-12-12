"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowLeft, ArrowRight, Cloud, FileCheck2, GitBranch, HardDrive, Layers3, ScanSearch, ShieldCheck } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import type { LucideIcon } from "lucide-react";

type SolutionPathStep = { title: string; detail: string; icon: LucideIcon };

const solutions = [
  {
    id: "storage", tab: "Storage recovery", label: "01 / STORAGE COST", title: "Recover spend hidden between snapshots and S3.",
    description: "Trace each Iceberg reference to its physical object versions. See which bytes are unreachable, what remains retained, and the storage cost your team can verify.",
    points: ["Find orphan data and delete files across expired snapshots", "Count noncurrent versions hidden behind delete markers", "Export a measured recovery estimate for the platform team"],
    href: "/calculator", link: "Estimate recoverable cost", icon: ScanSearch,
    path: [{title:"Iceberg catalog", detail:"Snapshots · manifests", icon:Layers3}, {title:"Reachability engine", detail:"Declared references", icon:GitBranch}, {title:"S3 object versions", detail:"Eligible bytes · cost", icon:HardDrive}] satisfies SolutionPathStep[],
    result: "RECOVERABLE BYTES · COST ESTIMATE",
  },
  {
    id: "deletion", tab: "Deletion evidence", label: "02 / DELETION RIGHTS", title: "Show what a purge actually removed.",
    description: "Verify a defined table, partition, or retention window against active Iceberg snapshots and every object version the read-only role can observe.",
    points: ["Separate verified purges from retained objects and unknowns", "Record permissions and lifecycle limits alongside each check", "Share a signed, replayable workpaper with an auditor"],
    href: "/verify", link: "Verify a sample workpaper", icon: FileCheck2,
    path: [{title:"Deletion request", detail:"Table · partition · window", icon:FileCheck2}, {title:"Evidence checks", detail:"Graph · versions · scope", icon:ShieldCheck}, {title:"Signed workpaper", detail:"Verdict · SHA-256", icon:GitBranch}] satisfies SolutionPathStep[],
    result: "VERDICT · RETAINED / PURGED / UNKNOWN",
  },
  {
    id: "monitor", tab: "Catalog monitoring", label: "03 / PLATFORM OPERATIONS", title: "Catch storage and policy drift across catalogs.",
    description: "Keep recurring read-only captures comparable over time. Surface changed catalog settings, new storage leaks, and incomplete observations in one workspace.",
    points: ["Track namespaces, tables, and storage scopes over time", "Compare drift without copying table rows", "Give platform teams a shared evidence history"],
    href: "/workspace", link: "Explore the workspace", icon: Cloud,
    path: [{title:"Catalog scopes", detail:"Namespaces · tables", icon:Layers3}, {title:"Scheduled captures", detail:"Read only · metadata", icon:ScanSearch}, {title:"Drift timeline", detail:"Changes · evidence", icon:FileCheck2}] satisfies SolutionPathStep[],
    result: "MONITORED SCOPES · CHANGE HISTORY",
  },
];

export function Solutions() {
  const [active, setActive] = useState(0);
  const [direction, setDirection] = useState(1);
  const reduceMotion = useReducedMotion();
  const move = (delta: number) => {
    setDirection(delta);
    setActive(current => (current + delta + solutions.length) % solutions.length);
  };
  const select = (index: number) => {
    if (index === active) return;
    setDirection(index > active ? 1 : -1);
    setActive(index);
  };
  const solution = solutions[active];
  const Icon = solution.icon;
  return <div className="solutions-explorer">
    <div className="solutions-tabs" role="tablist" aria-label="Bergscope solutions">
      {solutions.map((item, index) => <button key={item.id} id={`solution-tab-${item.id}`} type="button" role="tab" aria-selected={active === index} aria-controls="solution-panel" tabIndex={active === index ? 0 : -1} onKeyDown={event => {
        if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
          event.preventDefault();
          const next = (index + (event.key === "ArrowRight" ? 1 : -1) + solutions.length) % solutions.length;
          select(next);
          document.getElementById(`solution-tab-${solutions[next].id}`)?.focus();
        }
      }} onClick={() => select(index)}><span>{String(index + 1).padStart(2, "0")}</span>{item.tab}</button>)}
    </div>
    <AnimatePresence mode="wait" initial={false}>
    <motion.div className="solutions-panel" id="solution-panel" role="tabpanel" aria-labelledby={`solution-tab-${solution.id}`} key={solution.id} custom={direction}
      variants={{
        enter: (navigationDirection: number) => reduceMotion ? { opacity: 0 } : { opacity: 0, x: navigationDirection * 30 },
        center: { opacity: 1, x: 0 },
        exit: (navigationDirection: number) => reduceMotion ? { opacity: 0 } : { opacity: 0, x: navigationDirection * -22 },
      }}
      initial="enter" animate="center" exit="exit"
      transition={{ duration: reduceMotion ? 0.12 : 0.34, ease: [0.22, 0.72, 0.22, 1] }}>
      <div className="solutions-panel-copy"><p className="solution-index">{solution.label}</p><h3>{solution.title}</h3><p>{solution.description}</p>
        <ul>{solution.points.map(point => <li key={point}><ShieldCheck aria-hidden="true"/>{point}</li>)}</ul>
        <Link href={solution.href}>{solution.link}<ArrowRight size={16}/></Link>
      </div>
      <div className="solution-diagram" aria-label={`${solution.tab} workflow diagram`}>
        <div className="solution-diagram-top"><span><Icon size={14}/> BERGSCOPE · {solution.tab.toUpperCase()}</span><span>● OBSERVED SCOPE</span></div>
        <div className="solution-diagram-caption"><span>OBSERVED INPUT</span><span>BERGSCOPE ANALYSIS</span><span>REVIEWABLE OUTPUT</span></div>
        <div className="solution-path">{solution.path.map(({title, detail, icon: StepIcon}, index) => <motion.div className="solution-path-step" key={title}
          initial={reduceMotion ? false : { opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: reduceMotion ? 0 : .2, delay: reduceMotion ? 0 : index * .055, ease: [.2, .75, .25, 1] }}>
          <div className="solution-path-node"><span><StepIcon/></span><strong>{title}</strong><small>{detail}</small></div>
          {index < solution.path.length - 1 && <div className="solution-path-arrow" aria-hidden="true"><i/><ArrowRight size={17}/></div>}
        </motion.div>)}</div>
        <div className="solution-diagram-foot"><span><ShieldCheck size={14}/> METADATA ONLY · READ ONLY · REPLAYABLE</span><span>{solution.result}</span></div>
      </div>
    </motion.div>
    </AnimatePresence>
    <div className="solutions-controls"><span>{String(active + 1).padStart(2,"0")} <i>/</i> {String(solutions.length).padStart(2,"0")}</span><div><button type="button" aria-label="Previous solution" onClick={() => move(-1)}><ArrowLeft/></button><button type="button" aria-label="Next solution" onClick={() => move(1)}><ArrowRight/></button></div></div>
  </div>;
}
