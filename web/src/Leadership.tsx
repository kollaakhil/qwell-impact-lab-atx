import { useEffect, useState } from 'react'
import { CartesianGrid, Line, LineChart, ReferenceArea, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { CalendarClock, Inbox, Send, Trash2, UserRound } from 'lucide-react'
import { Delta, Disclosure, GoalBar, NumberTicker, Panel, StatusBadge, cx } from './ui'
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
              <LineChart data={pts} margin={{ top: 28, right: 28, bottom: 4, left: -8 }} accessibilityLayer>
                <CartesianGrid vertical={false} stroke="var(--grid)" />
                <ReferenceArea y1={75} y2={100} fill="var(--band)" ifOverflow="extendDomain" />
                <ReferenceLine y={75} stroke="var(--accent)" strokeDasharray="6 5" strokeWidth={2}
                  label={{ value: 'Goal 75%', position: 'insideTopLeft', fill: 'var(--accent)', fontSize: 13, fontWeight: 700 }} />
                <XAxis dataKey="short" tick={{ fill: 'var(--muted)', fontSize: 13, dy: 8 }} tickLine={false} axisLine={{ stroke: 'var(--grid)' }} interval={1} padding={{ left: 16, right: 8 }} height={36} />
                <YAxis domain={[d.axis_floor, 100]} ticks={[60, 70, 80, 90, 100].filter(t => t >= d.axis_floor)} tickFormatter={v => `${v}%`}
                  tick={{ fill: 'var(--muted)', fontSize: 13 }} tickLine={false} axisLine={false} width={52} />
                <Tooltip content={<TrendTip />} cursor={{ stroke: 'var(--muted)', strokeDasharray: '3 3' }} />
                <Line type="monotone" dataKey="rate" stroke="var(--ink)" strokeWidth={2.5} isAnimationActive={false}
                  dot={(p: any) => <circle key={p.index} cx={p.cx} cy={p.cy} r={p.index === pts.length - 1 ? 7 : 4} fill={p.payload.rate < 75 ? 'var(--accent)' : 'var(--ink)'} stroke="var(--card)" strokeWidth={2} />}
                  activeDot={{ r: 8, stroke: 'var(--card)', strokeWidth: 2, fill: 'var(--ink)' }} />
                <ReferenceDot x={prev.short} y={prev.rate} r={0} label={{ value: `${prev.rate}%`, position: 'top', fill: 'var(--ink)', fontSize: 14, fontWeight: 700 }} />
                <ReferenceDot x={last.short} y={last.rate} r={0} label={{ value: `${last.rate}% · fell below goal`, position: 'left', offset: 14, fill: 'var(--accent)', fontSize: 15, fontWeight: 800 }} />
              </LineChart>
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

function Decisions({ d, staff, onChange }: { d: any; staff: boolean; onChange: () => void }) {
  const [done, setDone] = useState<Record<string, string>>({})
  const [msg, setMsg] = useState('')
  useEffect(() => { if (staff) api<{ decisions: Record<string, string> }>('/api/decisions').then(x => setDone(x.decisions)).catch(() => {}) }, [staff])
  const choose = async (id: string, choice: string) => {
    try { const r = await api<{ message: string }>('/api/decide', { action_id: id, choice }); setDone(x => ({ ...x, [id]: choice })); setMsg(r.message); onChange() }
    catch (e: any) { setMsg(e.message) }
  }
  return (
    <Panel id="h-decide" title={`Decide this week (${d.actions.length})`}>
      <p className="sr-only" role="status" aria-live="polite">{msg}</p>
      <ol className="m-0 list-none space-y-3 p-0">
        {d.actions.map((a: any) => (
          <li key={a.id} className="rounded-xl border border-line border-l-4 border-l-accent bg-card p-4">
            <div className="flex flex-wrap items-start justify-between gap-2"><h3 className="m-0 text-[15px] font-bold leading-snug">{a.title}</h3>
              <span className="inline-flex items-center gap-1 whitespace-nowrap text-[13px] font-bold text-accent"><CalendarClock size={14} aria-hidden />{a.due === 'This week' ? 'This week' : `Due ${a.due}`}</span></div>
            <p className="mb-1 mt-1.5 text-[14px] leading-relaxed">{a.body}</p>
            <p className="m-0 inline-flex items-center gap-1 text-[13px] text-muted"><UserRound size={13} aria-hidden />{a.owner}{a.evidence ? ` · ${a.evidence}` : ''}</p>
            {staff ? (done[a.id]
              ? <p className="mb-0 mt-2 text-[14px] font-bold">✓ Decided: {done[a.id]}</p>
              : <div className="mt-3 flex flex-wrap gap-2">{a.choices.map((c: string, i: number) =>
                  <button key={c} type="button" onClick={() => choose(a.id, c)} className={cx('rounded-full border px-3 py-1.5 text-[13px] font-bold', i === 0 ? 'border-ink bg-ink text-card' : 'border-line bg-card hover:border-ink')}>{c}</button>)}</div>)
              : null}
          </li>))}
      </ol>
      {!staff && <p className="mb-0 mt-3 text-[13px] text-muted">To decide from here, open this page through <code>python -m impact serve</code>. Nothing is sent without a person's approval.</p>}
    </Panel>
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

function Goals({ d }: { d: any }) {
  const [all, setAll] = useState(false)
  const attention = d.goals.filter((g: any) => g.status !== 'on_track'), ok = d.goals.filter((g: any) => g.status === 'on_track')
  const row = (g: any) => {
    const pct = g.unit === 'percent', u = pct ? '%' : ''
    const max = pct ? 100 : Math.max(g.target, g.current) * 1.1
    return (
      <li key={g.code} className="border-b border-line py-3.5 last:border-0">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1"><StatusBadge s={g.status} /><span className="min-w-0 flex-1 font-semibold">{g.name}</span>
          <span className="tnum text-lg font-extrabold">{g.current.toLocaleString('en-US')}{u}</span></div>
        <div className="mt-1 flex flex-wrap items-center gap-2 text-[13px] text-muted"><span>Owner: {g.owner}</span><span aria-hidden>·</span>
          <span>Goal {g.target.toLocaleString('en-US')}{pct ? '%' : ` ${g.unit}`}</span>
          {g.previous != null && <Delta now={g.current} prev={g.previous} unit={pct ? 'pts' : ''} goodWhen="up" vs="since last report" />}</div>
        <GoalBar value={g.current} target={g.target} max={max} warn={g.status !== 'on_track'} tick={`Goal ${g.target.toLocaleString('en-US')}${u}`}
          label={`${g.current}${u} against a goal of ${g.target}${pct ? '%' : ' ' + g.unit}`} />
        <Disclosure summary="How this is counted"><dl className="m-0 grid grid-cols-[max-content_1fr] gap-x-3 gap-y-1"><dt className="font-bold text-ink">Period</dt><dd className="m-0">{g.period}</dd>
          <dt className="font-bold text-ink">Status rule</dt><dd className="m-0">{g.rule}</dd><dt className="font-bold text-ink">Source</dt><dd className="m-0">Goals file, recomputed weekly (goal {g.code})</dd></dl></Disclosure>
      </li>)
  }
  return (
    <Panel id="h-goals" title="Goals by risk"
      action={<button type="button" onClick={() => setAll(a => !a)} aria-expanded={all} className="rounded-full border border-line px-3 py-1 text-[13px] font-bold hover:border-ink">{all ? 'Hide' : 'Show'} {ok.length} on track</button>}>
      <ul className="m-0 list-none p-0">{attention.map(row)}{all && ok.map(row)}</ul>
    </Panel>
  )
}

export function Leadership({ d, staff, onChange }: { d: any; staff: boolean; onChange: () => void }) {
  const h = d.headline
  return (
    <>
      <h1 className="mb-1 mt-1 text-[clamp(28px,3.4vw,40px)] font-extrabold leading-tight tracking-tight">What changed this week</h1>
      <p className="mb-1 text-[14px] font-semibold text-muted">Private to QWELL leadership · data through {d.as_of}</p>
      <p className="mb-5 mt-2 max-w-[75ch] text-lg text-muted">Resource requests fulfilled fell below the {h.goal}% goal{h.first_time_weeks ? ` for the first time in ${h.first_time_weeks} weeks` : ''}, to <strong className="text-ink">{h.value}%</strong>. <strong className="text-ink">{d.actions.length} things need your decision this week.</strong></p>
      <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {d.kpis.map((k: any) => (
          <div key={k.label} className="rounded-2xl border border-line bg-card p-4">
            <p className="m-0 text-xs font-bold uppercase tracking-[.07em] text-muted">{k.label}</p>
            <p className="my-1.5 text-[32px] font-extrabold leading-none tracking-tight"><NumberTicker value={k.value} decimals={k.unit === '%' ? 1 : 0} prefix={k.unit === '$' ? '$' : ''} suffix={k.unit === '%' ? '%' : ''} /></p>
            <Delta now={k.value} prev={k.prev} unit={k.delta_unit} goodWhen={k.good_when} />
            <p className="mb-0 mt-2 text-[13px] text-muted">{k.sub}</p>
          </div>))}
      </div>
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-12">
        <Queue staff={staff} onChange={onChange} />
        <div className="grid min-w-0 gap-4 lg:col-span-8"><Trend d={d} /><Goals d={d} /></div>
        <div className="grid min-w-0 gap-4 lg:col-span-4"><Decisions d={d} staff={staff} onChange={onChange} />
        <Panel id="h-brief" title="Monday brief">
          {d.brief.blocked ? <p role="alert">{d.brief.blocked}</p> : <>
            <h3 className="mb-1 text-[15px] font-bold">Progress this week</h3>
            <ul className="mt-0 list-disc space-y-1 pl-5 text-[15px]">{d.brief.progress.map((x: string) => <li key={x}>{x}</li>)}</ul>
            <h3 className="mb-1 text-[15px] font-bold">Next action</h3><p className="mt-0 text-[15px]">{d.brief.next_action}</p>
            <p className="mb-0 text-[13px] text-muted">Every number is checked against the ledger before the brief is written.</p></>}
          <h3 className="mb-1 mt-5 text-[15px] font-bold">How fresh each source is</h3>
          <table className="w-full text-[14px]"><tbody>{d.freshness.map((f: any) => <tr key={f.source} className="border-t border-line"><th scope="row" className="py-1.5 pr-3 text-left font-semibold">{f.source}</th><td className="py-1.5 text-muted">{f.through}</td></tr>)}</tbody></table>
        </Panel></div>
        <div className="rounded-2xl bg-surface p-4 text-[15px] lg:col-span-12">Wellbeing outcomes come from different survey respondents each quarter, and nothing here claims a program caused a change in them. See them with small groups protected in the <a href="#/civic" className="font-semibold">civic partner view</a>.</div>
      </div>
    </>
  )
}
