# Report mercati del mattino

Pagina grafica (artifact claude.ai di tipo Data, privato) aggiornata ogni giorno
di borsa verso le 7:30 da un compito programmato di Claude:

1. avvia il workflow **Report mercati** (`market_report.py` → `docs/report/*.json`:
   indici, storico 3 mesi, settori USA, titoli dell'universo, termometro, sistema);
2. cerca le notizie e l'agenda e scrive `notizie.json` e `agenda.json`
   (stesso formato `{"rows": [...], "meta": [...]}`);
3. carica gli 8 file nella pagina e aggiorna le sorgenti.

`index.html` qui e' la copia di riferimento della pagina (la versione attiva sta
nell'artifact). Campi attesi:

- notizie: `ordine, tema, impatto (positivo|negativo|neutro), titolo, perche, fonte, url`
- agenda: `ordine, data (AAAA-MM-GG), quando, evento, perche`

## Versione pubblica

`docs/mercati/index.html` (GitHub Pages, `.../stock_monitor_v0/mercati/`) e' la
stessa pagina, leggibile senza account: la genera `python report/build_public.py`
da `report/index.html` e legge i JSON di `docs/report/`. Notizie e agenda
arrivano ogni mattina dal workflow **Pubblica notizie** (input `notizie` e
`agenda`), avviato dal compito programmato.
