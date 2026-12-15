"use client";

import { useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { number, usd } from "@/lib/report";

export function Calculator() {
  const reduceMotion = useReducedMotion();
  const [current, setCurrent] = useState("1000");
  const [noncurrent, setNoncurrent] = useState("400");
  const [rate, setRate] = useState("0.023");
  const [recoverable, setRecoverable] = useState("85");
  const estimatedGb = (Number(current) + Number(noncurrent)) * Number(recoverable) / 100;
  const cost = estimatedGb * Number(rate);
  const recoveryShare = Math.max(0, Math.min(100, Number(recoverable) || 0));
  return <div className="calculator-grid">
    <form className="surface form-stack" onSubmit={(event) => event.preventDefault()}>
      <label>Unreferenced current objects (GiB)<input type="number" min="0" value={current} onChange={e => setCurrent(e.target.value)}/></label>
      <label>Unreferenced noncurrent versions (GiB)<input type="number" min="0" value={noncurrent} onChange={e => setNoncurrent(e.target.value)}/></label>
      <label>Storage rate in USD per GiB-month<input type="number" step="0.00001" min="0" value={rate} onChange={e => setRate(e.target.value)}/></label>
      <label>Eligible for recovery (%)<input type="number" min="0" max="100" value={recoverable} onChange={e => setRecoverable(e.target.value)}/></label>
    </form>
    <div className="surface calculator-result" aria-live="polite">
      <p className="eyebrow">ESTIMATED STORAGE CHARGE</p>
      {[current, noncurrent, rate, recoverable].some(v => !v || Number(v) < 0) || Number(recoverable) > 100 ?
        <p>Enter nonnegative values and a recovery percentage between 0 and 100.</p> :
        <><strong>{usd.format(cost)}<small> / month</small></strong>
          <p>{number.format(estimatedGb)} eligible GiB<br/>{usd.format(cost * 12)} estimated annual charge</p></>}
      <div className="recovery-gauge" role="meter" aria-label="Estimated recoverable share" aria-valuemin={0} aria-valuemax={100} aria-valuenow={recoveryShare}>
        <div><span>Recovery estimate</span><strong>{recoveryShare}%</strong></div>
        <div className="recovery-gauge-track"><motion.span initial={false} animate={{ scaleX: recoveryShare / 100 }}
          transition={reduceMotion ? { duration: 0 } : { type: "spring", stiffness: 150, damping: 24 }}/></div>
        <small>Share of candidate object storage considered eligible</small>
      </div>
      <p className="inline-note">AWS lists storage prices per binary GB, equivalent to GiB.</p>
      <p className="inline-note">Estimate excludes minimum retention charges, restore and API fees, taxes, replicas, and storage discounts.</p>
    </div>
  </div>;
}
