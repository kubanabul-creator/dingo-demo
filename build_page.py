"""Собирает index.html: дизайн отчёта из ../amocrm-report/index.html + вход по паролю.

Данных в странице нет: она загружает data.enc (зашифровано, см. encrypt.py)
и расшифровывает его в браузере паролем, который вводит пользователь.
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "amocrm-report" / "index.html"

html = SRC.read_text(encoding="utf-8")
html = re.sub(r'<meta name="dash-[^>]*>\n', "", html)

HEAD = r'''<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Dingo — отчёт по команде</title>
<style>
  :root {
    --font-anthropic-sans: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    --color-fg: #1a2142; --color-fg-muted: #6b7394; --color-bg: #ffffff; --color-panel: #ffffff; --color-border-line: #e8ebf6;
    --color-ok: #16a34a; --color-warn: #d97706; --color-bad: #e03131;
    --cds-text-secondary: #6b7394; --cds-chart-grid: #edf0f8; --cds-chart-axis: #d5daea; --cds-chart-reference: #a3abc8;
    --cds-surface-popover: #ffffff; --cds-border: #e8ebf6; --cds-shadow-popover: 0 10px 28px rgba(30,45,110,.14);
    --cds-font-size-caption: 12.5px; --cds-font-size-body: 14px; --cds-font-size-title: 22px; --cds-font-weight-medium: 550;
    --cds-gap-sm: 8px; --cds-gap-md: 12px; --cds-gap-lg: 18px; --cds-pad-md: 14px; --cds-pad-lg: 20px; --cds-pad-xl: 28px;
  }
  html, body { margin: 0; background: #f4f6fe; font-family: var(--font-anthropic-sans); font-size: 14px; color: #1a2142; }
  #lock { min-height: 100vh; display: grid; place-items: center; padding: 16px; box-sizing: border-box; }
  #lock form { background: #fff; border-radius: 16px; box-shadow: 0 8px 24px rgba(30,45,110,.08); padding: 28px; width: 100%; max-width: 340px; display: grid; gap: 12px; box-sizing: border-box; }
  #lock h1 { margin: 0; font-size: 20px; }
  #lock p { margin: 0; color: #6b7394; font-size: 13px; }
  #lock input { font: inherit; padding: 10px 12px; border: 1px solid #d5daea; border-radius: 10px; }
  #lock input:focus { outline: 2px solid #3e63f5; border-color: #3e63f5; }
  #lock button { font: inherit; font-weight: 600; padding: 10px; border: 0; border-radius: 10px; background: #3e63f5; color: #fff; cursor: pointer; }
  #lock button:disabled { opacity: .6; }
  #lock .err { color: #e03131; min-height: 1.2em; }
  [hidden] { display: none !important; }
</style>
<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"></script>
<script>
  // Замена движка Claude: те же вызовы dash.*, данные приходят после расшифровки
  window.DATA = {};
  window.dash = (function () {
    const calcs = {}, draws = {};
    const api = {
      loader() {},
      calc(id, o) { calcs[id] = o; },
      draw(id, fn) { if (fn) draws[id] = fn; else api.redraw(id); },
      data(id) {
        if (DATA[id]) return {status: 'ok', data: DATA[id]};
        if (calcs[id]) return {status: 'ok', data: calcs[id].fn(...calcs[id].inputs.map((i) => DATA[i] || []))};
        return {status: 'loading', data: []};
      },
      setLink() {},
      redraw(only) {
        Object.entries(draws).forEach(([id, fn]) => {
          if (only && id !== only) return;
          document.querySelectorAll('[data-draw="' + id + '"]').forEach((el) => fn(el));
        });
      },
    };
    return api;
  })();
</script>
</head>
<body>
<div id="lock">
  <form id="lock-form" autocomplete="on">
    <h1>Отчёт по команде</h1>
    <p>Данные зашифрованы. Введите пароль.</p>
    <input id="pw" type="password" autocomplete="current-password" aria-label="Пароль" required autofocus>
    <button id="pw-go" type="submit">Открыть</button>
    <div class="err" id="pw-err" role="alert"></div>
  </form>
</div>
<div id="dash-root" hidden>
'''

TAIL = r'''
</div>
<script>
  const b64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  async function unlock(pw, file) {
    const r = await fetch((file || 'data.enc') + '?v=' + Date.now(), {cache: 'no-store'});
    if (!r.ok) throw new Error('Файл с данными не найден.');
    const e = await r.json();
    const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(pw), 'PBKDF2', false, ['deriveKey']);
    const key = await crypto.subtle.deriveKey({name: 'PBKDF2', salt: b64(e.salt), iterations: e.iter, hash: 'SHA-256'},
      base, {name: 'AES-GCM', length: 256}, false, ['decrypt']);
    let plain;
    try { plain = await crypto.subtle.decrypt({name: 'AES-GCM', iv: b64(e.iv)}, key, b64(e.ct)); }
    catch (x) { throw new Error('Неверный пароль.'); }
    return JSON.parse(new TextDecoder().decode(plain));
  }
  document.getElementById('lock-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const btn = document.getElementById('pw-go'), err = document.getElementById('pw-err');
    btn.disabled = true; btn.textContent = 'Проверяю…'; err.textContent = '';
    try {
      const pw = document.getElementById('pw').value;
      const d = await unlock(pw);
      const dates = d._dates || []; delete d._dates;
      const latest = d;
      // календарь: архив отчётов по дням (days/ГГГГ-ММ-ДД.enc, тот же пароль)
      window.reportDates = dates;
      window.reportLoad = async (date) => {
        const last = latest.daily && latest.daily.length ? latest.daily[latest.daily.length - 1].date : null;
        const x = date === last ? latest : await unlock(pw, 'days/' + date + '.enc');
        delete x._dates;
        Object.keys(DATA).forEach((k) => delete DATA[k]);
        Object.assign(DATA, x);
      };
      Object.assign(DATA, d);
      document.getElementById('lock').hidden = true;
      document.getElementById('dash-root').hidden = false;
      dash.redraw();
      window.addEventListener('resize', () => dash.redraw());
    } catch (x) {
      err.textContent = x.message || 'Не удалось открыть.';
    } finally { btn.disabled = false; btn.textContent = 'Открыть'; }
  });
</script>
</body>
</html>
'''

(HERE / "index.html").write_text(HEAD + html + TAIL, encoding="utf-8")
print("index.html собран")
