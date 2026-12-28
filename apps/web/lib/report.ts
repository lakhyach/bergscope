export type ProofStatus = "Verified Purged" | "Retained / Leaked" | "Inconclusive (Permission / Lifecycle Pending)";
export type Scope = { bucket: string; prefix: string };
export type Finding = {
  path: string; version: string; bytes: number; latest: boolean; category: string;
  eligibleEstimate: boolean; monthlyUsd: string | null; storageClass?: string; billableBytes?: number;
  eligibilityReasons?: string[];
};
export type Edge = { path: string; table: string; snapshot: string; kind: string; via: string; metadata: string };
export type LifecycleContext = {
  schema: string; provider: string; observedAt: string; inventoryCapturedAt: string;
  inventoryCoverage: string; observationsStable: boolean; versioning: string; objectLock: string;
  lifecycle: {
    status: string; enabledRules: number | null; overlappingRules: number | null;
    possibleActions: Record<string, number | null>;
    schedules: { action: string; scope: string; schedule: Record<string, string | number | boolean> }[];
    scheduleCount: number | null;
    sample: {
      sampledObjects: number; sampledVersions: number; sampleLimitVersions: number; sampleTruncated: boolean;
      currentVersionsSampled: number; pastConfiguredAge: number;
      pastConfiguredAgeByAction: Record<string, number>;
      noncurrentVersionsEvaluated: number;
      noncurrentPastConfiguredAgeByAction: Record<string, number>;
      limitations: string;
    } | null;
  };
  limitations: string[];
};
export type Report = {
  fingerprint: string; signature: string; publicKey: string; issuedAt: string;
  payload: {
    source: string; scope: Scope; selector: string; verdict: ProofStatus;
    options?: { lifecycle_pending?: boolean };
    lifecycleContext?: LifecycleContext;
    coverageIssues: string[]; danglingReferences?: string[]; findings: Finding[];
    proof: { path: string; status: ProofStatus; reason: string }[];
    lineage: Edge[];
    summary: { wastedBytes: number; wastedGb: string; monthlyUsd: string; findings: number; reachable: number;
      objects: number; versions: number; proofTargets: number; unpricedBytes: number };
  };
};

export const scenarios = [
  { id: "polaris", title: "Silent purge", description: "A catalog returns HTTP 204. Delete files survive in S3." },
  { id: "versioning", title: "Versioning trap", description: "A delete marker hides a recoverable older version." },
  { id: "clean", title: "Clean deletion", description: "Every targeted file is absent within the observed scope." },
] as const;
export type Scenario = typeof scenarios[number]["id"];

export const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
export const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
export const leaf = (uri: string) => uri.split("/").at(-1) ?? uri;

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch("/api/" + path, { ...init, cache: "no-store" });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = body.detail;
    if (typeof detail === "string") throw new ApiError(detail, response.status);
    if (detail && typeof detail === "object" && typeof detail.message === "string") {
      const checks = (Array.isArray(detail.checks) ? detail.checks as unknown[] : []).flatMap((entry): string[] => {
        if (!entry || typeof entry !== "object") return [];
        const item = entry as Record<string, unknown>;
        return typeof item.name === "string" && typeof item.detail === "string"
          ? [`${item.name}: ${item.detail}`] : [];
      });
      throw new ApiError([detail.message, ...checks].join("\n"), response.status);
    }
    const message = response.status === 503
      ? "The workspace service is temporarily unavailable. Try again shortly."
      : response.status >= 500
        ? "Bergscope could not complete that request. Try again shortly."
        : "Check the input and try again.";
    throw new ApiError(message, response.status);
  }
  return body as T;
}

export function jsonPost(value: unknown): RequestInit {
  return { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(value) };
}
