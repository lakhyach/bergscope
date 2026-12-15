import { useState, useRef, type ReactNode } from "react";
import Link from "next/link";
import { LayoutGrid, Layers, Database, Bell, ChartColumn, KeyRound, Users, CreditCard, Settings, RefreshCw, Upload, Play, Maximize, Copy, ArrowRight, Ellipsis, Menu, X, CheckCircle } from "lucide-react";
import { BergscopeMark } from "./brand-mark";
import "./dashboard.css";

const pages = [
  ["overview","Overview",LayoutGrid],["runs","Evidence runs",Layers],["monitor","Catalog monitors",Database],
  ["alerts","Alerts",Bell],["reports","Reports",ChartColumn],["keys","API keys",KeyRound],
  ["team","Team",Users],["billing","Billing",CreditCard],["settings","Settings",Settings]
] as const;
export type PageId = typeof pages[number][0];
type Summary = {
  observedBytes?: number; wastedBytes: number; monthlyUsd: string; findings: number; versions: number;
  tables?: number; coverageIssues?: number; snapshots?: number; unpricedBytes: number;
  storageMix?: Record<string, number>; referenceCounts?: Record<string,number>;
};
export type DashboardRun = {
  id:string; created_at:string; changed_at?:string; status:string; summary?:Summary|null;
  scope?:{bucket:string;prefix:string}; fingerprint?:string;
};
type Props = {
  tab:PageId; current:{name:string;role:string;id:string}; runs:DashboardRun[];
  billing?:{account:{plan:string}|null;runLimit:number;usedRuns:number}; monitors:number;
  runActivity:{day:string;runs:number}[]; alert?:string; dataReady:boolean; lastRefreshed:Date|null;
  refreshing:boolean; refresh:()=>void; go:(page:PageId)=>void; view:(id:string)=>void; children:ReactNode;
};
const colors = ["#a252ff","#bf94ff","#538eff","#43cfc6","#879be9"];
const fmt = (n?:number) => n?.toLocaleString("en-US") ?? "—";
function bytes(n?:number) {
  if(n == null) return "—";
  const i = Math.min(5,Math.floor(Math.log10(Math.max(1,n))/3));
  return Number((n / 1000**i).toFixed(2))+" "+["B","KB","MB","GB","TB","PB"][i];
}
function Spark({values,label}:{values:number[];label:string}) {
  const min=Math.min(...values), span=Math.max(1,Math.max(...values)-min);
  return <svg className="spark" role="img" aria-label={label} viewBox="0 0 120 24" preserveAspectRatio="none">
    <title>{label} · {values.join(", ")}</title>
    <polyline fill="none" stroke="currentColor" strokeWidth="1.2" vectorEffect="non-scaling-stroke"
      points={values.map((v,i)=>[i*120/Math.max(1,values.length-1),19-15*(v-min)/span].join(",")).join(" ")}/>
    {values.length===1 && <circle cx="2" cy="19" r="2" fill="currentColor"/>}
  </svg>;
}
const seq = (n:number)=>Array.from({length:n},(_,i)=>i);
function point(i:number,n:number,r:number) {
  return [430+r*Math.cos(i*2*Math.PI/n),200+r*Math.sin(i*2*Math.PI/n)];
}
function MapArt({items,ink="orbitInk"}:{ink?:string;items:[string,number|undefined][]}) {
  const [focus,setFocus]=useState(0);
  return <div className="nebula">
    <svg viewBox="0 0 860 400" aria-hidden="true">
      <defs><linearGradient id={ink}><stop stopColor="#9dcaff"/><stop offset=".45" stopColor="#a35aff"/><stop offset="1" stopColor="#72a5ff"/></linearGradient></defs>
      {seq(310).map(i=><circle key={i} cx={430+Math.sin(i*38)*((i*23)%430)} cy={200+Math.cos(i*127)*((i*17)%195)} r={i%4*.45+.38} fill={i%3?"white":"#995cff"} opacity=".55"/>)}
      <g className="orbit-spin" stroke="white" fill="none" strokeWidth=".65">
        {seq(28).map(i=><ellipse key={i} cx="430" cy="200" rx={80+i*3.9} ry={68+i*4.5} transform={"rotate("+i*51+" 430 200)"} opacity=".65"/>)}
        {seq(16).map(i=><polygon key={i} points={seq(6).map(j=>point(j+i/16,6,48+i*2.9).join(",")).join(" ")} opacity=".68"/>)}
        {seq(48).map(i=><circle key={i} cx={point(i,48,60+i%7*15)[0]} cy={point(i,48,60+i%7*15)[1]} r={i%3+1} fill="white"/>)}
      </g>
      <g className="orbit-loop" fill="white">
        <path d="M430 43 C500 35 508 68 558 90 S574 154 591 199 S559 257 559 300 S484 337 450 357 S383 342 341 331 S314 266 281 231 S282 169 284 128 S340 104 357 65 S400 49 430 43Z" stroke={"url(#"+ink+")"} fill="none"/>
        {[[430,43],[558,90],[591,199],[559,300],[450,357],[341,331],[281,231],[284,128],[357,65]].map(([x,y],i)=><circle key={i} cx={x} cy={y} r={i%5===focus?5:3} stroke={colors[i%5]} strokeWidth="2"/>)}
      </g>
    </svg>
    <BergscopeMark/>
    <div className="map-legend">{items.map(([name,n],i)=><button key={name} aria-pressed={i===focus} onClick={()=>setFocus(i)}><i style={{background:colors[i]}}/>{name}{focus===i && " · "+fmt(n)}</button>)}</div>
  </div>;
}
function Waves(){
  return <svg className="waves" viewBox="0 0 240 70" aria-hidden="true">
    <defs><linearGradient id="mixInk">{["#00cb92","#55adff","#8841ff","#fe59bb","#ffb136"].map((c,i)=><stop key={c} offset={i/4} stopColor={c}/>)}</linearGradient></defs>
    {seq(18).map(i=><path key={i} d={"M0 35 "+seq(121).map(j=>"L"+j*2+" "+(35+Math.sin(j/11+i*.34)*Math.sin(j/38)* (12+i*.8))).join(" ")} fill="none" stroke="url(#mixInk)" opacity=".34"/>)}
  </svg>;
}

export function Dashboard(p:Props) {
  const {tab,current,runs,billing,go}=p;
  const [panel,setPanel]=useState("Overview");
  const [menu,setMenu]=useState(false);
  const [copy,setCopy]=useState("");
  const dialog=useRef<HTMLDialogElement>(null);
  const latest=runs[0];
  const completed=runs.filter(r=>r.status==="completed");
  const report=completed[0], s=report?.summary;
  const duration=latest?.changed_at && ["failed","completed"].includes(latest.status) ? Math.max(0,Math.round((Date.parse(latest.changed_at)-Date.parse(latest.created_at))/1000)):null;
  const percent=billing?.runLimit ? Math.round(billing.usedRuns*100/billing.runLimit) : null;
  const plan=billing?.account?.plan.replaceAll("_"," ");
  const activity=p.runActivity.slice(-30).map(a=>a.runs);
  const history=completed.slice(0,20).reverse().flatMap(r=>r.summary?[r.summary]:[]);
  const items:[string,number|undefined][]=[["Metadata",s?.referenceCounts?.metadata],["Snapshots",s?.snapshots],["Manifests",s?.referenceCounts?.manifests],["Data files",s?.referenceCounts?.data],["Versions",s?.versions]];
  const navigate=(id:PageId)=>{setMenu(false);go(id);};
  const open=()=>report?p.view(report.id):go("runs");
  const map=<MapArt items={items}/>;
  const summary=[["Retained runs",runs.length],["Successful runs",completed.length],["Failed runs",runs.filter(r=>r.status==="failed").length],["Scanned storage",bytes(s?.observedBytes)],["Recoverable",bytes(s?.wastedBytes)]];
  return <div className="workspace-account ice">
    <aside className="ice-side">
      <Link href="/" className="ice-brand"><BergscopeMark/><span>Bergscope<small>Iceberg Analytics</small></span></Link>
      <button className="ice-toggle" aria-label="Navigation" aria-expanded={menu} onClick={()=>setMenu(!menu)}>{menu?<X/>:<Menu/>}</button>
      <nav className={menu?"shown":""} aria-label="Workspace">
        {pages.map(([id,name,Icon])=> (id==="billing" && current.role!=="owner") || (id==="keys" && current.role==="member") ? null :
          <button key={id} aria-current={tab===id?"page":undefined} onClick={()=>navigate(id)}><Icon/>{name}</button>)}
        <div className="ice-spacer"/>
        <button onClick={()=>navigate("settings")}><BergscopeMark/><span>{current.name}<small>{plan?plan+" plan":current.role}</small></span></button>
        <button onClick={()=>navigate("settings")}><Settings/>Workspace settings</button>
        <small><Link href="/docs">Documentation</Link> · <Link href="/contact">Support</Link><br/>© {new Date().getFullYear()} Bergscope</small>
      </nav>
    </aside>
    <div className="ice-body">
      <h1 className={tab==="overview"?"ice-hidden":"ice-title"}>{pages.find(([id])=>id===tab)?.[1]}</h1>
      <header className="ice-top">
        <button onClick={()=>go("monitor")}><i style={{background:p.monitors?"#16c78c":"#a8a3bc"}}/><span>{!p.dataReady?"Loading…":p.monitors?"Monitor Active":"No active monitors"}<small>Iceberg storage monitoring</small></span></button>
        <button onClick={()=>go("runs")}><span><small>Latest run</small><b className={latest?.status==="completed"?"good":""}>{latest?.status??"—"}</b></span><Spark values={activity} label="Accepted runs per day · 30 days"/></button>
        <button onClick={open}><span><small>Tables</small>{fmt(s?.tables)}</span><span><small>Duration</small>{duration===null?"—":[Math.floor(duration/3600),Math.floor(duration/60)%60,duration%60].map(v=>String(v).padStart(2,"0")).join(":")}</span></button>
        <button onClick={()=>go(current.role==="owner"?"billing":"settings")}><span className="quota"/><span><small>Run quota</small>{percent===null?"—":percent+"%"}</span><Ellipsis/></button>
      </header>
      <div className="workspace-stage">{p.children}</div>
      {tab==="overview" && <div className="ice-layout">
        <section className="ice-center">
          <div className="ice-totals">
            <div>Observed storage<strong>{bytes(s?.observedBytes)}</strong><small>{report?"Latest completed scan":"No completed scans"}</small></div>
            <div className="halo"><BergscopeMark/></div>
            <div>Recoverable<strong>{bytes(s?.wastedBytes)}</strong><small>{s?.coverageIssues?"Check coverage":"Estimated candidates"}</small></div>
          </div>
          <section className="ice-map pane">
            <div><h2>Storage map (Apache Iceberg)</h2><small>{report?"Storage layout and object distribution":"Upload a bundle to see storage counts"}</small></div>
            <button onClick={()=>dialog.current?.showModal()}>Expand view <Maximize size={14}/></button>
            {map}
          </section>
          <dialog ref={dialog} aria-label="Storage map"><button onClick={()=>dialog.current?.close()} aria-label="Close map"><X/></button><MapArt items={items} ink="expandedInk"/></dialog>
          <div className="ice-cards">
            <section className="pane"><h2>Monitor overview</h2>
              {["Storage","Snapshots","Manifests","Data files"].map((label,i)=><div key={label} className="ice-row"><Layers size={14}/>{label}<Spark label={label+" by run"} values={history.flatMap(h=>[h.observedBytes,h.snapshots,h.referenceCounts?.manifests,h.referenceCounts?.data][i]??[])}/><b>{i?fmt(items[i][1]):bytes(s?.observedBytes)}</b></div>)}
            </section>
            <section className="pane"><h2>Storage mix</h2><Waves/><div className="ice-mix">
              {["data","manifests","metadata","other"].map((k,i)=><span key={k} title={bytes(s?.storageMix?.[k])}><i style={{background:["#19bf94","#5995ff","#b055ff","#ffb136"][i]}}/>{["Data files","Manifests","Metadata","Other"][i]} {s?.storageMix && s.observedBytes? (100*s.storageMix[k]/s.observedBytes).toFixed(1)+"%":"—"}</span>)}</div>
            </section>
            <button className="pane" onClick={open}><h2>Tables</h2><Layers className="stack"/><strong>{fmt(s?.tables)}</strong><small>Iceberg tables</small></button>
            <button className="pane" onClick={()=>go("alerts")}><h2>Latest alert</h2><span>{p.alert?.replaceAll("_"," ")??(p.dataReady?"No active alerts":"Loading…")}</span><small>{s?fmt(s.findings)+" findings in last report":"Monitor incidents"}</small><Spark values={history.map(h=>h.findings)} label="Findings by run"/></button>
          </div>
        </section>

        <aside className="ice-summary pane">
          <h2>Evidence summary</h2><div className="halo"><BergscopeMark/></div>
          <Spark values={activity} label="Daily activity"/>
          <div className="ice-tabs">{["Overview","Scope","Findings","Exports"].map(t=><button key={t} aria-pressed={panel===t} onClick={()=>setPanel(t)}>{t}</button>)}</div>
          {panel==="Overview"?<>
            <div className="pane">Storage estimate<strong>{s?"$"+Number(s.monthlyUsd).toFixed(2):"—"} / month</strong><small>Estimated recoverable cost{s?.unpricedBytes?" · partial":""}</small><Spark label="Monthly estimate by run" values={history.map(h=>Number(h.monthlyUsd))}/></div>
            <div className="pane">Run status<strong className={latest?.status==="completed"?"good":""}>{latest?.status==="completed" && <CheckCircle size={16}/>} {latest?.status??"—"}</strong><small>{latest?new Date(latest.created_at).toLocaleString():"No runs yet"}</small></div>
            {billing && <div className="pane">Monthly runs<strong>{billing.usedRuns} / {billing.runLimit}</strong><progress value={billing.usedRuns} max={billing.runLimit||1}/></div>}
            <div className="pane">Signed report<small>SHA-256</small>{report?.fingerprint?<button title={report.fingerprint} onClick={async()=>{
              try {await navigator.clipboard.writeText(report.fingerprint!); setCopy(report.fingerprint!);} catch {setCopy("failed");}
            }}>{copy==="failed"?report.fingerprint:copy===report.fingerprint?"Copied":report.fingerprint.slice(0,19)+"…"} <Copy size={15}/></button>:"—"}</div>
          </>:!report?<p>No completed report yet.</p>:panel==="Scope"?<div className="pane">Latest completed scope<strong>{report.scope?"s3://"+report.scope.bucket+"/"+report.scope.prefix:"—"}</strong>{fmt(s?.versions)} versions</div>:panel==="Findings"?<div className="pane">Findings<strong>{fmt(s?.findings)}</strong>Coverage issues · {fmt(s?.coverageIssues)}<small>Review the full evidence before cleanup.</small></div>:
          <a className="pane" href={"/api/workspaces/"+current.id+"/scans/"+report.id+"/export/bundle"}>Download replay bundle ↓</a>}
          <button className="ice-primary" onClick={open}>{report?"View report":"Start first run"}<ArrowRight size={18}/></button>
        </aside>
        <section className="ice-bottom pane">
          <div><h2 title="Latest 100 retained runs">Workspace summary</h2><div>{summary.map(([k,v])=><span key={k}><small>{k}</small>{p.dataReady?v:"—"}</span>)}</div></div>
          <div><h2>Quick actions</h2><div>
            <button disabled={p.refreshing} title={p.lastRefreshed?.toLocaleString()} onClick={p.refresh}><RefreshCw/>{p.refreshing?"Updating":"Refresh"}</button>
            <button onClick={()=>go("runs")}><Upload/>Upload bundle</button>
            <button className="ice-primary" onClick={()=>go(current.role==="member"?"runs":"monitor")}><Play/>New run</button>
          </div></div>
        </section>
      </div>}
    </div>
  </div>;
}
