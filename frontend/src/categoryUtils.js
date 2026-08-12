/**
 * Fold primary and secondary category counts into one number per category.
 *
 * A review raising several topics is filed under its highest-precedence one, so counting only
 * primary_category hides every topic that tends to be somebody's second problem. Combining them
 * counts MENTIONS, not reviews: one review can add to two categories, so the totals here sum to
 * more than the number of reviews. Anything showing a percentage of reviews must not use these.
 */
export function combineCategoryCounts(primary, secondary) {
  const primaryCounts = primary || {};
  const secondaryCounts = secondary || {};
  const combined = {};

  for (const category of new Set([...Object.keys(primaryCounts), ...Object.keys(secondaryCounts)])) {
    combined[category] = (primaryCounts[category] || 0) + (secondaryCounts[category] || 0);
  }
  return combined;
}
