import type { Finding } from "./report";

export function reviewPriority(item: Finding) {
  if (!item.eligibleEstimate) return 2;
  return item.monthlyUsd === null ? 1 : 0;
}

export function prioritizeFindings(items: Finding[]) {
  return [...items].sort((a, b) => {
    const rank = reviewPriority(a) - reviewPriority(b);
    if (rank) return rank;
    if (reviewPriority(a) === 0) {
      const cost = Number(b.monthlyUsd) - Number(a.monthlyUsd);
      if (cost) return cost;
    }
    return b.bytes - a.bytes || (a.path < b.path ? -1 : a.path > b.path ? 1 :
      a.version < b.version ? -1 : a.version > b.version ? 1 : 0);
  });
}
