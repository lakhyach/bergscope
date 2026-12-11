import { socialPreview } from "@/components/social-preview";

export async function GET() {
  return socialPreview("light");
}
