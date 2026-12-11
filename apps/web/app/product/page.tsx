import LandingPage from "../page";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Iceberg storage leak and deletion evidence",
  description: "Trace Iceberg metadata to object versions, recover hidden storage, and produce signed deletion evidence.",
  alternates: { canonical: "/product" },
  openGraph: { url: "/product", title: "Bergscope product", description: "Trace Iceberg metadata to object versions and preserve signed deletion evidence.", images: [{ url: "/og/product?v=2", width: 1200, height: 630, alt: "Bergscope Inspector — Iceberg metadata lineage and object version evidence" }] },
  twitter: { card: "summary_large_image", title: "Bergscope product", description: "Trace Iceberg metadata to object versions and preserve signed deletion evidence.", images: ["/og/product?v=2"] },
};

export default function ProductPage() {
  return <LandingPage productPage />;
}
