import { useEffect, useState } from 'react'
import { Area, CartesianGrid, ComposedChart, Line, ReferenceArea, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { CalendarClock, Inbox, Send, Trash2, UserRound } from 'lucide-react'
import { Delta, GoalBar, NumberTicker, Panel, Sparkline, StatusBadge, cx } from './ui'
import { api, type QItem } from './api'

function TrendTip({ active, payload }: any) {
  if (!active || !payload?.length) return null
  const p = payload[0].payload
  return <div className="rounded-xl bg-ink px-3 py-2 text-[13px] text-card shadow-lg"><div className="font-bold">4 weeks ending {p.week_end}</div>
    <div className="tnum">{p.rate}% · {p.fulfilled} of {p.received} requests</div></div>
}

function Trend({ d }: { d: any }) {
  const pts = d.trend, last = pts[pts.length - 1], prev = pts[pts.length - 2]
  const [table, setTable] = useState(false)
  const desc = `Four-week fulfillment rate for the ${pts.length} weeks ending ${last.week_end}. It was ${prev.rate}% the week before and is ${last.rate}% now, below the 75% goal.`
  return (
    <Panel id="h-trend" title="Resource requests fulfilled, 4-week rate"
      action={<button type="button" onClick={() => setTable(t => !t)} aria-pressed={table} className="rounded-full border border-line px-3 py-1 text-[13px] font-bold hover:border-ink">{table ? 'Show as chart' : 'Show as table'}</button>}>
      {!table ? (
        <figure role="img" aria-label={desc} className="m-0">
          <div className="h-[300px] w-full">
            <ResponsiveContainer>
              <ComposedChart data={pts} margin={{ top: 28, right: 28, bottom: 4, left: -8 }} accessibilityLayer>
                <defs><linearGradient id="peak" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--accent)" stopOpacity={0.22} /><stop offset="100%" stopColor="var(--accent)" stopOpacity={0} /></linearGradient></defs>
                <CartesianGrid vertical={false} stroke="var(--grid)" />
                <ReferenceArea y1={75} y2={100} fill="var(--band)" ifOverflow="extendDomain" />
                <ReferenceLine y={75} stroke="var(--accent)" strokeDasharray="6 5" strokeWidth={2}
                  label={{ value: 'Goal 75%', position: 'insideTopLeft', fill: 'var(--accent)', fontSize: 13, fontWeight: 700 }} />
                <XAxis dataKey="short" tick={{ fill: 'var(--muted)', fontSize: 13, dy: 8 }} tickLine={false} axisLine={{ stroke: 'var(--grid)' }} interval={1} padding={{ left: 16, right: 8 }} height={36} />
                <YAxis domain={[d.axis_floor, 100]} ticks={[60, 70, 80, 90, 100].filter(t => t >= d.axis_floor)} tickFormatter={v => `${v}%`}
                  tick={{ fill: 'var(--muted)', fontSize: 13 }} tickLine={false} axisLine={false} width={52} />
                <Tooltip content={<TrendTip />} cursor={{ stroke: 'var(--muted)', strokeDasharray: '3 3' }} />
                <Area type="monotone" dataKey="rate" stroke="none" fill="url(#peak)" baseValue={d.axis_floor} isAnimationActive={false} tooltipType="none" activeDot={false} />
                <Line type="monotone" dataKey="rate" stroke="var(--ink)" strokeWidth={2.5} isAnimationActive={false}
                  dot={(p: any) => <circle key={p.index} cx={p.cx} cy={p.cy} r={p.index === pts.length - 1 ? 7 : 4} fill={p.payload.rate < 75 ? 'var(--alarm)' : 'var(--ink)'} stroke="var(--card)" strokeWidth={2} />}
                  activeDot={{ r: 8, stroke: 'var(--card)', strokeWidth: 2, fill: 'var(--ink)' }} />
                <ReferenceDot x={prev.short} y={prev.rate} r={0} label={{ value: `${prev.rate}%`, position: 'top', fill: 'var(--ink)', fontSize: 14, fontWeight: 700 }} />
                <ReferenceDot x={last.short} y={last.rate} r={0} label={{ value: `${last.rate}% · fell below goal`, position: 'left', offset: 14, fill: 'var(--alarm)', fontSize: 15, fontWeight: 800 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <figcaption className="mt-1 text-sm text-muted">Vertical axis starts at {d.axis_floor}%, not zero. Shaded band: at or above the 75% goal. Hover or use the arrow keys for each week.</figcaption>
        </figure>
      ) : (
        <div className="max-h-[320px] overflow-auto"><table className="w-full text-[15px]"><caption className="sr-only">{desc}</caption>
          <thead><tr className="text-left text-xs uppercase tracking-wide text-muted"><th scope="col" className="py-2">4 weeks ending</th><th scope="col">Fulfilled of received</th><th scope="col">Rate</th></tr></thead>
          <tbody>{pts.map((p: any) => <tr key={p.week_end} className="border-t border-line"><th scope="row" className="py-1.5 text-left font-semibold">{p.week_end}</th><td className="tnum">{p.fulfilled} of {p.received}</td><td className="tnum">{p.rate}%</td></tr>)}</tbody></table></div>
      )}
    </Panel>
  )
}

export const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')

const unitText = (w: any, v: number) => w.unit === 'usd' ? `$${v.toLocaleString('en-US')}` : w.unit === 'percent' ? `${v}%` : `${v.toLocaleString('en-US')} ${w.unit}`
const r1 = (x: number) => Math.round(x * 10) / 10

/** Drill-down for one widget, in the dashboard-1 card style: final values, no avatars, a stacked bar of real figures. */
export function WidgetDetail({ d, id }: { d: any; id: string }) {
  const w = d.widgets.find((x: any) => slug(x.name) === id)
  if (!w) return <p role="alert">That item isn't in this week's data. <a href="#/leadership">Back to overview</a></p>
  const pct = w.unit === 'percent'
  const t4 = d.trend[d.trend.length - 1]
  let segs: { label: string; value: number; cls: string; text: string }[] = []
  if (w.kind === 'goal' && pct && w.name.startsWith('Connect people')) {
    segs = [{ label: 'Fulfilled', value: t4.fulfilled, cls: 'bg-[var(--accent-fill)]', text: `${t4.fulfilled} requests` },
            { label: 'Not fulfilled yet', value: t4.received - t4.fulfilled, cls: 'bg-accent', text: `${t4.received - t4.fulfilled} requests` }]
  } else if (w.kind === 'goal' && pct) {
    segs = [{ label: 'Now', value: w.value, cls: 'bg-[var(--accent-fill)]', text: `${w.value}%` }]
    if (w.value < w.target) segs.push({ label: 'Gap to goal', value: r1(w.target - w.value), cls: 'bg-accent', text: `${r1(w.target - w.value)} pts` })
    segs.push({ label: 'Rest of 100%', value: r1(100 - Math.max(w.value, w.target)), cls: 'bg-[var(--line)]', text: '' })
  } else if (w.kind === 'goal') {
    segs = [{ label: 'Now', value: Math.min(w.value, w.target), cls: 'bg-[var(--accent-fill)]', text: unitText(w, w.value) }]
    if (w.value < w.target) segs.push({ label: 'Still to go', value: w.target - w.value, cls: 'bg-accent', text: unitText(w, w.target - w.value) })
    else segs.push({ label: 'Past the goal', value: w.value - w.target, cls: 'bg-[var(--accent-fill)] opacity-60', text: unitText(w, w.value - w.target) })
  }
  const total = segs.reduce((a, s) => a + s.value, 0) || 1
  return (
    <article className="mx-auto max-w-[760px]">
      <a href="#/leadership" className="glass-inner mb-4 inline-flex min-h-10 items-center gap-1.5 rounded-full px-3.5 text-[12.5px] font-bold text-ink no-underline">← Back to overview</a>
      <div className="rounded-2xl border bg-card p-6">
        <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
          <div><StatusBadge s={w.status} label={w.status_label} />
            <h1 className="glass-title mb-0 mt-3 text-[clamp(26px,3vw,38px)]">{w.name}</h1></div>
          {w.due && <span className="glass-inner rounded-full px-3 py-1.5 text-[13px] font-bold">Due {w.due}</span>}
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <section aria-labelledby="h-prog" className="glass-inner rounded-xl p-5 transition-transform motion-safe:hover:-translate-y-1">
            <h2 id="h-prog" className="m-0 mb-4 text-[14px] font-bold text-muted">{w.kind === 'grant' ? 'Amount requested' : 'Where it stands'}</h2>
            <p className="mb-4 mt-0"><span className="text-[40px] font-extrabold leading-none tracking-[-.04em]">{unitText(w, w.value)}</span>
              {w.target != null && <span className="ml-1.5 text-muted">goal {unitText(w, w.target)}</span>}</p>
            {segs.length > 0 && <>
              <div className="mb-2 flex h-2.5 w-full gap-[2px] overflow-hidden rounded-full bg-[var(--line)]" role="img"
                aria-label={segs.filter(s => s.text).map(s => `${s.label}: ${s.text}`).join('; ')}>
                {segs.map(s => <div key={s.label} className={cx('h-full', s.cls)} style={{ width: `${(100 * s.value) / total}%` }} />)}</div>
              <ul className="m-0 flex list-none flex-wrap gap-x-4 gap-y-1 p-0 text-[12.5px] text-muted">
                {segs.filter(s => s.text).map(s => <li key={s.label} className="flex items-center gap-1.5"><span aria-hidden className={cx('h-2 w-2 rounded-full', s.cls)} />{s.label} <b className="text-ink">{s.text}</b></li>)}</ul></>}
            {w.kind === 'grant' && <p className="m-0 text-[14px] font-semibold">{w.why}</p>}
          </section>
          <section aria-labelledby="h-own" className="rounded-xl border border-[#b7e4c4] bg-[#eaf8ee] p-5 text-[#0b3d1a] transition-transform motion-safe:hover:-translate-y-1">
            <h2 id="h-own" className="m-0 mb-4 text-[14px] font-bold text-[#1e5631]">Who owns it</h2>
            <p className="m-0 text-[24px] font-extrabold leading-tight">{w.owner}</p>
            <p className="mb-0 mt-3 text-[13px] font-semibold text-[#1e5631]">From the {w.source.toLowerCase()} · data through {d.as_of}</p>
          </section>
        </div>
        <div className="glass-inner mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl p-4">
          <p className="m-0 text-[14px] font-semibold"><span className="text-muted">Why it's {w.attention ? 'at the top' : 'listed here'}: </span>{w.why}</p>
          <a href="#/leadership" className="inline-flex min-h-10 shrink-0 items-center rounded-full bg-ink px-4 text-[12.5px] font-extrabold text-card no-underline">Back to overview →</a>
        </div>
      </div>
    </article>
  )
}

function Widget({ w, big }: { w: any; big?: boolean }) {
  const pct = w.unit === 'percent'
  const val = w.unit === 'usd' ? `$${w.value.toLocaleString('en-US')}` : `${w.value.toLocaleString('en-US')}${pct ? '%' : ''}`
  const max = w.target == null ? 0 : pct ? 100 : Math.max(w.target, w.value) * 1.1
  const accent = w.status === 'off_track' ? 'before:bg-critical' : w.status === 'at_risk' ? 'before:bg-warning' : w.status === 'upcoming' ? 'before:bg-muted' : 'before:bg-good'
  return (
    <article className={cx('relative flex min-w-0 flex-col overflow-hidden rounded-2xl border border-line bg-card p-4 shadow-[0_1px_2px_rgba(16,16,20,.04),0_8px_24px_rgba(16,16,20,.05)] before:absolute before:inset-x-0 before:top-0 before:h-1', accent)}>
      <div className="flex flex-wrap items-center justify-between gap-2"><StatusBadge s={w.status} label={w.status_label} />
        {w.due && <span className="inline-flex items-center gap-1 whitespace-nowrap text-[13px] font-bold text-accent"><CalendarClock size={14} aria-hidden />Due {w.due}</span>}</div>
      <h3 className="mb-0 mt-2.5 text-[15px] font-bold leading-snug"><a href={`#/leadership/w/${slug(w.name)}`} className="text-ink no-underline after:absolute after:inset-0 hover:underline">{w.name}</a></h3>
      <p className={cx('mb-0 mt-2 font-extrabold leading-none tracking-tight tnum', big ? 'text-[34px]' : 'text-[26px]')}>{val}
        {w.target != null && <span className="ml-1.5 text-[14px] font-semibold tracking-normal text-muted">goal {w.target.toLocaleString('en-US')}{pct ? '%' : ` ${w.unit}`}</span>}</p>
      {w.target != null && <GoalBar value={w.value} target={w.target} max={max} warn={w.status !== 'on_track'} tick={`Goal ${w.target.toLocaleString('en-US')}${pct ? '%' : ''}`}
        label={`${w.value}${pct ? '%' : ' ' + w.unit} against a goal of ${w.target}${pct ? '%' : ' ' + w.unit}`} />}
      <p className="mb-0 mt-auto pt-2 text-[14px] font-semibold">{w.why}</p>
      <p className="mb-0 mt-1 inline-flex items-center gap-1 text-[13px] text-muted"><UserRound size={13} aria-hidden />{w.owner} · {w.source}</p>
    </article>
  )
}

function Queue({ staff, onChange }: { staff: boolean; onChange: () => void }) {
  const [items, setItems] = useState<QItem[]>([]), [msg, setMsg] = useState('')
  const load = () => api<{ items: QItem[] }>('/api/queue').then(x => setItems(x.items)).catch(() => {})
  useEffect(() => { if (staff) { load(); const t = setInterval(load, 3000); return () => clearInterval(t) } }, [staff])
  const waiting = items.filter(i => i.state === 'waiting')
  if (!staff || items.length === 0) return null  // collapsed when empty; the top-bar count stays
  const act = async (id: string, what: 'approve' | 'discard') => {
    try { const r = await api<{ message: string }>(`/api/queue/${id}/${what}`, {}); setMsg(r.message) } catch (e: any) { setMsg(e.message) }
    load(); onChange()
  }
  return (
    <Panel id="h-queue" title={<span className="inline-flex items-center gap-2"><Inbox size={18} aria-hidden />Action queue <span className="rounded-full bg-accent px-2 text-[13px] text-card">{waiting.length}</span></span>} className="lg:col-span-12">
      <p role="status" aria-live="polite" className="m-0 text-[14px] font-semibold">{msg}</p>
      {items.length === 0 && <p className="m-0 text-muted">Nothing waiting. Drafts appear here when you make a decision above; nothing goes out until you approve it.</p>}
      <div className="grid gap-3 md:grid-cols-2">
        {items.map(i => (
          <article key={i.id} className="rounded-xl border border-line p-4">
            <p className="m-0 text-[13px] text-muted">To {i.to} · {i.purpose.replace('_', ' ')} · from “{i.from_action}”</p>
            <h3 className="mb-1 mt-1 text-[15px] font-bold">{i.subject}</h3>
            <pre className="m-0 whitespace-pre-wrap font-sans text-[14px]">{i.body}</pre>
            {i.state === 'waiting' ? <div className="mt-3 flex gap-2">
              <button type="button" onClick={() => act(i.id, 'approve')} className="inline-flex items-center gap-1.5 rounded-full bg-ink px-3 py-1.5 text-[13px] font-bold text-card"><Send size={14} aria-hidden />Approve and send to mock outbox</button>
              <button type="button" onClick={() => act(i.id, 'discard')} className="inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-[13px] font-bold"><Trash2 size={14} aria-hidden />Discard</button></div>
              : <p className="mb-0 mt-2 text-[14px] font-bold">{i.state === 'sent' ? '✓ Recorded in the mock outbox (never delivered)' : 'Discarded'}</p>}
          </article>))}
      </div>
    </Panel>
  )
}

export function Leadership({ d, staff, onChange }: { d: any; staff: boolean; onChange: () => void }) {
  return (
    <>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="glass-title m-0 text-[clamp(30px,3.4vw,48px)]">What changed this week</h1>
          <p className="mb-0 mt-2 text-[13px] text-muted">Private to QWELL leadership · data through {d.as_of}</p></div>
        <div className="glass-inner inline-flex items-center rounded-full p-[3px] text-[11.5px] font-bold"><span className="rounded-full bg-ink px-3 py-2 text-card">Week ending {d.kpis[1].sub.replace('Week ending ', '')}</span></div>
      </div>
      {(() => { const k0 = d.kpis[0], rest = d.kpis.slice(1); const off = d.attention.filter((w: any) => w.status === 'off_track').length; return (
      <div className="mb-6 grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <div className="rounded-2xl border bg-card p-4">
          <div className="flex items-center justify-between gap-2"><p className="m-0 text-[13px] font-extrabold">{k0.label.replace(', 4 weeks', '')}</p><span className="glass-inner rounded-full px-2 py-0.5 text-[11px] font-bold">4 weeks</span></div>
          <p className="mb-2 mt-1 text-[clamp(40px,4.4vw,58px)] font-extrabold leading-none tracking-[-.03em]"><NumberTicker value={k0.value} decimals={1} suffix="%" /></p>
          <Delta now={k0.value} prev={k0.prev} unit={k0.delta_unit} goodWhen={k0.good_when} />
          <div className="mt-4 grid grid-cols-2 gap-2">
            <a href="#h-trend" className="inline-flex min-h-10 items-center justify-center gap-1.5 rounded-full bg-[var(--accent-fill)] px-3 text-[12px] font-bold text-white no-underline">View trend ↗</a>
            <a href="#h-now" className="glass-raised inline-flex min-h-10 items-center justify-center gap-1.5 rounded-full px-3 text-[12px] font-extrabold text-ink no-underline">Needs attention →</a></div>
          <div className="glass-inner mt-3 grid grid-cols-3 gap-1 rounded-2xl p-2.5 text-[11.5px]">
            <div><span className="block text-muted">Fulfilled</span><b className="text-[15px]">{d.trend[d.trend.length - 1].fulfilled}</b></div>
            <div><span className="block text-muted">Received</span><b className="text-[15px]">{d.trend[d.trend.length - 1].received}</b></div>
            <div><span className="block text-muted">Goal</span><b className="text-[15px]">{d.headline.goal}%</b></div></div>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="glass-hot flex flex-col rounded-2xl border bg-card p-4 text-ink">
            <p className="m-0 text-[13px] font-extrabold"><a href="#h-now" className="text-ink no-underline hover:underline">Needs attention now</a></p>
            <p className="mb-1 mt-1 text-[clamp(28px,2.4vw,35px)] font-extrabold leading-none tracking-[-.03em]">{d.attention.length}</p>
            <ul className="m-0 mt-1 list-none space-y-1 p-0 text-[12.5px] font-semibold">{d.attention.map((w: any) =>
              <li key={w.name}><a href={`#/leadership/w/${slug(w.name)}`} className="flex items-center gap-1.5 text-ink no-underline hover:underline">
                <span aria-hidden className={cx('h-2 w-2 flex-none rounded-full', w.status === 'off_track' ? 'bg-critical' : 'bg-warning')} /><span className="truncate">{w.name}</span>
                <span className="sr-only">({w.status_label})</span></a></li>)}</ul>
            <p className="m-0 mt-auto pt-2 text-[12px] font-semibold">{off} off track · {d.attention.length - off} at risk or due soon</p></div>
          {rest.map((k: any) => (
            <div key={k.label} className="flex flex-col rounded-2xl border bg-card p-4">
              <p className="m-0 text-[13px] font-extrabold">{k.label}</p>
              <p className="mb-1.5 mt-1 text-[clamp(28px,2.4vw,35px)] font-extrabold leading-none tracking-[-.03em]"><NumberTicker value={k.value} decimals={0} prefix={k.unit === '$' ? '$' : ''} /></p>
              <div className="flex flex-wrap items-end justify-between gap-2"><Delta now={k.value} prev={k.prev} unit={k.delta_unit} goodWhen={k.good_when} /><Sparkline values={k.spark} label={k.label} /></div>
              <p className="mb-0 mt-auto pt-2 text-[12px] text-muted">{k.sub}</p>
            </div>))}
        </div>
      </div>) })()}
      <section aria-labelledby="h-now" className="mb-6">
        <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2"><h2 id="h-now" className="m-0 text-xl font-bold tracking-tight">Needs attention now ({d.attention.length})</h2>
          <p className="m-0 text-[13px] text-muted">Sorted from the data: off track, at risk, grant deadlines within 21 days.</p></div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">{d.attention.map((w: any) => <Widget key={w.name} w={w} big />)}</div>
      </section>
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-12">
        <Queue staff={staff} onChange={onChange} />
        <div className="min-w-0 lg:col-span-8"><Trend d={d} /></div>
        <div className="min-w-0 lg:col-span-4"><Panel id="h-brief" title="This week, from the ledger">
          {d.brief.blocked ? <p role="alert">{d.brief.blocked}</p> : <>
            <ul className="mt-0 list-disc space-y-1 pl-5 text-[15px]">{d.brief.progress.map((x: string) => <li key={x}>{x}</li>)}</ul>
            <p className="mb-0 text-[13px] text-muted">Every number is checked against the ledger.</p></>}
          <h3 className="mb-1 mt-5 text-[15px] font-bold">How fresh each source is</h3>
          <table className="w-full text-[14px]"><tbody>{d.freshness.map((f: any) => <tr key={f.source} className="border-t border-line"><th scope="row" className="py-1.5 pr-3 text-left font-semibold">{f.source}</th><td className="py-1.5 text-muted">{f.through}</td></tr>)}</tbody></table>
        </Panel></div>
      </div>
      <section aria-labelledby="h-rest" className="mt-6">
        <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2"><h2 id="h-rest" className="m-0 text-xl font-bold tracking-tight">Coming up and on track ({d.widgets.length - d.attention.length})</h2>
          <p className="m-0 text-[13px] text-muted">Later grant deadlines first, then goals closest to their target.</p></div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">{d.widgets.filter((w: any) => !w.attention).map((w: any) => <Widget key={w.name} w={w} />)}</div>
      </section>
      <div className="mt-6 rounded-2xl bg-surface p-4 text-[15px]">Wellbeing outcomes come from different survey respondents each quarter, and nothing here claims a program caused a change in them. See them with small groups protected in the <a href="#/civic" className="font-semibold">civic partner view</a>.</div>
    </>
  )
}
