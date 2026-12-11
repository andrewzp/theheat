export function isReceiptId(value) {
  return typeof value === "string" && /^[0-9]{1,30}$/.test(value)
}

export function canonicalReceiptId(value) {
  if (!isReceiptId(value)) return null
  const id = BigInt(value)
  return id > 0n ? id.toString() : null
}

// Retained alternate attempts can assert the same X post even under another event.
export function* claimedReceiptIds(root) {
  const pending = [root], seen = new Set()
  while (pending.length) {
    const row = pending.pop()
    if (!row || typeof row !== "object" || Array.isArray(row) || seen.has(row)) continue
    seen.add(row)
    const id = canonicalReceiptId(row.tweet_id)
    if (id !== null) yield id
    if (row.published_revision) pending.push(row.published_revision)
    if (Array.isArray(row.attempt_conflicts)) for (const attempt of row.attempt_conflicts) pending.push(attempt)
  }
}
