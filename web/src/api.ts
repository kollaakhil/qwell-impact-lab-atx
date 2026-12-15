// Staff actions go only to the local Python server (127.0.0.1). It records each choice in the append-only
// ledger, drafts follow-ups into a queue, and posts to the mock outbox only after a person approves.
export type QItem = { id: string; to: string; purpose: string; subject: string; body: string; from_action: string; state: string }
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(j.error || `Request failed (${r.status})`)
  return j as T
}
