import { useEffect, useState } from 'react'
import { Leadership, WidgetDetail } from './Leadership'
import { Sponsor } from './Sponsor'
import { Civic } from './Civic'
import { ThemeToggle, cx } from './ui'
import { LayoutGrid, HeartHandshake, Map as MapIcon, Search, AlertCircle } from 'lucide-react'
import { api } from './api'

type Route = 'leadership' | 'sponsor' | 'civic'
const ROUTES: { id: Route; label: string; audience: string; icon: any }[] = [
  { id: 'leadership', label: 'Leadership', audience: 'QWELL leadership (private)', icon: LayoutGrid },
  { id: 'sponsor', label: 'Sponsor', audience: 'a program sponsor', icon: HeartHandshake },
  { id: 'civic', label: 'Civic partner', audience: 'a civic partner', icon: MapIcon },
]
const route = (): Route => (location.hash.replace('#/', '').split('/')[0] as Route) || 'leadership'
const sub = () => location.hash.replace('#/', '').split('/').slice(1).join('/')

export default function App() {
  const [r, setR] = useState<Route>(route())
  const [sb, setSb] = useState(sub())
  const [hideTips, setHideTips] = useState(false)
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === 'Escape') setHideTips(true) }; addEventListener('keydown', k); return () => removeEventListener('keydown', k) }, [])
  const [data, setData] = useState<Record<string, any>>({})
  const [err, setErr] = useState('')
  const [staff, setStaff] = useState<{ paused: boolean; queue: number; actions: boolean } | null>(null)
  useEffect(() => { const f = () => { setR(route()); setSb(sub()); scrollTo(0, 0) }; addEventListener('hashchange', f); return () => removeEventListener('hashchange', f) }, [])
  useEffect(() => {
    if (data[r]) return
    fetch(`../data/${r}.json`).then(x => { if (!x.ok) throw new Error(); return x.json() })
      .then(j => setData(d => ({ ...d, [r]: j }))).catch(() => setErr('The data for this view is not built yet. Run: python -m impact export-views'))
  }, [r, data])
  const refreshStaff = () => api<{ paused: boolean; queue: number; actions: boolean }>('/api/status').then(x => setStaff(x.actions ? x : null)).catch(() => setStaff(null))
  useEffect(() => { refreshStaff() }, [])
  useEffect(() => { document.documentElement.setAttribute('data-view', r) }, [r])
  useEffect(() => { document.title = `${ROUTES.find(x => x.id === r)!.label} · QWELL impact` }, [r])
  const d = data[r]
  useEffect(() => { if (d && new URLSearchParams(location.search).get('audit') === 'contrast') setTimeout(() => import('./contrastAudit').then(m => m.runContrastAudit()), 50) }, [d, sb])
  const aud = ROUTES.find(x => x.id === r)!.audience
  return (
    <>
      <a href="#main" className="absolute -left-[9999px] top-2 z-50 rounded-lg bg-ink px-3 py-2 text-card focus:left-3">Skip to content</a>
      <div className="mx-auto w-[min(calc(100%-24px),1360px)] pb-6 pt-4 md:w-[min(calc(100%-96px),1360px)] md:pt-6">
        <header className="noprint glass-rail grid min-h-[60px] grid-cols-[minmax(0,1fr)_auto] items-center gap-3 rounded-[999px] py-1.5 pl-3.5 pr-2 md:grid-cols-[minmax(0,1fr)_minmax(260px,420px)_minmax(0,1fr)]">
          <a href="#/leadership" className="flex min-w-0 items-center gap-2.5 text-ink no-underline">
            <span className="grid h-[35px] w-[35px] place-items-center rounded-full bg-white shadow-[0_2px_7px_rgb(35_21_14/12%)]"><img src="../assets/qwell-logo.png" alt="" className="h-[22px] w-[22px]" /></span>
            <span><strong className="block text-[12px] font-extrabold leading-tight tracking-[.16em]">QWELL</strong><small className="mt-0.5 block text-[11px] text-muted">Impact workspace</small></span></a>
          <a href="#/leadership" onClick={() => setTimeout(() => document.getElementById('h-now')?.scrollIntoView({ block: 'start' }), 60)}
            className="glass-inner col-span-2 row-start-2 flex min-h-[43px] items-center gap-2.5 rounded-full py-1 pl-2 pr-3.5 text-[12.5px] font-bold text-ink no-underline md:col-span-1 md:col-start-2 md:row-start-1">
            <span aria-hidden className="grid h-[26px] w-[26px] flex-none place-items-center rounded-full bg-[var(--accent-fill)] text-white"><AlertCircle size={15} strokeWidth={2.25} /></span>
            Jump to what needs attention<Search size={15} className="ml-auto text-muted" aria-hidden /></a>
          <div className="flex items-center justify-end gap-1.5"><ThemeToggle /></div>
        </header>
        <div className="mt-3 flex gap-3">
          <nav aria-label="Views" onMouseMove={() => setHideTips(false)} onFocus={() => setHideTips(false)}
            className="noprint glass-rail sticky top-4 z-40 hidden h-fit flex-col gap-1.5 rounded-[999px] p-1.5 md:flex">
            {ROUTES.map(x => { const I = x.icon; return <a key={x.id} href={`#/${x.id}`} aria-current={x.id === r ? 'page' : undefined}
              className={cx('group relative grid h-11 w-11 place-items-center rounded-full no-underline', x.id === r ? 'bg-[var(--accent-fill)] text-white' : 'text-ink hover:bg-[var(--glass-raised)]')}>
              <I size={18} strokeWidth={1.75} aria-hidden />
              <span className={cx('pointer-events-none absolute left-full top-1/2 z-50 -translate-y-1/2 pl-2.5 opacity-0 transition-opacity group-hover:pointer-events-auto group-hover:opacity-100 group-focus-visible:opacity-100 motion-reduce:transition-none', hideTips && 'invisible')}>
                <span className="block whitespace-nowrap rounded-full border border-line bg-card px-3 py-1.5 text-[13px] font-semibold text-ink shadow-[0_6px_20px_rgb(0_0_0/14%)]">{x.label}</span></span></a> })}
          </nav>
          <main id="main" tabIndex={-1} className="glass-stage min-w-0 flex-1 px-[clamp(16px,3vw,44px)] pb-10 pt-[clamp(18px,2vw,32px)]">
            <nav aria-label="Views" className="noprint mb-3 flex gap-1.5 md:hidden">{ROUTES.map(x => <a key={x.id} href={`#/${x.id}`} aria-current={x.id === r ? 'page' : undefined} className={cx('rounded-full px-3 py-1.5 text-[13px] font-bold no-underline', x.id === r ? 'bg-[var(--accent-fill)] text-white' : 'glass-inner text-ink')}>{x.label}</a>)}</nav>
            <div className="mb-2 flex flex-wrap gap-2"><span className="glass-inner rounded-full px-3 py-0.5 text-[12px] font-bold text-muted">For {aud}</span></div>
            {err && !d && <p role="alert" className="rounded-xl bg-surface p-4">{err}</p>}
            {!err && !d && <p className="text-muted" role="status">Loading…</p>}
            {d && r === 'leadership' && !sb && <Leadership d={d} staff={!!staff} onChange={refreshStaff} />}
            {d && r === 'leadership' && sb.startsWith('w/') && <WidgetDetail d={d} id={sb.slice(2)} />}
            {d && r === 'sponsor' && <Sponsor d={d} staff={!!staff} />}
            {d && r === 'civic' && <Civic d={d} />}
            <footer className="mt-10 border-t border-line pt-4 text-[13px] text-muted">{d?.data_line && <p data-testid="data-line" className="m-0 mb-1 font-bold text-ink">{d.data_line}</p>}Built {d?.built} from the QWELL impact ledger. Every view comes from the same append-only record, and each audience sees only what it's approved to see.</footer>
          </main>
        </div>
      </div>
    </>
  )
}
