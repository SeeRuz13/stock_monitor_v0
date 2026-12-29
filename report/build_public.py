"""
Costruisce la versione pubblica del report (GitHub Pages, docs/mercati/index.html)
partendo dalla stessa pagina dell'artifact (report/index.html).

La pagina dell'artifact usa `dash` e `d3` forniti da Claude; qui un piccolo
sostituto di `dash` legge i JSON da docs/report/ e d3 arriva da jsDelivr.
Rilanciare dopo ogni modifica a report/index.html:  python report/build_public.py
"""

import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(HERE, "index.html")
OUT = os.path.join(ROOT, "docs", "mercati", "index.html")

DATASETS = ["mercati", "storico", "settori", "titoli", "termometro", "sistema", "notizie", "agenda"]

HEAD = """<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mercati del mattino</title>
<style>
:root {
  --color-fg: #1f1e1c; --color-fg-muted: #6b6862; --color-bg: #ffffff; --color-panel: #f6f4ef;
  --color-border-line: #e3dfd6; --color-ok: #2e7d4f; --color-warn: #c98a00; --color-bad: #c0392b;
  --cds-chart-grid: #ece9e2; --cds-chart-muted: #a9a59c; --cds-chart-axis: #b7b2a8; --cds-chart-reference: #c9c4ba;
  --cds-text-secondary: #6b6862; --cds-surface-popover: #ffffff; --cds-border: #d6d1c6;
  --cds-shadow-popover: 0 4px 16px rgba(0,0,0,.12); --cds-radius: 8px;
  --cds-pad-xs: 3px; --cds-pad-sm: 6px; --cds-pad-md: 10px; --cds-pad-lg: 16px; --cds-pad-xl: 24px;
  --cds-gap-xs: 4px; --cds-gap-sm: 8px; --cds-gap-md: 12px; --cds-gap-lg: 20px; --cds-gap-xl: 28px;
  --cds-font-size-caption: 12px; --cds-font-size-body: 15px; --cds-font-size-heading: 18px; --cds-font-size-title: 26px;
  --cds-font-weight-medium: 600; --cds-dur-slow: .4s; --cds-ease-out: cubic-bezier(.2,.8,.2,1);
  --font-anthropic-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --font-anthropic-serif: Georgia, serif;
}
@media (prefers-color-scheme: dark) {
  :root {
    --color-fg: #ecebe8; --color-fg-muted: #a5a29b; --color-bg: #1b1a18; --color-panel: #262522;
    --color-border-line: #3a3833; --color-ok: #4cb27a; --color-warn: #e0a83a; --color-bad: #e06a5c;
    --cds-chart-grid: #34322e; --cds-chart-muted: #77736b; --cds-chart-axis: #5d5a53; --cds-chart-reference: #55524b;
    --cds-text-secondary: #a5a29b; --cds-surface-popover: #2c2b28; --cds-border: #45433d;
  }
}
html, body { margin: 0; background: var(--color-bg); color: var(--color-fg); }
#dash-root { max-width: 1100px; margin: 0 auto; padding: 16px; }
.dash-skeleton { color: transparent !important; }
</style>
<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
<script>
// Sostituto minimo di `dash` (quello vero lo fornisce Claude nell'artifact).
(function () {
  const ids = %(ids)s;
  const store = {};
  const draws = {};
  ids.forEach((id) => (store[id] = { status: "loading", data: [] }));
  const run = (name) => document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => {
    try { draws[name](el); } catch (e) { console.error("draw " + name, e); }
  });
  const runAll = () => Object.keys(draws).forEach(run);
  window.dash = {
    colors: ["#4e79a7", "#f28e2b", "#59a14f", "#e15759"],
    data: (id) => store[id] || { status: "missing", data: [] },
    onData: (fn) => fn(),
    draw: (name, fn) => { if (fn) draws[name] = fn; else run(name); },
    params: () => ({}), setParams() {}, resetParams() {}, setLink() {}, refresh() {},
  };
  const v = Date.now();
  Promise.all(ids.map((id) =>
    fetch("../report/" + id + ".json?v=" + v).then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then((j) => { store[id] = { status: "ok", data: j.rows || [] }; })
      .catch(() => { store[id] = { status: "error", data: [] }; })
  )).then(() => (document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", runAll) : runAll()));
  let w = window.innerWidth;
  window.addEventListener("resize", () => { if (Math.abs(window.innerWidth - w) > 40) { w = window.innerWidth; runAll(); } });
})();
</script>
</head>
<body>
<div id="dash-root">
"""

FOOT = """
<p style="font-size:12px;color:var(--color-fg-muted);margin-top:24px">Pagina pubblica, aggiornata ogni mattina di borsa. Solo informazione: niente consigli di investimento.</p>
</div>
</body>
</html>
"""


def main():
    with open(SRC, encoding="utf-8") as f:
        page = f.read()
    # le meta del tipo Data non servono fuori da Claude
    page = "\n".join(l for l in page.splitlines() if not l.startswith('<meta name="dash-'))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(HEAD % {"ids": str(DATASETS).replace("'", '"')} + page + FOOT)
    print("Scritto", OUT)


if __name__ == "__main__":
    main()
