import { useState, useRef, type ReactNode } from "react";
import Link from "next/link";
import { LayoutGrid, Layers, Database, File, Sheet, Bell, ChartColumn, KeyRound, Users, CreditCard, Settings, RefreshCw, Upload, Play, Maximize, Copy, ArrowRight, Ellipsis, Menu, X, CheckCircle } from "lucide-react";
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
  source?:string|null; captured_at?:string|null; kind?:string;
  scope?:{bucket:string;prefix:string}; fingerprint?:string;
};
export type DashboardSummary = {
  runs: { retained:number; completed:number; failed:number; practice_retained:number; practice_completed:number };
  latestCustomerRun?:DashboardRun|null;
  incidents?: { active:number; unacknowledged:number };
  alertActivity: { day:string; alerts:number }[];
};
type Props = {
  tab:PageId; current:{name:string;role:string;id:string}; runs:DashboardRun[];
  billing?:{account:{plan:string}|null;runLimit:number;usedRuns:number}; monitors:number;
  runActivity:{day:string;runs:number}[]; alert?:string; aggregate?:DashboardSummary; dataReady:boolean; unavailable:string[]; lastRefreshed:Date|null;
  refreshing:boolean; refresh:()=>void; go:(page:PageId)=>void; view:(id:string)=>void; children:ReactNode;
  startRun:(upload:boolean)=>void;
};
const colors = ["#a252ff","#bf94ff","#538eff","#43cfc6","#879be9"];
const priceAvailable = (s?: Summary | null) => !!s && !(s.unpricedBytes > 0 && s.unpricedBytes >= s.wastedBytes);
const fmt = (n?:number) => n?.toLocaleString("en-US") ?? "—";
function bytes(n?:number) {
  if(n == null) return "—";
  const i = Math.min(5,Math.floor(Math.log10(Math.max(1,n))/3));
  return Number((n / 1000**i).toFixed(2))+" "+["B","KB","MB","GB","TB","PB"][i];
}
function Spark({values:rawValues,label}:{values:number[];label:string}) {
  const values=rawValues.filter(Number.isFinite);
  if (!values.length) return <small className="spark-empty">No history</small>;
  const min=Math.min(...values), span=Math.max(...values)-min;
  const points=values.map((v,i)=>[values.length===1?60:1+118*i/(values.length-1),span?18-12*(v-min)/span:12]);
  const path=points.map(([x,y],i)=>{
    if (!i) return "M"+x+","+y;
    const [px,py]=points[i-1], dx=(x-px)*.38;
    return "C"+[px+dx,py,x-dx,y,x,y].join(" ");
  }).join(" ");
  const title=label+" · "+(values.length===1?"One measurement: "+values[0]:values.join(", "));
  return <svg className="spark" role="img" aria-label={title} viewBox="0 0 120 24" preserveAspectRatio="none">
    <title>{title}</title>
    <path d={path} fill="none" stroke="currentColor" strokeWidth="1.05" vectorEffect="non-scaling-stroke"/>
    {points.length===1 && <circle cx="60" cy="12" r="2" fill="currentColor"/>}
  </svg>;
}
const seq = (n:number)=>Array.from({length:n},(_,i)=>i);
function point(i:number,n:number,r:number) {
  return [430+r*Math.cos(i*2*Math.PI/n),200+r*Math.sin(i*2*Math.PI/n)];
}
const stars=seq(540).map(i=>{
  const [x,y]=point(i*137.508,360,Math.sqrt((i*71)%541/541)*200);
  return <circle key={i} cx={430+(x-430)*2.17} cy={y} r={.4+i%6*.24} fill={i%3===1?"#9264ff":"white"} opacity={i%3===1?".51":".92"}/>;
});
const mesh=seq(4).map(r=>{
  const nodes=seq(12).map(i=>point(i+r*.5,12,36+r*18));
  return <g key={r}>{nodes.map(([x,y],i)=><g key={i}>
    <path d={"M"+nodes[(i+1)%12]+"L"+[x,y]+"L"+point(i+r*.5+.5,12,54+r*18)+"L"+nodes[(i+1)%12]} fill="none" stroke="white" strokeWidth=".7" opacity=".78"/>
    <circle cx={x} cy={y} r={i%3===0?2.1:1} fill="white"/>
  </g>)}</g>;
});
function MapArt({items,focus,setFocus,ink="orbitInk"}:{focus:number;setFocus:(i:number)=>void;ink?:string;items:[string,number|undefined][]}) {
  const count=items[focus][1];
  const density=count?Math.min(8,Math.ceil(Math.log10(count+1))):0;
  const frames=seq(5).map(phase=>seq(24).map(i=>point(i+.3,24,
    153+12*Math.sin(i*1.8+phase*Math.PI/2)+8*Math.cos(i*2.7)+density*Math.sin(i*.8))));
  const nodes=frames[0];
  const outlines=frames.map(frame=>"M"+frame[0]+frame.map(([x,y],i)=>{
    const [a,b]=frame[(i+23)%24], [c,d]=frame[(i+1)%24], [e,f]=frame[(i+2)%24];
    return "C"+[x+(c-a)/6,y+(d-b)/6,c-(e-x)/6,d-(f-y)/6,c,d].join(" ");
  }).join(" "));
  const waveName=ink+"Wave";
  return <div className="nebula">
    <svg viewBox="0 0 860 400" aria-hidden="true">
      <defs><linearGradient id={ink}><stop stopColor="#71b8ff"/><stop offset=".45" stopColor="#9b45ff"/><stop offset="1" stopColor="#689eff"/></linearGradient></defs>
      <g className="ice-dust">{stars}</g>
      <g transform="translate(430 200) scale(1.18) translate(-430 -200)">
      <g className="orbit-spin">
        {seq(23).map(i=><ellipse key={i} cx="430" cy="200" rx={74+i*4.8} ry={67+i*4.2} transform={"rotate("+i*51+" 430 200)"} fill="none" stroke={i%4?"white":"#c7a7fc"} strokeWidth=".6" opacity=".55"/>)}
        {mesh}
      </g>
      {[1,2,3].map(layer=><g key={layer} className={"ice-stars layer"+layer}>
        {seq(36+density*5).map(i=>{
          const [x,y]=point(i*137+layer*41,360,39+(i*53+layer*23)%112);
          return <circle key={i} cx={x} cy={y} r={.45+i%7*.22} fill={i%8?"white":colors[focus]}/>;
        })}
      </g>)}
      <style>{`@keyframes ${waveName}{${outlines.map((d,i)=>`${i*25}%{d:path("${d}")}`).join("")}}`+
        nodes.map((_,n)=>`@keyframes ${waveName}Node${n}{${frames.map((f,i)=>
          `${i*25}%{cx:${f[n][0]}px;cy:${f[n][1]}px}`).join("")}}`).join("")}</style>
      <g fill="white">
        <path className="map-wave" style={{animationName:waveName}} d={outlines[0]} stroke={"url(#"+ink+")"} strokeWidth="1.1" fill="none"/>
        {nodes.map(([x,y],i)=><circle key={i} cx={x} cy={y} style={{animationName:waveName+"Node"+i,animationDuration:"8s",animationTimingFunction:"ease-in-out",animationIterationCount:"infinite"}} r={i%5===focus?3.3:1.95} stroke={colors[i%5]} strokeWidth={i%5===focus?1.7:1} className={i%5===focus?"ice-beacon":""}/>)}
      </g>
      </g>
    </svg>
    <BergscopeMark/>
    <div className="map-legend">{items.map(([name,n],i)=><button key={name} aria-pressed={i===focus} onClick={()=>setFocus(i)}><i style={{background:colors[i]}}/>{name}{focus===i && " · "+fmt(n)}</button>)}</div>
  </div>;
}
function Waves({mix}:{mix?:Record<string,number>}) {
  const total=Object.values(mix??{}).reduce((a,b)=>a+b,0);
  if(!total) return <small>Storage mix unavailable</small>;
  return <svg className="waves" viewBox="0 0 240 70" aria-hidden="true">
    <defs><linearGradient id="mixInk">{["#00cb92","#55adff","#8841ff","#fe59bb","#ffb136"].map((c,i)=><stop key={c} offset={i/4} stopColor={c}/>)}</linearGradient></defs>
    {["data","manifests","metadata","other"].map((key,i)=>{
      const share=(mix?.[key]??0)/total;
      if(!share) return null;
      const y=[31,35,44,34][i],x=26+i*63;
      return <g className={"wave-strand strand"+i} key={key}>
        {seq(9).map(j=>{
          const amplitude=11+Math.sqrt(share)*6+(j-4)*2.5;
          const wave=seq(51).map(k=>{
            const dx=k*5-5-x;
            return (k?"L":"M")+(x+dx)+","+(y+amplitude*Math.sin(dx*.041)*(i%2?1:-1)+Math.sin(dx*.024)*(j-4)*2);
          }).join(" ");
          return <path key={j} d={wave} fill="none" stroke="url(#mixInk)" strokeWidth={j===4?2:.78} opacity={j===4?.85:.24}/>;
        })}
        <circle cx={x} cy={y} r={2+Math.sqrt(share)*2} fill="white" stroke={["#10cca4","#539eff","#ad58ff","#ffad39"][i]} strokeWidth="2"/>
      </g>;
    })}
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
  const report=p.aggregate?.latestCustomerRun ?? completed.find(r=>r.source !== "Synthetic sandbox"), s=report?.summary;
  const scansUnavailable=p.unavailable.includes("scans");
  const summaryUnavailable=p.unavailable.includes("dashboard/summary");
  const activityUnavailable=p.unavailable.includes("scans/activity");
  const incidentsUnavailable=p.unavailable.includes("alert-incidents");
  const duration=latest?.changed_at && ["failed","completed"].includes(latest.status) ? Math.max(0,Math.round((Date.parse(latest.changed_at)-Date.parse(latest.created_at))/1000)):null;
  const percent=billing?.runLimit ? Math.round(billing.usedRuns*100/billing.runLimit) : null;
  const plan=billing?.account?.plan.replaceAll("_"," ");
  const activity=p.runActivity.slice(-30).map(a=>a.runs);
  const history=completed.filter(r=>r.source !== "Synthetic sandbox")
    .slice(0,20).reverse().flatMap(r=>r.summary?[r.summary]:[]);
  const items:[string,number|undefined][]=[["Metadata",s?.referenceCounts?.metadata],["Snapshots",s?.snapshots],["Manifests",s?.referenceCounts?.manifests],["Data files",s?.referenceCounts?.data],["Versions",s?.versions]];
  const navigate=(id:PageId)=>{setMenu(false);go(id);};
  const open=()=>report?p.view(report.id):go("runs");
  const [focus,setFocus]=useState(0);
  const summary=[["Retained runs",fmt(p.aggregate?.runs.retained)],["Successful runs",fmt(p.aggregate?.runs.completed)],["Failed runs",fmt(p.aggregate?.runs.failed)],["Scanned storage",bytes(s?.observedBytes)],["Recoverable",bytes(s?.wastedBytes)]];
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
        <button onClick={()=>go("monitor")}><i style={{background:p.monitors?"#16c78c":"#a8a3bc"}}/><span>{p.unavailable.includes("monitors")?"Monitor status unavailable":!p.dataReady?"Loading…":p.monitors?"Monitor Active":"No active monitors"}<small>Iceberg storage monitoring</small></span></button>
        <button onClick={()=>go("runs")}><span><small>{latest?.source === "Synthetic sandbox" ? "Latest run · practice" : "Latest customer run"}</small><b className={latest?.status==="completed"?"good":""}>{scansUnavailable?"Unavailable":latest?.status??"—"}</b></span>{!activityUnavailable && <Spark values={activity} label="Accepted runs per day · 30 days, including practice"/>}</button>
        <button onClick={open}><span><small>Tables</small>{fmt(s?.tables)}</span><span><small>Duration</small>{duration===null?"—":[Math.floor(duration/3600),Math.floor(duration/60)%60,duration%60].map(v=>String(v).padStart(2,"0")).join(":")}</span></button>
        <button onClick={()=>go(current.role==="owner"?"billing":"settings")}><span className="quota" style={{background:"conic-gradient(var(--ds-violet) "+(percent??0)+"%,var(--ops-line) 0)"}}/><span><small>Run quota</small>{percent===null?"—":percent+"%"}</span><Ellipsis/></button>
      </header>
      {tab !== "overview" && <div className="workspace-stage" key={tab}>{p.children}</div>}
      {tab==="overview" && <div className="ice-layout">
        <section className="ice-center">
          <div className="ice-totals">
            <div>Observed storage<strong>{bytes(s?.observedBytes)}</strong><small>{scansUnavailable?"Last available data":report?"Latest customer scan":"No customer scans"}</small></div>
            <div className="halo"><BergscopeMark/></div>
            <div>Recoverable<strong>{bytes(s?.wastedBytes)}</strong><small>{s?.coverageIssues?"Check coverage":"Estimated candidates"}</small></div>
          </div>
          <section className="ice-map pane">
            <div><h2>Storage map (Apache Iceberg)</h2><small>{report?"Reference schematic · select a category for its observed count":"Upload a bundle or connect a read-only scope"}</small></div>
            {report && <button onClick={()=>dialog.current?.showModal()}>Expand view <Maximize size={14}/></button>}
            {report ? <MapArt {...{items,focus,setFocus}}/> : <div className="map-empty" role="status">
              {scansUnavailable ? "Scan data unavailable. Refresh to try again." : p.dataReady ? "Complete an evidence run to populate the storage map." : "Loading evidence runs…"}
            </div>}
          </section>
          <dialog ref={dialog} aria-label="Storage map"><button onClick={()=>dialog.current?.close()} aria-label="Close map"><X/></button><MapArt {...{items,focus,setFocus}} ink="expandedInk"/></dialog>
          <div className="ice-cards">
            <section className="pane"><h2>Evidence overview</h2>
              {["Storage","Snapshots","Manifests","Data files"].map((label,i)=><div key={label} className="ice-row">{[Database,Layers,Sheet,File].map((Icon,j)=>i===j?<Icon key={j} size={14}/>:null)}{label}<Spark label={label+" by run"} values={history.flatMap(h=>[h.observedBytes,h.snapshots,h.referenceCounts?.manifests,h.referenceCounts?.data][i]??[])}/><b>{i?fmt(items[i][1]):bytes(s?.observedBytes)}</b></div>)}
            </section>
            <section className="pane"><h2>Storage mix</h2><Waves mix={s?.storageMix}/><div className="ice-mix">
              {["data","manifests","metadata","other"].map((k,i)=><span key={k} title={bytes(s?.storageMix?.[k])}><i style={{background:["#19bf94","#5995ff","#b055ff","#ffb136"][i]}}/>{["Data files","Manifests","Metadata","Other"][i]} {s?.storageMix && s.observedBytes? (100*(s.storageMix[k]??0)/s.observedBytes).toFixed(1)+"%":"—"}</span>)}</div>
            </section>
            <button className="pane" onClick={open}><h2>Tables</h2><Layers className="stack"/><strong>{fmt(s?.tables)}</strong><small>Iceberg tables</small></button>
            <button className="pane" onClick={()=>go("alerts")}><h2>Latest alert</h2><span>{incidentsUnavailable?"Status unavailable":p.alert?.replaceAll("_"," ")??(summaryUnavailable?"Status unavailable":p.aggregate?.incidents?.active?"Active incidents":"No active alerts")}</span><small>{s?fmt(s.findings)+" findings in last report":"Monitor incidents"}</small>{!summaryUnavailable && <Spark values={p.aggregate?.alertActivity.map(day=>day.alerts)??[]} label="Alert events per day · 30 days"/>}</button>
          </div>
        </section>

        <aside className="ice-summary pane">
          <h2>Evidence summary</h2><div className="halo"><BergscopeMark/></div>
          <Spark values={history.flatMap(h=>h.versions??[])} label="Object versions by completed run"/>
          <div className="ice-tabs">{["Overview","Scope","Findings","Exports"].map(t=><button key={t} aria-pressed={panel===t} onClick={()=>setPanel(t)}>{t}</button>)}</div>
          {panel==="Overview"?<>
            <div className="pane">Storage estimate<strong>{priceAvailable(s)?"$"+Number(s?.monthlyUsd).toFixed(2):"—"} / month</strong><small>{s && !priceAvailable(s) ? "Candidate storage rates missing" : "Estimated recoverable cost"}{priceAvailable(s) && s?.unpricedBytes?" · partial":""}</small><Spark label="Monthly estimate by run" values={history.flatMap(h=>priceAvailable(h) && h.monthlyUsd!=null?[Number(h.monthlyUsd)]:[])}/></div>
            <div className="pane">Run status<strong className={latest?.status==="completed"?"good":""}>{latest?.status==="completed" && <CheckCircle size={16}/>} {latest?.status??"—"}</strong><small>{latest?"Started "+new Date(latest.created_at).toLocaleString():"No runs yet"}</small></div>
            {billing && <div className="pane">Monthly runs<strong>{billing.usedRuns} / {billing.runLimit}</strong><progress value={billing.usedRuns} max={billing.runLimit||1}/></div>}
            <div className="pane">Signed report<small>SHA-256</small>{report?.fingerprint?<button title={report.fingerprint} onClick={async()=>{
              try {await navigator.clipboard.writeText(report.fingerprint!); setCopy(report.fingerprint!);} catch {setCopy("failed");}
            }}>{copy==="failed"?report.fingerprint:copy===report.fingerprint?"Copied":report.fingerprint.slice(0,19)+"…"} <Copy size={15}/></button>:"—"}</div>
          </>:!report?<p>No completed report yet.</p>:panel==="Scope"?<div className="pane">Latest completed scope<strong>{report.scope?"s3://"+report.scope.bucket+"/"+report.scope.prefix:"—"}</strong>{fmt(s?.versions)} versions</div>:panel==="Findings"?<div className="pane">Findings<strong>{fmt(s?.findings)}</strong>Coverage issues · {fmt(s?.coverageIssues)}<small>Review the full evidence before cleanup.</small></div>:
          <a className="pane" href={"/api/workspaces/"+current.id+"/scans/"+report.id+"/export/bundle"}>Download replay bundle ↓</a>}
          <button className="ice-primary" onClick={open}>{report?"View report":"Start first run"}<ArrowRight size={18}/></button>
        </aside>
        <section className="ice-bottom pane">
          <div><h2 title="Customer evidence totals; synthetic practice is reported separately">Workspace summary</h2><div>{summary.map(([k,v],i)=><span key={k}><small>{k}</small>{i<3?summaryUnavailable?"—":v:scansUnavailable?"—":v}</span>)}</div>{(p.aggregate?.runs.practice_retained ?? 0)>0 && <small className="ice-practice-note">{fmt(p.aggregate?.runs.practice_retained)} synthetic practice {p.aggregate?.runs.practice_retained===1?"run":"runs"} excluded from customer evidence totals.</small>}</div>
          <div><h2>Quick actions</h2><div>
            <button disabled={p.refreshing} title={p.lastRefreshed?.toLocaleString()} onClick={p.refresh}><RefreshCw/>{p.refreshing?"Updating":"Refresh"}</button>
            <button onClick={()=>p.startRun(true)}><Upload/>Upload bundle</button>
            <button className="ice-primary" onClick={()=>p.startRun(false)}><Play/>New run</button>
          </div></div>
        </section>
      </div>}
      {tab === "overview" && <div className="workspace-stage overview-guidance">{p.children}</div>}
    </div>
  </div>;
}
