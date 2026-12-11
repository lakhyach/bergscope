import LandingPage from "../page";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Iceberg storage leak and deletion evidence",
  description: "Trace Iceberg metadata to object versions, recover hidden storage, and produce signed deletion evidence.",
  alternates: { canonical: "/product" },
  openGraph: { url: "/product", title: "Bergscope product", description: "Trace Iceberg metadata to object versions and preserve signed deletion evidence." },
};

export default function ProductPage() {
  return <LandingPage productPage />;
}
