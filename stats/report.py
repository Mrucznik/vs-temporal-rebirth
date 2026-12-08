#!/usr/bin/env python3
"""Configurator stats as one HTML page: stats/report.py [out.html] [--no-open]

Reads D1 tr-stats through wrangler, labels settings with their Polish names from docs/configurator/schema.js and writes a
page that needs nothing else, by default to ~/.cache/temporalrebirth-stats/report.html, then opens it in the browser.
Run it again for fresh numbers. Needs Node (npx) and a wrangler login: `npx wrangler login` once.
"""
import html, json, re, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
ACTIONS = {"file": "Pobrany plik JSON", "command": "Skopiowana komenda", "link": "Skopiowany link"}
LANGS = {"pl": "polski", "en": "angielski", "de": "niemiecki", "ru": "rosyjski"}


def query(sql):
    run = subprocess.run(["npx", "wrangler", "d1", "execute", "tr-stats", "--remote", "--json", "--command", sql],
                         cwd=HERE, capture_output=True, text=True)
    if run.returncode != 0 or "[" not in run.stdout:
        raise SystemExit("wrangler could not read the database (logged in? `cd stats && npx wrangler login`):\n"
                         + (run.stderr or run.stdout).strip()[-1500:])
    return json.loads(run.stdout[run.stdout.index("["):])[0]["results"]


def labels():
    text = (HERE.parent / "docs/configurator/schema.js").read_text()
    # Each field starts with "key"; its label follows before the next field's key.
    found = {}
    for chunk in re.split(r'(?=\{ "key": )', text):
        m, label = re.match(r'\{ "key": "([^"]+)"', chunk), re.search(r'"label": "([^"]+)"', chunk)
        if m and label:
            found[m.group(1)] = label.group(1)
    return found


def esc(v):
    return html.escape(str(v))


def bars(rows, name, total=None, fmt=lambda r: esc(r["k"])):
    """Rows {k, n} as horizontal bars, widest = largest."""
    if not rows:
        return '<p class="empty">Brak danych.</p>'
    top = max(r["n"] for r in rows)
    total = total or sum(r["n"] for r in rows)
    return f'<div class="bars" aria-label="{esc(name)}">' + "".join(
        f'<div class="row"><span class="lab">{fmt(r)}</span><span class="bar"><i style="width:{100 * r["n"] / top:.1f}%"></i></span>'
        f'<span class="num">{r["n"]}</span><span class="pct">{100 * r["n"] / total:.0f}%</span></div>' for r in rows) + "</div>"


def main():
    args = [a for a in sys.argv[1:] if a != "--no-open"]
    out = Path(args[0]) if args else Path.home() / ".cache/temporalrebirth-stats/report.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    print("Reading tr-stats…", file=sys.stderr)
    names = labels()
    total = query("SELECT COUNT(*) n, COUNT(DISTINCT config_hash) c, MIN(day) a, MAX(day) b FROM events")[0]
    week = query("SELECT COUNT(*) n FROM events WHERE day >= date('now','-6 day')")[0]["n"]
    days = query("SELECT day k, COUNT(*) n FROM events WHERE day >= date('now','-29 day') GROUP BY day ORDER BY day")
    actions = query("SELECT action k, COUNT(*) n FROM events GROUP BY action ORDER BY n DESC")
    presets = query("SELECT preset k, COUNT(*) n FROM events GROUP BY preset ORDER BY n DESC")
    nearest = query("SELECT nearest k, COUNT(*) n FROM events WHERE nearest IS NOT NULL GROUP BY nearest ORDER BY n DESC")
    langs = query("SELECT lang k, COUNT(*) n FROM events WHERE lang IS NOT NULL GROUP BY lang ORDER BY n DESC")
    countries = query("SELECT country k, COUNT(*) n FROM events WHERE country IS NOT NULL GROUP BY country ORDER BY n DESC LIMIT 15")
    changed = query("SELECT CASE WHEN n_changed = 0 THEN '0' WHEN n_changed <= 3 THEN '1–3' WHEN n_changed <= 10 THEN '4–10' "
                    "ELSE 'ponad 10' END k, COUNT(*) n FROM events GROUP BY k ORDER BY MIN(n_changed)")
    keys = query("SELECT key k, COUNT(*) n FROM changes GROUP BY key ORDER BY n DESC LIMIT 25")
    values = query("SELECT key, value, COUNT(*) n FROM changes GROUP BY key, value ORDER BY n DESC LIMIT 30")
    configs = query("SELECT preset, n_changed, COUNT(*) n, MIN(id) id FROM events GROUP BY config_hash ORDER BY n DESC LIMIT 10")
    for c in configs:
        c["set"] = query(f"SELECT key, value FROM changes WHERE event_id = {int(c['id'])} ORDER BY key")

    n = total["n"]
    since = f'{total["a"]} – {total["b"]}' if n else "jeszcze nic"
    span = {d["k"]: d["n"] for d in days}
    peak = max(span.values(), default=0)
    from datetime import date, timedelta
    today = date.today()
    cols = "".join(
        f'<div class="col" title="{d}: {span.get(d, 0)}"><i style="height:{(100 * span.get(d, 0) / peak) if peak else 0:.0f}%"></i>'
        f'<span>{d[8:] if i % 5 == 0 or i == 29 else ""}</span></div>'
        for i, d in enumerate((today - timedelta(days=29 - i)).isoformat() for i in range(30)))
    key_label = lambda r: f'{esc(names.get(r["k"], r["k"]))} <small>{esc(r["k"])}</small>'
    value_rows = "".join(
        f'<tr><td>{esc(names.get(v["key"], v["key"]))}<small>{esc(v["key"])}</small></td><td><code>{esc(v["value"])}</code></td>'
        f'<td class="r">{v["n"]}</td></tr>' for v in values) or '<tr><td colspan="3" class="empty">Brak danych.</td></tr>'
    config_rows = "".join(
        f'<tr><td>{esc(c["preset"])}</td><td>{"<br>".join(f"{esc(s["key"])} = <code>{esc(s["value"])}</code>" for s in c["set"]) or "bez zmian"}</td>'
        f'<td class="r">{c["n"]}</td></tr>' for c in configs) or '<tr><td colspan="3" class="empty">Brak danych.</td></tr>'
    stamp = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")
    first_action = max(actions, key=lambda r: r["n"])["k"] if actions else None

    page = f"""<!DOCTYPE html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Statystyki konfiguratora</title>
<meta name="claude:search" content="Podsumowanie statystyk konfiguratora moda Temporal Rebirth: ile konfiguracji pobrano lub skopiowano, z których presetów, w jakim języku i kraju, oraz które ustawienia zmieniano najczęściej. Ciemna tablica z paskami i tabelami.">
<style>
/* VOICE: rzeczowa tablica dla jednego twórcy moda
   IDEA: tablica ogłoszeń w obozie przy wyrwie: ciemne drewno, turkus zębatki
   PICTURE: liczby na górze i słupki dni z ostatnich 30 dni
   COLOUR and TYPE: brąz #15120f, turkus #5fd4c4 jak na stronie moda, bursztyn #e0a54a; Alegreya Sans
   LAYOUT: liczby, dni, potem siatka pasków, na końcu tabele ustawień */
:root{{color-scheme:dark;--bg:#15120f;--card:#1d1814;--line:#43382e;--ink:#eadfcc;--mute:#a8987f;--teal:#5fd4c4;--amber:#e0a54a}}
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 "Alegreya Sans",system-ui,sans-serif;overflow-x:clip}}
.wrap{{max-width:1240px;margin:0 auto;padding:clamp(20px,4vw,48px) max(4vw,16px)}}
h1{{font:700 clamp(30px,4vw,44px)/1.05 "Alegreya SC",Georgia,serif;margin:0 0 6px;text-wrap:balance}}
h2{{font-size:20px;margin:0 0 10px}}
.sub{{color:var(--mute);margin:0 0 24px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:20px}}
.kpi{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px 16px}}
.kpi b{{display:block;font-size:clamp(28px,4vw,40px);line-height:1.1;color:var(--teal)}}.kpi b.word{{font-size:22px;padding:8px 0 6px}}
.kpi span{{color:var(--mute);font-size:14px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px 18px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:14px;margin:14px 0}}
.days{{display:flex;align-items:flex-end;gap:3px;height:140px;padding-bottom:20px}}
.col{{flex:1;height:100%;display:flex;flex-direction:column;justify-content:flex-end;position:relative}}
.col i{{display:block;background:var(--teal);border-radius:2px 2px 0 0;min-height:1px;opacity:.85}}
.col span{{position:absolute;bottom:-20px;left:50%;transform:translateX(-50%);font-size:13px;color:var(--mute)}}
.row{{display:grid;grid-template-columns:minmax(0,1fr) 3em 3em;gap:2px 8px;align-items:center;margin:8px 0}}
.row .bar{{grid-column:1/-1;order:5}}
.lab{{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.lab small,td small{{display:block;color:var(--mute);font-size:13px;overflow:hidden;text-overflow:ellipsis}}
.bar{{height:12px;background:#2a231d;border-radius:3px;overflow:hidden}}.bar i{{display:block;height:100%;background:var(--amber)}}
.num,.pct,.r{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}.pct{{color:var(--mute)}}
.wide .row{{grid-template-columns:minmax(0,18em) minmax(0,1fr) 3em 3em;margin:5px 0}}.wide .row .bar{{grid-column:auto;order:0}}
table{{width:100%;border-collapse:collapse}}th,td{{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}}
th{{color:var(--mute);font-weight:500;font-size:14px}}code{{color:var(--teal);overflow-wrap:anywhere}}
.empty{{color:var(--mute);font-style:italic}}
.note{{color:var(--mute);font-size:14px;margin-top:20px}}
@media(max-width:600px){{.wide .row{{grid-template-columns:minmax(0,1fr) 2.5em 2.5em}}.wide .row .bar{{grid-column:1/-1;order:5}}}}
</style></head><body><div class="wrap">
<h1>Statystyki konfiguratora</h1>
<p class="sub">Temporal Rebirth · dane z {esc(since)} · stan na {esc(stamp)}</p>
<div class="kpis">
<div class="kpi"><b>{n}</b><span>zabrań konfiguracji łącznie</span></div>
<div class="kpi"><b>{week}</b><span>w ostatnich 7 dniach</span></div>
<div class="kpi"><b>{total["c"]}</b><span>różnych konfiguracji</span></div>
<div class="kpi"><b class="word">{esc(ACTIONS.get(first_action, "–")) if first_action else "–"}</b><span>najczęstszy sposób</span></div>
</div>
<div class="card"><h2>Ostatnie 30 dni</h2><div class="days">{cols}</div></div>
<div class="grid">
<div class="card"><h2>Jak zabierano konfigurację</h2>{bars(actions, "akcje", fmt=lambda r: esc(ACTIONS.get(r["k"], r["k"])))}</div>
<div class="card"><h2>Preset, od którego zaczęto</h2>{bars(presets, "presety")}</div>
<div class="card"><h2>Najbliższy preset wyniku</h2>{bars(nearest, "najbliższy")}</div>
<div class="card"><h2>Ile ustawień zmieniono</h2>{bars(changed, "zmiany")}</div>
<div class="card"><h2>Język konfiguratora</h2>{bars(langs, "języki", fmt=lambda r: esc(LANGS.get(r["k"], r["k"])))}</div>
<div class="card"><h2>Kraj</h2>{bars(countries, "kraje")}</div>
</div>
<div class="card wide"><h2>Najczęściej zmieniane ustawienia</h2>{bars(keys, "ustawienia", total=n or 1, fmt=key_label)}
<p class="note">Procent liczony od wszystkich zabrań.</p></div>
<div class="grid">
<div class="card"><h2>Najczęstsze wartości</h2><table><thead><tr><th>Ustawienie</th><th>Wartość</th><th class="r">Ile</th></tr></thead><tbody>{value_rows}</tbody></table></div>
<div class="card"><h2>Najczęstsze całe konfiguracje</h2><table><thead><tr><th>Preset</th><th>Zmiany</th><th class="r">Ile</th></tr></thead><tbody>{config_rows}</tbody></table></div>
</div>
<p class="note">Liczy się każde pobranie pliku, skopiowanie komendy lub linku w konfiguratorze na mrucznik.github.io. Ta sama konfiguracja z tego samego adresu liczy się raz dziennie dla każdej akcji: pobranie pliku i skopiowanie komendy to dwa wpisy. Tekst wpisany przez użytkownika (wiadomości, nazwy grup) przychodzi jako <code>*</code>.</p>
</div></body></html>
"""
    out.write_text(page)
    print(f"{out}: {n} events")
    if "--no-open" not in sys.argv:
        subprocess.Popen(["xdg-open", str(out)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
