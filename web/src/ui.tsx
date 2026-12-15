import { useEffect, useRef, useState, type ReactNode } from 'react'
import { ArrowDownRight, ArrowUpRight, Check, AlertTriangle, X, Moon, Sun, Minus } from 'lucide-react'

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ')

/** Bento panel: neutral card on the page surface. */
export function Panel({ title, children, className, action, id }: { title?: ReactNode; children: ReactNode; className?: string; action?: ReactNode; id?: string }) {
  return (
    <section aria-labelledby={id} className={cx('rounded-2xl border border-line bg-card p-5 shadow-[0_1px_2px_rgba(16,16,20,.04),0_6px_24px_rgba(16,16,20,.04)] min-w-0', className)}>
      {title && <div className="mb-3 flex items-start justify-between gap-3"><h2 id={id} className="text-[17px] font-bold tracking-tight">{title}</h2>{action}</div>}
      {children}
    </section>
  )
}

const reduced = () => typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** Counts up to the value once on mount; shows the final value at once under reduced motion. */
export function NumberTicker({ value, decimals = 0, prefix = '', suffix = '' }: { value: number; decimals?: number; prefix?: string; suffix?: string }) {
  const [v, setV] = useState(reduced() ? value : 0)
  const raf = useRef(0)
  useEffect(() => {
    if (reduced()) { setV(value); return }
    const t0 = performance.now(), d = 700
    const step = (t: number) => { const k = Math.min(1, (t - t0) / d); setV(value * (1 - Math.pow(1 - k, 3))); if (k < 1) raf.current = requestAnimationFrame(step) }
    raf.current = requestAnimationFrame(step)
    return () => cancelAnimationFrame(raf.current)
  }, [value])
  const fmt = v.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })
  return <span className="tnum" aria-label={`${prefix}${value.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}${suffix}`}><span aria-hidden="true">{prefix}{fmt}{suffix}</span></span>
}

/** Change chip: arrow icon + words + a status dot that says whether the move is good. */
export function Delta({ now, prev, unit, goodWhen, vs = 'vs last week' }: { now: number; prev: number | null; unit: string; goodWhen: 'up' | 'down'; vs?: string }) {
  if (prev == null) return null
  const d = Math.round((now - prev) * 10) / 10
  if (d === 0) return <span className="inline-flex items-center gap-1 rounded-full bg-surface px-2.5 py-0.5 text-[13px] font-semibold"><Minus size={14} aria-hidden /> No change {vs}</span>
  const up = d > 0, good = (up && goodWhen === 'up') || (!up && goodWhen === 'down')
  const amt = unit === '$' ? `$${Math.abs(d).toLocaleString('en-US')}` : unit === 'pts' ? `${Math.abs(d)} pts` : Math.abs(d).toLocaleString('en-US')
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-surface px-2.5 py-0.5 text-[13px] font-semibold tnum">
      <span className={cx('h-2 w-2 rounded-full', good ? 'bg-good' : 'bg-critical')} aria-hidden />
      {up ? <ArrowUpRight size={14} aria-hidden /> : <ArrowDownRight size={14} aria-hidden />}
      {up ? 'Up' : 'Down'} {amt} {vs}
    </span>
  )
}

export const STATUS: Record<string, { label: string; icon: ReactNode; dot: string }> = {
  on_track: { label: 'On track', icon: <Check size={12} strokeWidth={3.5} />, dot: 'bg-good text-white' },
  at_risk: { label: 'At risk', icon: <AlertTriangle size={11} strokeWidth={3} />, dot: 'bg-warning text-[#191919]' },
  off_track: { label: 'Off track', icon: <X size={12} strokeWidth={3.5} />, dot: 'bg-critical text-white' },
}

export function StatusBadge({ s }: { s: string }) {
  const m = STATUS[s]
  return <span className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full bg-surface py-0.5 pl-1 pr-2.5 text-[13px] font-bold">
    <span className={cx('grid h-[18px] w-[18px] place-items-center rounded-full', m.dot)} aria-hidden>{m.icon}</span>{m.label}</span>
}

/** 0..max bar with a labelled goal tick. */
export function GoalBar({ value, target, max, warn, label, tick }: { value: number; target: number; max: number; warn: boolean; label: string; tick: string }) {
  const w = Math.max(0, Math.min(100, (100 * value) / max)), t = Math.max(0, Math.min(100, (100 * target) / max))
  return (
    <div role="img" aria-label={label} className="pb-5 pt-2">
      <div className="relative h-2.5 rounded-full bg-surface">
        <div className={cx('h-full rounded-full transition-[width] duration-700', warn ? 'bg-accent' : 'bg-ink')} style={{ width: `${w}%` }} />
        <div className="absolute -top-1.5 -bottom-1.5 w-[3px] rounded bg-ink" style={{ left: `calc(${t}% - 1px)` }} />
        <div className="absolute top-4 -translate-x-1/2 whitespace-nowrap text-xs font-bold" style={{ left: `${t}%` }} aria-hidden>{tick}</div>
      </div>
    </div>
  )
}

export function ThemeToggle() {
  const cur = () => document.documentElement.getAttribute('data-theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
  const [t, setT] = useState(cur)
  const flip = () => { const n = t === 'dark' ? 'light' : 'dark'; document.documentElement.setAttribute('data-theme', n); try { localStorage.setItem('qwell-theme', n) } catch { /* private mode */ } setT(n) }
  return <button type="button" onClick={flip} aria-pressed={t === 'dark'} className="inline-flex items-center gap-1.5 rounded-full border border-line bg-card px-3 py-1.5 text-[13px] font-bold hover:border-ink">
    {t === 'dark' ? <Sun size={14} aria-hidden /> : <Moon size={14} aria-hidden />}{t === 'dark' ? 'Light' : 'Dark'} mode</button>
}

export function Disclosure({ summary, children }: { summary: string; children: ReactNode }) {
  return <details className="group mt-3 text-sm text-muted"><summary className="cursor-pointer font-semibold text-ink">{summary}</summary><div className="mt-2">{children}</div></details>
}
