"use client";

import { ArrowRight, CheckCircle2, LoaderCircle, Mail, ShieldCheck } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { api, jsonPost } from "@/lib/report";
import { campaignSource, trackAnalyticsEvent } from "@/lib/analytics";

const contactTopics = ["Iceberg storage review", "Design-partner pilot", "Security and evidence boundary",
  "Workspace or billing support", "Product feedback", "Other product question"];

export default function ContactPage() {
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [reviewHelp, setReviewHelp] = useState(false);
  const [feedback, setFeedback] = useState(false);
  const [scopedReview, setScopedReview] = useState(false);
  const [planScope, setPlanScope] = useState(false);
  const [topic, setTopic] = useState("");
  const [pilotQuestion, setPilotQuestion] = useState("");
  const [pilotAccess, setPilotAccess] = useState("");
  const [pilotTiming, setPilotTiming] = useState("");
  const [requestedTopic, setRequestedTopic] = useState("");
  const [session, setSession] = useState("");
  const [rating, setRating] = useState("");
  const [runReference, setRunReference] = useState("");
  const [draft, setDraft] = useState("");
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const requested = params.get("topic") ?? "";
    if (contactTopics.includes(requested) || ["evidence-review", "feedback", "scoped-review", "plan-scope"].includes(params.get("context") ?? "")) {
      const reference = params.get("run") ?? "";
      const frame = requestAnimationFrame(() => {
        if (contactTopics.includes(requested)) setRequestedTopic(requested);
        const sessionName = params.get("session") ?? "";
        if (["From Iceberg metadata to object-version evidence", "Review an offline metadata bundle",
          "Map a retention question to a measurable review"].includes(sessionName)) setSession(sessionName);
        setReviewHelp(params.get("context") === "evidence-review");
        setFeedback(params.get("context") === "feedback");
        setScopedReview(params.get("context") === "scoped-review");
        setPlanScope(params.get("context") === "plan-scope");
        if (params.get("context") === "scoped-review") {
          try {
            const saved = sessionStorage.getItem("bergscope-review-draft");
            if (saved) { setDraft(saved.slice(0, 2900)); sessionStorage.removeItem("bergscope-review-draft"); }
          } catch { /* Storage may be unavailable. */ }
        }
        if (/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(reference)) {
          setRunReference(reference);
        }
      });
      return () => cancelAnimationFrame(frame);
    }
  }, []);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    setError("");
    try {
      await api("contact", jsonPost({
        name: data.get("name"), email: data.get("email"), company: data.get("company"),
        topic: data.get("topic"), message: (session ? "Requested session: " + session + "\n\n" : "") + String(data.get("message") ?? "") +
          (runReference ? "\n\nEvidence run reference: " + runReference : ""), website: data.get("website"),
        campaign_source: campaignSource(),
        ...(data.get("topic") === "Design-partner pilot" ? {
          pilot_question: pilotQuestion || null, pilot_access: pilotAccess || null, pilot_timing: pilotTiming || null,
        } : {}),
        ...(data.get("topic") === "Product feedback" && rating ? { rating: Number(rating) } : {}),
      }));
      if (data.get("topic") !== "Product feedback") {
        trackAnalyticsEvent("generate_lead", { topic: String(data.get("topic") ?? "other") });
      }
      setSent(true);
      form.reset();
      setDraft("");
      setRating("");
      setTopic("");
      setPilotQuestion(""); setPilotAccess(""); setPilotTiming("");
      setSession(""); setRunReference("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "We could not send your message. Please try email instead.");
    } finally {
      setBusy(false);
    }
  }
  return <section className="contact-page">
    <div className="contact-copy"><p className="eyebrow">CONTACT BERGSCOPE</p><h1>Bring the storage question that needs evidence.</h1><p className="page-intro">Tell us what your Iceberg team is trying to reconcile. We can help scope a metadata-only review, discuss a design-partner pilot, or point you to the right guide.</p>
      <ul className="contact-promises"><li><ShieldCheck/>Start with an offline metadata bundle if cloud access is not approved.</li><li><ShieldCheck/>Keep the review scoped to the catalog and object prefix you select.</li><li><ShieldCheck/>Get a clear reply path for product, security, or billing questions.</li></ul>
      <a className="contact-email" href="mailto:hello@bergscope.com"><Mail size={18}/> hello@bergscope.com <ArrowRight size={16}/></a>
    </div>
    <form className="contact-form" onSubmit={submit}><div><p className="eyebrow">LET’S TALK</p><h2>What would you like to review?</h2><p>Share enough context for a useful first reply. Please don’t include credentials or customer data.</p></div>
      <label className="contact-honeypot" aria-hidden="true">Website<input name="website" tabIndex={-1} autoComplete="off"/></label>
      {reviewHelp && <p role="status">For review support, describe the decision or evidence gap you need help with. Leave out credentials and customer data.</p>}
      {scopedReview && <p role="status">Describe the storage question, the approximate scope, and the decision you need to make. Avoid sharing credentials or customer data.</p>}
      {planScope && <p role="status">Tell us which plan scope needs review and what change you need. Do not include cloud credentials or object contents.</p>}
      {runReference && <p className="inline-note">Run reference to include with your message: <code>{runReference}</code>{" "}
        <button type="button" className="button outline-button compact" onClick={() => setRunReference("")}>Remove reference</button></p>}
      {session && <p className="inline-note">Requested session: {session}{" "}
        <button type="button" className="button outline-button compact" onClick={() => setSession("")}>Remove session</button></p>}
      <label>How can we help?<select name="topic" key={requestedTopic || (feedback ? "feedback" : reviewHelp ? "review" : scopedReview ? "scoped" : planScope ? "plan" : "default")} defaultValue={requestedTopic || (feedback ? "Product feedback" : reviewHelp || planScope ? "Workspace or billing support" : scopedReview ? "Iceberg storage review" : "")} onChange={event => { setTopic(event.target.value); setRating(""); }} required><option value="" disabled>Select a topic</option>{contactTopics.map(item => <option key={item}>{item}</option>)}</select></label>
      {(topic ? topic === "Product feedback" : requestedTopic ? requestedTopic === "Product feedback" : feedback) && <label>Product rating (optional)
        <select value={rating} onChange={event => setRating(event.target.value)}>
          <option value="">Select a rating</option>
          {[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>{n} / 5</option>)}
        </select>
      </label>}
      {(topic || requestedTopic) === "Design-partner pilot" && <fieldset className="form-stack">
        <legend>Scope the pilot (optional)</legend>
        <small>Share the type of question and access preference. Leave out credentials, bucket names and customer records.</small>
        <label>Primary question<select value={pilotQuestion} onChange={event => setPilotQuestion(event.target.value)}>
          <option value="">Select a question</option><option value="storage">Storage recovery</option>
          <option value="deletion">Deletion evidence</option><option value="monitoring">Recurring monitoring</option>
          <option value="unsure">Still exploring</option></select></label>
        <label>Preferred capture<select value={pilotAccess} onChange={event => setPilotAccess(event.target.value)}>
          <option value="">Select a preference</option><option value="offline">Offline metadata bundle</option>
          <option value="aws">Customer-approved AWS role</option><option value="unsure">Discuss options</option></select></label>
        <label>Timing<select value={pilotTiming} onChange={event => setPilotTiming(event.target.value)}>
          <option value="">Select timing</option><option value="now">Now</option>
          <option value="month">Within a month</option><option value="later">Later</option></select></label>
      </fieldset>}
      <div className="contact-fields"><label>Name<input name="name" autoComplete="name" required maxLength={120}/></label><label>Work email<input name="email" type="email" autoComplete="email" required maxLength={254}/></label></div>
      <label>Company <span>(optional)</span><input name="company" autoComplete="organization" maxLength={160}/></label>
      <label>What are you working through?<textarea name="message" rows={5} required minLength={12} maxLength={3000 - (runReference ? 100 : 0) - (session ? 150 : 0)} value={draft} onChange={event => setDraft(event.target.value)} placeholder="For example: We need to understand whether old S3 versions are still reachable from retained Iceberg snapshots."/></label>
      <button className="button solid" type="submit" disabled={busy}>{busy ? <><LoaderCircle className="spin" size={16}/> Sending…</> : <>Send message <ArrowRight size={16}/></>}</button>
      {sent ? <p className="contact-success" role="status"><CheckCircle2 size={17}/> Message sent. We’ll reply by email.</p> : <small>Your message and contact details are sent securely to Bergscope through our email provider.</small>}
      {error && <p className="errors" role="alert">{error}</p>}
    </form>
  </section>;
}
