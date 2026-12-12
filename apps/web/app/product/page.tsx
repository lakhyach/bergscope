import LandingPage from "../page";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Iceberg storage leak and deletion evidence",
  description: "Trace Iceberg metadata to object versions, identify potential storage recovery candidates, and produce signed, scope-bounded deletion evidence.",
  alternates: { canonical: "/product" },
  openGraph: { url: "/product", title: "Bergscope product", description: "Read-only evidence for Iceberg storage.", images: [{ url: "/og/product-v4", width: 1200, height: 630, alt: "Bergscope — Read-only evidence for Iceberg storage" }] },
  twitter: { card: "summary_large_image", title: "Bergscope product", description: "Read-only evidence for Iceberg storage.", images: ["/og/product-v4"] },
};

export default function ProductPage() {
  return <LandingPage productPage />;
}
