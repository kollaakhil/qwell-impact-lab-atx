// Runs only with ?audit=contrast (used by `python -m impact audit` through headless Chrome).
// For every visible text element in the page, composite its background layers over a light-case backdrop colour
// and compute the WCAG ratio of its text colour. Writes the worst case into <pre id="contrast-audit">.
type RGBA = [number, number, number, number]
const parse = (c: string): RGBA | null => {
  const m = c.match(/[\d.]+/g)
  if (!m || m.length < 3) return null
  return [+m[0], +m[1], +m[2], m.length > 3 ? +m[3] : 1]
}
const lum = (c: number[]) => {
  const f = (x: number) => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4 }
  return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])
}
const over = (top: RGBA, bot: number[]) => [0, 1, 2].map(i => top[i] * top[3] + bot[i] * (1 - top[3]))
const ratio = (a: number[], b: number[]) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05) }

export function runContrastAudit() {
  const dark = document.documentElement.getAttribute('data-theme') === 'dark'
  // Brightest point of the decorative backdrop in each theme (worst case for dark text, see index.css).
  const base = dark ? [92, 72, 60] : [232, 196, 160]
  let worst = 99, where = '', n = 0
  document.querySelectorAll<HTMLElement>('#main *').forEach(e => {
    if (e.closest('svg,.recharts-wrapper,.sr-only')) return
    if (![...e.childNodes].some(c => c.nodeType === 3 && c.textContent!.trim())) return
    const cs = getComputedStyle(e)
    if (cs.display === 'none' || cs.visibility === 'hidden') return
    const chain: RGBA[] = []
    for (let x: HTMLElement | null = e; x && x !== document.documentElement; x = x.parentElement) {
      const c = parse(getComputedStyle(x).backgroundColor)
      if (c && c[3] > 0) chain.push(c)
    }
    let bg = base
    for (const c of chain.reverse()) bg = over(c, bg)
    const fg = parse(cs.color)!
    const r = ratio(fg[3] < 1 ? over(fg, bg) : fg, bg)
    n++
    if (r < worst) { worst = r; where = e.textContent!.trim().slice(0, 60) }
  })
  const pre = document.createElement('pre')
  pre.id = 'contrast-audit'
  pre.hidden = true
  pre.textContent = JSON.stringify({ n, worst: Math.round(worst * 100) / 100, where })
  document.body.appendChild(pre)
}
