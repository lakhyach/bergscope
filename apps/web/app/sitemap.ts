import type { MetadataRoute } from "next";
import { scenarios } from "@/lib/report";

export default function sitemap(): MetadataRoute.Sitemap {
  const origin = process.env.NEXT_PUBLIC_APP_URL ?? process.env.NEXT_PUBLIC_SITE_URL ?? "https://bergscope.com";
  return ["", "/calculator", "/verify", "/trust", ...scenarios.map(item => "/reports/" + item.id)]
    .map(path => ({ url: new URL(path, origin).href }));
}
