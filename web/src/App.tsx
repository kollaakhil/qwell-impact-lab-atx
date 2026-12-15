import { useEffect, useState } from 'react'
import { Leadership } from './Leadership'
import { Sponsor } from './Sponsor'
import { Civic } from './Civic'
import { ThemeToggle, cx } from './ui'
import { api } from './api'

type Route = 'leadership' | 'sponsor' | 'civic'
const ROUTES: { id: Route; label: string; audience: string }[] = [
  { id: 'leadership', label: 'Leadership', audience: 'QWELL leadership (private)' },
  { id: 'sponsor', label: 'Sponsor', audience: 'a program sponsor' },
  { id: 'civic', label: 'Civic partner', audience: 'a civic partner' },
]
const route = (): Route => (location.hash.replace('#/', '') as Route) || 'leadership'

export default function App() {
  const [r, setR] = useState<Route>(route())
  const [data, setData] = useState<Record<string, any>>({})
  const [err, setErr] = useState('')
  const [staff, setStaff] = useState<{ paused: boolean; queue: number; actions: boolean } | null>(null)
  useEffect(() => { const f = () => setR(route()); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f) }, [])
  useEffect(() => {
    if (data[r]) return
    fetch(`../data/${r}.json`).then(x => { if (!x.ok) throw new Error(); return x.json() })
      .then(j => setData(d => ({ ...d, [r]: j }))).catch(() => setErr('The data for this view is not built yet. Run: python -m impact export-views'))
  }, [r, data])
  const refreshStaff = () => api<{ paused: boolean; queue: number; actions: boolean }>('/api/status').then(x => setStaff(x.actions ? x : null)).catch(() => setStaff(null))
  useEffect(() => { refreshStaff() }, [])
  useEffect(() => { document.title = `${ROUTES.find(x => x.id === r)!.label} · QWELL impact` }, [r])
  const d = data[r]
  const aud = ROUTES.find(x => x.id === r)!.audience
  return (
    <>
      <a href="#main" className="absolute -left-[9999px] top-2 z-50 rounded-lg bg-ink px-3 py-2 text-card focus:left-3">Skip to content</a>
      <header className="noprint sticky top-0 z-40 border-b border-line bg-card/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1360px] flex-wrap items-center gap-3 px-6 py-2.5">
          <a href="#/leadership" className="mr-auto flex items-center gap-2.5 text-[17px] font-extrabold no-underline text-ink"><img src="../assets/qwell-logo.png" alt="" className="h-7 w-7" />QWELL impact</a>
          <nav aria-label="Views"><ul className="flex flex-wrap gap-0.5">
            {ROUTES.map(x => <li key={x.id}><a href={`#/${x.id}`} aria-current={x.id === r ? 'page' : undefined}
              className={cx('block rounded-full px-3 py-1.5 text-[15px] font-semibold no-underline', x.id === r ? 'bg-ink text-card' : 'text-muted hover:bg-surface hover:text-ink')}>{x.label}</a></li>)}
          </ul></nav>
          <div className="flex items-center gap-2">
            {staff && <span className="inline-flex items-center gap-1.5 rounded-full border border-line px-2.5 py-1 text-[13px] font-bold"><span className={cx('h-2 w-2 rounded-full', staff.paused ? 'bg-critical' : 'bg-good')} aria-hidden />{staff.paused ? 'Paused' : 'Live'}</span>}
            {staff && <a href="#/leadership" className="inline-flex items-center gap-1.5 rounded-full border border-line px-2.5 py-1 text-[13px] font-bold no-underline text-ink">Action queue <b className="rounded-full bg-accent px-1.5 text-card">{staff.queue}</b></a>}
            <ThemeToggle />
          </div>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="mx-auto max-w-[1360px] px-6 pb-16 pt-6">
        <div className="mb-2 flex flex-wrap gap-2"><span className="rounded-full bg-ink px-3 py-0.5 text-[13px] font-semibold text-card">{d?.fictional ?? 'Impact Lab sample data. Connect QWELL\'s weekly export to see real figures.'}</span>
          <span className="rounded-full bg-surface px-3 py-0.5 text-[13px] font-semibold text-muted">For {aud}</span></div>
        {err && !d && <p role="alert" className="rounded-xl bg-surface p-4">{err}</p>}
        {!err && !d && <p className="text-muted" role="status">Loading…</p>}
        {d && r === 'leadership' && <Leadership d={d} staff={!!staff} onChange={refreshStaff} />}
        {d && r === 'sponsor' && <Sponsor d={d} staff={!!staff} />}
        {d && r === 'civic' && <Civic d={d} />}
      </main>
      <footer className="border-t border-line py-5 text-sm text-muted"><div className="mx-auto max-w-[1360px] px-6">Built {d?.built} from the QWELL impact ledger. Every view comes from the same append-only record, and each audience sees only what it's approved to see.</div></footer>
    </>
  )
}
