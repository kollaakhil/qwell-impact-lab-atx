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
                  dot={(p: any) => <circle key={p.index} cx={p.cx} cy={p.cy} r={p.index === pts.length - 1 ? 7 : 4} fill={p.payload.rate < 75 ? 'var(--accent)' : 'var(--ink)'} stroke="var(--card)" strokeWidth={2} />}
                  activeDot={{ r: 8, stroke: 'var(--card)', strokeWidth: 2, fill: 'var(--ink)' }} />
                <ReferenceDot x={prev.short} y={prev.rate} r={0} label={{ value: `${prev.rate}%`, position: 'top', fill: 'var(--ink)', fontSize: 14, fontWeight: 700 }} />
                <ReferenceDot x={last.short} y={last.rate} r={0} label={{ value: `${last.rate}% · fell below goal`, position: 'left', offset: 14, fill: 'var(--accent)', fontSize: 15, fontWeight: 800 }} />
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

function Widget({ w, big }: { w: any; big?: boolean }) {
  const pct = w.unit === 'percent'
  const val = w.unit === 'usd' ? `$${w.value.toLocaleString('en-US')}` : `${w.value.toLocaleString('en-US')}${pct ? '%' : ''}`
  const max = w.target == null ? 0 : pct ? 100 : Math.max(w.target, w.value) * 1.1
  const accent = w.status === 'off_track' ? 'before:bg-critical' : w.status === 'at_risk' ? 'before:bg-warning' : w.status === 'upcoming' ? 'before:bg-muted' : 'before:bg-good'
  return (
    <article className={cx('relative flex min-w-0 flex-col overflow-hidden rounded-2xl border border-line bg-card p-4 shadow-[0_1px_2px_rgba(16,16,20,.04),0_8px_24px_rgba(16,16,20,.05)] before:absolute before:inset-x-0 before:top-0 before:h-1', accent)}>
      <div className="flex flex-wrap items-center justify-between gap-2"><StatusBadge s={w.status} label={w.status_label} />
        {w.due && <span className="inline-flex items-center gap-1 whitespace-nowrap text-[13px] font-bold text-accent"><CalendarClock size={14} aria-hidden />Due {w.due}</span>}</div>
      <h3 className="mb-0 mt-2.5 text-[15px] font-bold leading-snug">{w.name}</h3>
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
  const h = d.headline
  return (
    <>
      <h1 className="mb-1 mt-1 text-[clamp(28px,3.4vw,40px)] font-extrabold leading-tight tracking-tight">What changed this week</h1>
      <p className="mb-1 text-[14px] font-semibold text-muted">Private to QWELL leadership · data through {d.as_of}</p>
      <p className="mb-5 mt-2 max-w-[75ch] text-lg text-muted">Resource requests fulfilled fell below the {h.goal}% goal{h.first_time_weeks ? ` for the first time in ${h.first_time_weeks} weeks` : ''}, to <strong className="text-ink">{h.value}%</strong>. <strong className="text-ink">{d.attention.length} items need attention now.</strong></p>
      <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {d.kpis.map((k: any) => (
          <div key={k.label} className="rounded-2xl border border-line bg-card p-4 shadow-[0_1px_2px_rgba(16,16,20,.04),0_8px_24px_rgba(16,16,20,.05)]">
            <p className="m-0 text-xs font-bold uppercase tracking-[.07em] text-muted">{k.label}</p>
            <p className="my-1.5 text-[32px] font-extrabold leading-none tracking-tight"><NumberTicker value={k.value} decimals={k.unit === '%' ? 1 : 0} prefix={k.unit === '$' ? '$' : ''} suffix={k.unit === '%' ? '%' : ''} /></p>
            <div className="flex flex-wrap items-end justify-between gap-2"><Delta now={k.value} prev={k.prev} unit={k.delta_unit} goodWhen={k.good_when} /><Sparkline values={k.spark} label={k.label} /></div>
            <p className="mb-0 mt-2 text-[13px] text-muted">{k.sub}</p>
          </div>))}
      </div>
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
