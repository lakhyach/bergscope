import type { MetadataRoute } from "next";
import { scenarios } from "@/lib/report";

export default function sitemap(): MetadataRoute.Sitemap {
  const origin = process.env.NEXT_PUBLIC_APP_URL ?? process.env.NEXT_PUBLIC_SITE_URL ?? "https://bergscope.com";
  return ["", "/about", "/product", "/calculator", "/verify", "/trust", "/guides/iceberg-orphan-files", "/guides/iceberg-snapshot-retention", "/privacy", "/terms", "/refund-policy", "/cookies", "/grievance", ...scenarios.map(item => "/reports/" + item.id)]
    .map(path => ({ url: new URL(path, origin).href }));
}
