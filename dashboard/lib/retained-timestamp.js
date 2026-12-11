// Shared retained timestamps preserve microseconds at report cutoffs.
export function retainedInstant(value, latest) {
  if (typeof value !== "string") return null
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?(Z|[+-](\d{2}):(\d{2}))$/.exec(value)
  if (!match || Number(value.slice(0, 4)) < 1 || Number(match[2]) > 23 || Number(match[3]) > 59 || Number(match[4]) > 59 || Number(match[7] || 0) > 23 || Number(match[8] || 0) > 59) return null
  const day = new Date(`${match[1]}T00:00:00Z`)
  if (!Number.isFinite(day.getTime()) || day.toISOString().slice(0, 10) !== match[1]) return null
  const parsed = Date.parse(value.replace(/\.\d+(?=Z|[+-])/, ""))
  if (!Number.isFinite(parsed)) return null
  const fraction = (match[5] || "").padEnd(6, "0")
  const microseconds = BigInt(parsed) * 1000n + BigInt(fraction)
  if (microseconds > latest) return null
  return { microseconds, iso: new Date(parsed).toISOString().replace(".000Z", `.${fraction}Z`) }
}
