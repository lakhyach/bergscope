import type { MetadataRoute } from "next";
import { scenarios } from "@/lib/report";

export default function sitemap(): MetadataRoute.Sitemap {
  const origin = process.env.NEXT_PUBLIC_APP_URL ?? process.env.NEXT_PUBLIC_SITE_URL ?? "https://bergscope.com";
  return ["", "/about", "/product", "/pricing", "/contact", "/blog", "/blog/object-lock-and-iceberg-retention", "/blog/iceberg-orphan-dry-run-checklist", "/blog/investigating-iceberg-orphan-files", "/blog/snapshot-retention-and-s3-versions", "/blog/what-a-replayable-workpaper-proves", "/events", "/docs", "/calculator", "/verify", "/trust", "/guides/iceberg-orphan-files", "/guides/iceberg-snapshot-retention", "/guides/s3-delete-markers", "/privacy", "/terms", "/refund-policy", "/cookies", "/grievance", ...scenarios.map(item => "/reports/" + item.id)]
    .concat("/guides/iceberg-storage-cost-investigation")
    .map(path => ({ url: new URL(path, origin).href }));
}
