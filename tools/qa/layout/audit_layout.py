"""Loads every page for every role at several screen widths; reports horizontal overflow and its causes, and saves
screenshots. usage: audit_layout.py [--shots] [--only learner,public] [--widths 360,1280]"""
import argparse
import json
import os

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "http://127.0.0.1:8080"
ap = argparse.ArgumentParser()
ap.add_argument("--shots", action="store_true")
ap.add_argument("--only", default="")
ap.add_argument("--widths", default="360,768,1024,1280,1920")
ap.add_argument("--pages", default="")
ap.add_argument("--lang", default="en")
a = ap.parse_args()
data = json.load(open(os.path.join(HERE, "audit_users.json")))
U = data["users"]
lid = U["learner"]["user"]["id"]
PAGES = {
    "public": ["/", "/login", "/register", "/pricing", "/verify", "/privacy"],
    "learner": ["/dashboard", f"/report/{data['session_id']}", "/settings", "/settings/security", "/settings/privacy",
                "/settings/data", "/goal", "/speaking-room"],
    "teacher": ["/portal", "/settings", "/settings/notifications"],
    "recruiter": ["/portal", "/settings/organisation", f"/recruiter/candidate/{lid}"],
    "admin": ["/admin", "/settings"],
}
only = [x for x in a.only.split(",") if x]
widths = [int(w) for w in a.widths.split(",")]
shots = os.path.join(HERE, "shots")
os.makedirs(shots, exist_ok=True)

FIND = """() => {
  const W = window.innerWidth, out = [];
  const docW = document.documentElement.scrollWidth;
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.right <= W + 1) continue;
    let p = el.parentElement, clipped = false;
    while (p && p !== document.body) {
      const s = getComputedStyle(p);
      if (/(auto|scroll|hidden|clip)/.test(s.overflowX)) { clipped = true; break; }
      p = p.parentElement;
    }
    if (clipped || getComputedStyle(el).position === 'fixed') continue;
    out.push({tag: el.tagName.toLowerCase(), cls: (el.className && el.className.baseVal === undefined ? el.className : '').toString().slice(0, 90),
              right: Math.round(r.right), text: (el.innerText || '').slice(0, 40)});
    if (out.length > 6) break;
  }
  return {docW, W, out};
}"""

problems = 0
with sync_playwright() as p:
    browser = p.chromium.launch()
    for role, pages in PAGES.items():
        if only and role not in only:
            continue
        for w in widths:
            ctx = browser.new_context(viewport={"width": w, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)[:160]))
            page.goto(BASE + "/login")
            page.evaluate("(l) => localStorage.setItem('linguify.lang', l)", a.lang)
            if role != "public":
                page.evaluate("([t, u]) => { localStorage.setItem('token', t); localStorage.setItem('user', JSON.stringify(u));  }",
                              [U[role]["token"], U[role]["user"]])
            for path in pages:
                if a.pages and path not in a.pages.split(","):
                    continue
                page.goto(BASE + path, wait_until="networkidle")
                page.wait_for_timeout(700)
                res = page.evaluate(FIND)
                bad = res["docW"] > res["W"] + 1
                flag = "OVERFLOW" if bad else "ok"
                if bad or errors:
                    problems += 1
                print(f"{role:9} {w:5} {path:42} {flag:8} doc={res['docW']}" + (f"  errors={errors}" if errors else ""))
                if bad:
                    for o in res["out"][:5]:
                        print(f"            -> {o['tag']}.{o['cls'][:80]} right={o['right']} '{o['text']}'")
                errors.clear()
                if a.shots:
                    name = f"{role}_{w}_{path.strip('/').replace('/', '_')[:40] or 'home'}.png"
                    page.screenshot(path=os.path.join(shots, name), full_page=True)
            ctx.close()
    browser.close()
print(f"\n{problems} page views with overflow or script errors")
