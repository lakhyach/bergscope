"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { motion, useReducedMotion } from "motion/react";
import { number, usd } from "@/lib/report";
import { planPrices, planPriceLabel, type PlanId } from "@/lib/plan-prices";

export function Calculator() {
  const router = useRouter();
  const reduceMotion = useReducedMotion();
  const [current, setCurrent] = useState("1000");
  const [noncurrent, setNoncurrent] = useState("400");
  const [rate, setRate] = useState("0.023");
  const [recoverable, setRecoverable] = useState("85");
  const [reviewCost, setReviewCost] = useState("0");
  const [months, setMonths] = useState("12");
  const [plan, setPlan] = useState<PlanId>("platform");
  const [shareStatus, setShareStatus] = useState("");
  const [shareUrl, setShareUrl] = useState("");
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const selectedPlan = params.get("plan");
    if (selectedPlan && Object.prototype.hasOwnProperty.call(planPrices, selectedPlan)) {
      queueMicrotask(() => setPlan(selectedPlan as PlanId));
    }
    const fields = [["current", setCurrent], ["noncurrent", setNoncurrent], ["rate", setRate],
      ["recoverable", setRecoverable], ["reviewCost", setReviewCost], ["months", setMonths]] as const;
    for (const [name, update] of fields) {
      const value = params.get(name);
      if (value !== null && /^\d{1,12}(\.\d{1,8})?$/.test(value) &&
          (name !== "recoverable" || Number(value) <= 100) &&
          (name !== "months" || (Number(value) >= 1 && Number(value) <= 60 && Number.isInteger(Number(value))))) update(value);
    }
  }, []);
  const valid = [current, noncurrent, rate, recoverable, reviewCost, months].every(v =>
    v.trim() !== "" && Number.isFinite(Number(v)) && Number(v) >= 0 && Number(v) <= 1e12)
    && Number(recoverable) <= 100 && Number(months) >= 1 && Number(months) <= 60 && Number.isInteger(Number(months));
  async function share() {
    if (!valid) return;
    const url = new URL(window.location.pathname, window.location.origin);
    for (const [key, value] of Object.entries({current, noncurrent, rate, recoverable, reviewCost, months, plan})) {
      url.searchParams.set(key, value);
    }
    setShareUrl(url.href);
    try { await navigator.clipboard.writeText(url.href); setShareStatus("Scenario link copied."); }
    catch { setShareStatus("Copy the scenario link below."); }
  }
  function requestReview() {
    if (!valid) return;
    const draft = `I would like to review an Iceberg storage estimate. Current candidate objects: ${current} GiB; noncurrent versions: ${noncurrent} GiB; rate: USD ${rate}/GiB-month; estimated eligible share: ${recoverable}%. Estimated charge: ${usd.format(cost)}/month. Selected plan for comparison: ${planPrices[plan].name}. One-time review and cleanup cost: ${usd.format(Number(reviewCost))}; comparison period: ${months} months. Please help me assess the evidence and scope.`;
    try { sessionStorage.setItem("bergscope-review-draft", draft); } catch { /* Storage may be unavailable. */ }
    router.push("/contact?context=scoped-review");
  }
  const estimatedGb = (Number(current) + Number(noncurrent)) * Number(recoverable) / 100;
  const cost = estimatedGb * Number(rate);
  const planPrice = planPrices[plan].monthlyUsd;
  const breakEven = Number(rate) > 0 ? planPrice / Number(rate) : null;
  const modeledNet = (cost - planPrice) * Number(months) - Number(reviewCost);
  const monthlyDifference = cost - planPrice;
  const paybackMonths = monthlyDifference > 0 ? Math.ceil(Number(reviewCost) / monthlyDifference) : null;
  const recoveryShare = Math.max(0, Math.min(100, Number(recoverable) || 0));
  return <div className="calculator-grid">
    <form className="surface form-stack" onSubmit={(event) => event.preventDefault()}>
      <label>Unreferenced current objects (GiB)<input type="number" min="0" value={current} onChange={e => setCurrent(e.target.value)}/></label>
      <label>Unreferenced noncurrent versions (GiB)<input type="number" min="0" value={noncurrent} onChange={e => setNoncurrent(e.target.value)}/></label>
      <label>Storage rate in USD per GiB-month<input type="number" step="0.00001" min="0" value={rate} onChange={e => setRate(e.target.value)}/></label>
      <label>Eligible for recovery (%)<input type="number" min="0" max="100" value={recoverable} onChange={e => setRecoverable(e.target.value)}/></label>
      <label>One-time review and cleanup cost (USD)<input type="number" min="0" value={reviewCost} onChange={e => setReviewCost(e.target.value)}/></label>
      <label>Comparison period (months)<input type="number" min="1" max="60" step="1" value={months} onChange={e => setMonths(e.target.value)}/></label>
    </form>
    <div className="surface calculator-result" aria-live="polite">
      <p className="eyebrow">ESTIMATED STORAGE CHARGE</p>
      {!valid ?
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
      {valid && <section className="inline-note" aria-label="Plan cost comparison">
        <h2>Compare with a subscription</h2>
        <label>Plan<select aria-label="Plan" value={plan} onChange={event => setPlan(event.target.value as PlanId)}>
          {(Object.entries(planPrices) as [PlanId, typeof planPrices[PlanId]][]).map(([id, item]) =>
            <option key={id} value={id}>{item.name} · {planPriceLabel(item.monthlyUsd)}/month</option>)}
        </select></label>
        <p>Estimated eligible storage charge is {usd.format(cost)} per month versus {usd.format(planPrice)} for the selected plan.</p>
        <p>{breakEven === null ? "A positive storage rate is needed to calculate the break-even quantity."
          : `At this rate, ${number.format(breakEven)} eligible GiB would equal the monthly subscription price.`}</p>
        <p>Modeled net value over {months} months: <strong>{usd.format(modeledNet)}</strong></p>
        <p>{paybackMonths === null
          ? "The modeled monthly avoided charge does not exceed the subscription price."
          : Number(reviewCost) === 0 ? "The model has no upfront cost to recover."
          : `The one-time cost is covered after approximately ${number.format(paybackMonths)} whole month${paybackMonths === 1 ? "" : "s"}.`}</p>
        <small>Payback assumes the same eligible charge is avoided every month and the subscription continues at the selected price.</small>
        <small>Assumes all eligible storage charges cease immediately and remain absent throughout the period. Subtracts the selected subscription and your one-time cost. A negative result means modeled costs exceed avoided storage charges.</small>
        <small>This is a cost comparison, not a savings forecast. Actual recovery depends on verified scope, retention and cleanup decisions.</small>
        <p><Link href="/pricing">Review plan limits and pricing</Link></p>
      </section>}
      <div className="calculator-actions"><div><button type="button" className="button outline-button compact" disabled={!valid} onClick={() => void share()}>
        Copy scenario link</button>
        <small>Links include the quantities and rate you entered. Share only if appropriate.</small>
        {shareStatus && <p role="status">{shareStatus}</p>}
        {shareUrl && shareStatus.startsWith("Copy") && <input aria-label="Scenario link" readOnly value={shareUrl} onFocus={e => e.currentTarget.select()}/>}
      </div>
      <button type="button" className="button solid compact" disabled={!valid} onClick={requestReview}>Discuss this estimate</button>
      <small>Opens a review request draft. You can edit it before sending.</small>
      </div>
    </div>
  </div>;
}
