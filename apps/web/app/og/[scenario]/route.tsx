import { scenarios } from "@/lib/report";
import { socialPreview } from "@/components/social-preview";

export async function GET(_request: Request, { params }: { params: Promise<{ scenario: string }> }) {
  const slug = (await params).scenario;
  const item = scenarios.find(scenario => scenario.id === slug);
  if (!item) return new Response("Sample not found", { status: 404 });
  return socialPreview("dark");
}
