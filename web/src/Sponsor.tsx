import { useEffect, useState } from 'react'
import { Copy, Printer, ShieldCheck } from 'lucide-react'
import { GoalBar, NumberTicker, Panel, Disclosure } from './ui'
import { api } from './api'

export function Sponsor({ d, staff }: { d: any; staff: boolean }) {
  const [sentence, setSentence] = useState<string | null>(d.approved_sentence)
  const [draft, setDraft] = useState(''), [msg, setMsg] = useState('')
  useEffect(() => { if (staff && !sentence) api<{ sentence: string }>('/api/sponsor/draft').then(x => setDraft(x.sentence)).catch(() => {}) }, [staff, sentence])
  const approve = async () => { try { const r = await api<{ sentence: string; message: string }>('/api/sponsor/approve', {}); setSentence(r.sentence); setMsg(r.message) } catch (e: any) { setMsg(e.message) } }
  const copy = () => navigator.clipboard?.writeText(sentence || '').then(() => setMsg('Copied to clipboard'), () => setMsg('Select the text and copy it'))
  const below = d.goal != null && d.rate != null && d.rate < d.goal
  return (
    <div className="mx-auto max-w-[880px]">
      {staff && (
        <div className="noprint sticky top-[62px] z-30 mb-4 flex flex-wrap items-center gap-2 rounded-2xl border border-accent bg-accent-soft p-3">
          <p className="m-0 mr-auto inline-flex items-center gap-2 font-bold"><ShieldCheck size={18} aria-hidden />Staff preview: this is what the sponsor sees</p>
          {!sentence && draft && <button type="button" onClick={approve} className="rounded-full bg-ink px-3 py-1.5 text-[13px] font-bold text-card">Approve sentence and queue to mock outbox</button>}
          <button type="button" onClick={() => print()} className="inline-flex items-center gap-1.5 rounded-full border border-line bg-card px-3 py-1.5 text-[13px] font-bold"><Printer size={14} aria-hidden />Print</button>
          <p role="status" aria-live="polite" className="m-0 w-full text-[14px] font-semibold empty:hidden">{msg}</p>
          {!sentence && draft && <p className="m-0 w-full text-[14px]"><b>Draft:</b> {draft}</p>}
        </div>)}
      <h1 className="mb-1 mt-1 text-[clamp(28px,3.4vw,40px)] font-extrabold leading-tight tracking-tight">Your support at work: resource referrals</h1>
      <p className="mb-5 text-lg text-muted">A program update from QWELL for the sponsor of our resource referral program.</p>
      {d.rate == null ? <Panel className="mb-4"><p className="m-0 text-2xl font-bold">{d.rate_display || 'No days reported yet'}</p></Panel> : <>
      <div className="mb-4 grid gap-4 sm:grid-cols-3">
        <section aria-labelledby="h-rate" className={`relative overflow-hidden rounded-2xl border border-line bg-card p-5 shadow-[0_1px_2px_rgba(16,16,20,.04),0_8px_24px_rgba(16,16,20,.05)] before:absolute before:inset-x-0 before:top-0 before:h-1 sm:col-span-3 ${below ? 'before:bg-warning' : 'before:bg-good'}`}>
          <h2 id="h-rate" className="m-0 text-xs font-bold uppercase tracking-[.07em] text-muted">Requests fulfilled · {d.period}</h2>
          <p className="m-0 mt-1 text-[clamp(64px,10vw,104px)] font-extrabold leading-none tracking-[-.04em]"><NumberTicker value={d.rate} decimals={d.rate % 1 ? 1 : 0} suffix="%" /></p>
          {d.goal != null && <GoalBar value={d.rate} target={d.goal} max={100} warn={below} tick={`Goal ${d.goal}%`} label={`${d.rate} percent fulfilled; the goal is ${d.goal} percent`} />}
          <p className="m-0 text-lg font-semibold">{d.goal != null ? (below ? `Below the ${d.goal}% goal by ${Math.round((d.goal - d.rate) * 10) / 10} pts` : `At or above the ${d.goal}% goal`) : ''}</p>
          <p className="mb-0 mt-1 text-[15px] text-muted">{d.fulfilled} of {d.received} requests for a resource connection were fulfilled.</p>
          <Disclosure summary="How this is counted"><p className="m-0"><b className="text-ink">Definition:</b> {d.definition}. <b className="text-ink">Denominator:</b> {d.denominator}. <b className="text-ink">Updated:</b> {d.updated}.</p></Disclosure>
        </section>
        {[['Requests received', d.received], ['Requests fulfilled', d.fulfilled], ['Days included', d.days]].map(([k, v]) =>
          <div key={k} className="rounded-2xl border border-line bg-card p-4 shadow-[0_1px_2px_rgba(16,16,20,.04),0_8px_24px_rgba(16,16,20,.05)]"><p className="m-0 text-xs font-bold uppercase tracking-[.07em] text-muted">{k}</p><p className="mb-0 mt-1 text-[32px] font-extrabold leading-none tnum">{v ?? 'Withheld'}</p></div>)}
      </div></>}
      <Panel id="h-one" title="In one sentence" className="mb-4">
        {sentence ? <>
          <blockquote id="update-text" className="m-0 rounded-r-xl border-l-4 border-accent bg-surface px-5 py-4 text-[19px] leading-relaxed">{sentence}</blockquote>
          <button type="button" onClick={copy} className="noprint mt-3 inline-flex items-center gap-1.5 rounded-full bg-ink px-4 py-2 text-sm font-bold text-card"><Copy size={15} aria-hidden />Copy update</button>
          <p className="mb-0 mt-2 text-[14px] text-muted">Approved by a person at QWELL before it appeared here.</p>
          {!staff && <p role="status" aria-live="polite" className="sr-only">{msg}</p>}
        </> : <p className="m-0 text-lg text-muted">Update pending QWELL approval.</p>}
      </Panel>
      <h2 className="mb-3 mt-8 text-xl font-bold">What this means, and what it doesn't</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-line bg-card p-5"><h3 className="mt-0 text-base font-bold">It means</h3><p className="mb-0">People who asked for help were connected to a resource, such as housing or legal help, by the reporting cutoff.</p></div>
        <div className="rounded-2xl border border-line bg-card p-5"><h3 className="mt-0 text-base font-bold">It doesn't mean</h3><p className="mb-0">That anyone's wellbeing changed, or that requests equal people: one person can ask for more than one thing. Daily figures aren't shown, so a small day can't be worked out from the total.</p></div>
      </div>
    </div>
  )
}
