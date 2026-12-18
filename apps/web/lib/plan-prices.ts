export const planPrices = {
  design_partner: { name: "Design Partner", monthlyUsd: 299 },
  platform: { name: "Platform", monthlyUsd: 499 },
  enterprise: { name: "Enterprise", monthlyUsd: 1499 },
} as const;

export type PlanId = keyof typeof planPrices;
export const planPriceLabel = (price: number) => `$${price.toLocaleString("en-US")}`;
