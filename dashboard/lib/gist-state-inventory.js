const record = value => value !== null && typeof value === "object" && !Array.isArray(value)
const RAW_STATE_PATH = /^https:\/\/gist\.githubusercontent\.com(?::443)?\/([A-Za-z0-9-]{1,39})\/([a-f0-9]{5,40})\/raw\/[a-f0-9]{40}\/([A-Za-z0-9%.]{1,30})$/

export function completeGistInventory(gist, expectedId) {
  return record(gist) && record(gist.files)
    && (!Object.hasOwn(gist, "id") || gist.id === expectedId)
    && (!Object.hasOwn(gist, "truncated") || gist.truncated === false)
}

export function inlineGistFileText(file, filename) {
  if (!record(file) || typeof file.content !== "string"
    || (Object.hasOwn(file, "truncated") && file.truncated !== false)
    || (Object.hasOwn(file, "filename") && file.filename !== filename)
    || (Object.hasOwn(file, "size") && file.size !== Buffer.byteLength(file.content, "utf8"))) {
    return null
  }
  return file.content
}

export function rawGistStateReference(gist, file, gistId) {
  const url = file.raw_url
  const match = typeof url === "string" && RAW_STATE_PATH.exec(url)
  const owner = gist.owner?.login
  let filename
  try { filename = match ? decodeURIComponent(match[3]) : null } catch { filename = null }
  if (!match || match[0] !== url || typeof owner !== "string" || match[1].toLowerCase() !== owner.toLowerCase()
    || match[2] !== gistId || gist.id !== gistId || filename !== "state.json" || file.filename !== "state.json"
    || !Number.isSafeInteger(file.size) || file.size <= 0) {
    return null
  }
  return { url, bytes: file.size }
}
