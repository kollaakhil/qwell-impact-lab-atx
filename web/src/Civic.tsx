import { useState } from 'react'
import { Download, Lock, Quote } from 'lucide-react'
import { Panel, cx } from './ui'

// WCAG text colour from the actual background hex: black or white, whichever has more contrast.
const lum = (h: string) => { const c = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2] }
const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05) }
export const textOn = (bg: string) => ratio('#191919', bg) >= ratio('#ffffff', bg) ? '#191919' : '#ffffff'

function Grid({ d, measure, seg }: { d: any; measure: any; seg: string }) {
  const periods = [...d.quarters, d.year]
  const rows = d.rows.filter((r: any) => r.measure === measure.key && r.segment === seg)
  const by = new Map(rows.map((r: any) => [`${r.period}|${r.area}`, r]))
  const areas = [...new Set(rows.map((r: any) => r.area).filter((a: string) => a !== d.all))].sort() as string[]
  areas.push(d.all)
  const pct = measure.key.includes('pct') ? '%' : ''
  const fmt = (v: number) => `${v.toFixed(pct ? 1 : 2)}${pct}`
  const pub = rows.filter((r: any) => r.n != null).map((r: any) => r.value as number)   // scale from PUBLISHED cells only
  const lo = Math.min(...pub), hi = Math.max(...pub)
  const shade = (v: number) => d.scale[hi > lo ? Math.min(d.scale.length - 1, Math.floor(((v - lo) / (hi - lo)) * d.scale.length)) : 2]
  const yr = rows.filter((r: any) => r.period === d.year && r.area !== d.all && r.n != null).sort((a: any, b: any) => b.value - a.value)
  return (
    <Panel title={d.segments[seg]} className="mb-4">
      {yr.length >= 2 && <p className="-mt-1 mb-3 font-semibold">Full year: highest in {yr[0].area} ({fmt(yr[0].value)}), lowest in {yr[yr.length - 1].area} ({fmt(yr[yr.length - 1].value)}).</p>}
      <div className="overflow-x-auto"><table className="w-full min-w-[600px] table-fixed border-separate border-spacing-1">
        <caption className="sr-only">{measure.name}, {d.segments[seg]}</caption>
        <thead><tr><th scope="col" className="w-[150px] text-left text-xs uppercase tracking-wide text-muted">Area</th>
          {periods.map(p => <th key={p} scope="col" className="text-xs uppercase tracking-wide text-muted">{p.replace('FY2026-', '').replace('FY2026', 'Full year')}</th>)}</tr></thead>
        <tbody>{areas.map(a => <tr key={a}><th scope="row" className="whitespace-nowrap pr-2 text-left font-semibold">{a}</th>
          {periods.map(p => {
            const r: any = by.get(`${p}|${a}`)
            if (!r) return <td key={p} />
            if (r.n == null) {
              const small = r.status.includes('fewer')
              return <td key={p}><div title={small ? 'Withheld: fewer than 10 people answered' : 'Withheld so a small group cannot be worked out'}
                className={cx('rounded-lg px-1 py-2 text-center text-[13px] font-bold leading-tight', small ? 'hatch45' : 'dots', a === d.all && 'ring-2 ring-ink ring-inset')}>
                <Lock size={13} className="mr-1 inline -translate-y-px" aria-hidden />Withheld<span className="block text-xs font-medium">{small ? 'fewer than 10' : 'protects a small group'}</span></div></td>
            }
            const s = shade(r.value)
            return <td key={p}><div tabIndex={0} title={`${a}, ${p.replace('FY2026-', '')}: ${fmt(r.value)} from ${r.n.toLocaleString()} people`}
              className={cx('rounded-lg px-1 py-2 text-center font-bold leading-tight transition-transform hover:scale-[1.04] tnum', a === d.all && 'ring-2 ring-ink ring-inset')} style={{ background: s.bg, color: textOn(s.bg) }}>
              {fmt(r.value)}<span className="block text-xs font-medium">{r.n.toLocaleString()} people</span></div></td>
          })}</tr>)}</tbody></table></div>
      <div className="mt-3 flex flex-wrap items-center gap-3 text-[14px] text-muted"><span>Lighter</span>
        <span className="inline-flex" aria-hidden>{d.scale.map((s: any) => <span key={s.bg} className="h-4 w-5 first:rounded-l last:rounded-r" style={{ background: s.bg }} />)}</span>
        <span>Darker = {measure.darker}</span><span>Scale {fmt(lo)} to {fmt(hi)}, shown cells only</span></div>
      <p className="mb-0 mt-2 text-[13px] text-muted">Small differences may not be meaningful: some groups here are as small as {Math.min(...rows.filter((r: any) => r.n != null).map((r: any) => r.n))} people.</p>
    </Panel>
  )
}

function Summary({ d, measure }: { d: any; measure: any }) {
  // Computed from PUBLISHED cells only: all respondents, full study year.
  const rows = d.rows.filter((r: any) => r.measure === measure.key && r.segment === 'all_respondents' && r.period === d.year && r.n != null)
  const total = rows.find((r: any) => r.area === d.all)
  const areas = rows.filter((r: any) => r.area !== d.all).sort((a: any, b: any) => b.value - a.value)
  const pct = measure.key.includes('pct') ? '%' : ''
  const fmt = (v: number) => `${v.toFixed(pct ? 1 : 2)}${pct}`
  const tiles: [string, string, string][] = []
  if (total) tiles.push(['Greater Austin, full year', fmt(total.value), `${total.n.toLocaleString('en-US')} respondents`])
  if (areas.length > 1) {
    tiles.push(['Highest area', fmt(areas[0].value), areas[0].area])
    tiles.push(['Lowest area', fmt(areas[areas.length - 1].value), areas[areas.length - 1].area])
  }
  tiles.push(['Cells withheld', `${d.primary_withheld} + ${d.complementary_withheld}`, 'small group + protective'])
  return (
    <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
      {tiles.map(([k, v, sub]) => <div key={k} className="rounded-2xl border border-line bg-card p-4 shadow-[0_1px_2px_rgba(16,16,20,.04),0_8px_24px_rgba(16,16,20,.05)]">
        <p className="m-0 text-xs font-bold uppercase tracking-[.07em] text-muted">{k}</p><p className="mb-0 mt-1 text-[28px] font-extrabold leading-none tnum">{v}</p><p className="mb-0 mt-1.5 text-[13px] text-muted">{sub}</p></div>)}
    </div>
  )
}

export function Civic({ d }: { d: any }) {
  const [m, setM] = useState(0), [msg, setMsg] = useState('')
  const cite = `QWELL Community Foundation (2026). Community wellbeing in Greater Austin, study year Dec 1, 2025 – Nov 30, 2026. Fictional demo data; small groups withheld.`
  return (
    <>
      <h1 className="mb-1 mt-1 text-[clamp(28px,3.4vw,40px)] font-extrabold leading-tight tracking-tight">Community wellbeing in Greater Austin</h1>
      <p className="mb-5 text-lg text-muted">Fictional survey results for our civic partners. Study year Dec 1, 2025 – Nov 30, 2026, released quarterly.</p>
      <div className="mb-4 grid gap-4 lg:grid-cols-12">
        <Panel id="h-protect" title="How small groups are protected" className="lg:col-span-8">
          <p className="m-0"><strong>{d.primary_withheld} cell is withheld because fewer than 10 people answered</strong>, plus <strong>{d.complementary_withheld} more</strong> so it can't be worked out by subtracting from the totals. Disclosure check: <strong>✓ passed</strong>.</p>
          <div className="mt-3 flex flex-wrap gap-4 text-[14px] text-muted">
            <span className="inline-flex items-center gap-2"><span className="hatch45 h-6 w-9 rounded" />Withheld: fewer than 10 people (striped)</span>
            <span className="inline-flex items-center gap-2"><span className="dots h-6 w-9 rounded" />Withheld to protect a small group (dotted)</span>
            <span className="inline-flex items-center gap-2"><span className="h-6 w-9 rounded ring-2 ring-ink ring-inset" />Greater Austin total</span></div>
        </Panel>
        <Panel id="h-use" title="Use this data" className="lg:col-span-4">
          <div className="flex flex-wrap gap-2">
            <a href="../data/civic_rows.csv" download className="inline-flex items-center gap-1.5 rounded-full bg-ink px-3 py-1.5 text-[13px] font-bold text-card no-underline"><Download size={14} aria-hidden />Download suppressed data (CSV)</a>
            <button type="button" onClick={() => navigator.clipboard?.writeText(cite).then(() => setMsg('Citation copied'), () => setMsg('Select the citation and copy it'))} className="inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-[13px] font-bold"><Quote size={14} aria-hidden />Copy citation</button></div>
          <p className="mb-0 mt-2 text-[13px] text-muted">The download holds only what you see here; withheld cells stay blank.</p>
          <p role="status" aria-live="polite" className="m-0 text-[14px] font-semibold">{msg}</p>
        </Panel>
      </div>
      <h2 className="mb-2 mt-6 text-xl font-bold">Choose a measure</h2>
      <div role="radiogroup" aria-label="Measure" className="mb-4 flex flex-wrap gap-2">
        {d.measures.map((x: any, i: number) => <button key={x.key} type="button" role="radio" aria-checked={i === m} onClick={() => setM(i)}
          onKeyDown={e => { if (e.key === 'ArrowRight' || e.key === 'ArrowDown') setM((m + 1) % d.measures.length); if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') setM((m + d.measures.length - 1) % d.measures.length) }}
          tabIndex={i === m ? 0 : -1} className={cx('rounded-full border px-4 py-2 font-semibold', i === m ? 'border-ink bg-ink text-card' : 'border-line bg-card hover:border-ink')}>{x.name}</button>)}
      </div>
      <Summary d={d} measure={d.measures[m]} />
      <p className="mb-3 text-[15px] text-muted">{d.measures[m].explain} Rows are areas of Greater Austin; columns are quarters of the study year.</p>
      {Object.keys(d.segments).map(seg => <Grid key={seg} d={d} measure={d.measures[m]} seg={seg} />)}
      <Panel id="h-reach" title="Reach by area" className="mt-6">
        <div className="overflow-x-auto"><table className="w-full text-[15px]"><thead><tr className="text-left text-xs uppercase tracking-wide text-muted"><th scope="col" className="py-2">Area</th><th scope="col">Members</th><th scope="col">Event attendance, study year</th><th scope="col">Share reached</th></tr></thead>
          <tbody>{d.reach.map((r: any) => <tr key={r.area} className="border-t border-line"><th scope="row" className="py-2 text-left font-semibold">{r.area}</th><td className="tnum">{r.members?.toLocaleString() ?? 'Withheld'}</td><td className="tnum">{r.served?.toLocaleString() ?? 'Withheld'}</td><td className="text-muted">{r.pct != null ? `${r.pct}%` : 'Not yet approved for sharing'}</td></tr>)}</tbody></table></div>
        <p className="mb-0 mt-2 text-[13px] text-muted">Population estimates are illustrative. Event attendance counts visits, so one person at two events counts twice.</p>
      </Panel>
    </>
  )
}
