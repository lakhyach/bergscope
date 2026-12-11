import type { Metadata } from "next";
export const metadata: Metadata = { title: "Contact Bergscope", description: "Talk with Bergscope about an Iceberg storage review, design-partner pilot, security boundary, or support request.", alternates: { canonical: "/contact" } };
export default function ContactLayout({ children }: Readonly<{ children: React.ReactNode }>) { return children; }
