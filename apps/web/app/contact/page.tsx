"use client";

import { ArrowRight, Mail, ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";

export default function ContactPage() {
  const [sent, setSent] = useState(false);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const subject = encodeURIComponent(`[Bergscope] ${String(data.get("topic") || "Product question")}`);
    const body = encodeURIComponent(`Name: ${data.get("name")}\nWork email: ${data.get("email")}\nCompany: ${data.get("company")}\n\n${data.get("message")}`);
    window.location.href = `mailto:hello@bergscope.com?subject=${subject}&body=${body}`;
    setSent(true);
  }
  return <section className="contact-page">
    <div className="contact-copy"><p className="eyebrow">CONTACT BERGSCOPE</p><h1>Bring the storage question that needs evidence.</h1><p className="page-intro">Tell us what your Iceberg team is trying to reconcile. We can help scope a metadata-only review, discuss a design-partner pilot, or point you to the right guide.</p>
      <ul className="contact-promises"><li><ShieldCheck/>Start with an offline metadata bundle if cloud access is not approved.</li><li><ShieldCheck/>Keep the review scoped to the catalog and object prefix you select.</li><li><ShieldCheck/>Get a clear reply path for product, security, or billing questions.</li></ul>
      <a className="contact-email" href="mailto:hello@bergscope.com"><Mail size={18}/> hello@bergscope.com <ArrowRight size={16}/></a>
    </div>
    <form className="contact-form" onSubmit={submit}><div><p className="eyebrow">LET’S TALK</p><h2>What would you like to review?</h2><p>Share enough context for a useful first reply. Please don’t include credentials or customer data.</p></div>
      <label>How can we help?<select name="topic" defaultValue=""><option value="" disabled>Select a topic</option><option>Iceberg storage review</option><option>Design-partner pilot</option><option>Security and evidence boundary</option><option>Workspace or billing support</option><option>Other product question</option></select></label>
      <div className="contact-fields"><label>Name<input name="name" autoComplete="name" required maxLength={120}/></label><label>Work email<input name="email" type="email" autoComplete="email" required maxLength={254}/></label></div>
      <label>Company <span>(optional)</span><input name="company" autoComplete="organization" maxLength={160}/></label>
      <label>What are you working through?<textarea name="message" rows={5} required minLength={12} maxLength={3000} placeholder="For example: We need to understand whether old S3 versions are still reachable from retained Iceberg snapshots."/></label>
      <button className="button solid" type="submit">Prepare email <ArrowRight size={16}/></button>
      <small>{sent ? "Your email app should open with the message prepared. If it does not, use hello@bergscope.com." : "This form prepares a message in your email app; it does not upload your details to our servers."}</small>
    </form>
  </section>;
}
