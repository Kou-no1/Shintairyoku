"""Chromium QA: real DOM, viewport sizes and actual print PDFs. All rosters synthetic."""
from pathlib import Path
import re
import json
from playwright.sync_api import sync_playwright, expect
import fitz

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "qa-artifacts"
OUT.mkdir(exist_ok=True)
sizes = {"a4": (297, 210), "b4": (364, 257), "a3": (420, 297)}
checks = []
failures = []

def check(name, condition, detail=""):
    checks.append({"check": name, "pass": bool(condition), "detail": str(detail)})
    print(("PASS " if condition else "FAIL ") + name + (" | " + str(detail) if detail else ""), flush=True)
    if not condition:
        failures.append(name)

def roster(n):
    return "\n".join(f"{i}\tサンプル児童{i:03d}" for i in range(1, n + 1))

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
    errors = []
    external = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("request", lambda request: external.append(request.url) if request.url.startswith(("http:", "https:")) else None)
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto((ROOT / "index.html").as_uri())
    expect(page.locator(".sheet")).to_have_count(1)
    page.screenshot(path=str(OUT / "desktop-default.png"), full_page=True)
    for width, height in [(320, 700),(375,812),(390,844),(768,1024),(1024,768),(1440,900),(844,390)]:
        page.set_viewport_size({"width": width, "height": height})
        for mode in ["class","station","individual"]:
            page.locator(f'[data-mode="{mode}"]').click()
            geometry = page.evaluate("""() => ({
                documentWidth:document.documentElement.scrollWidth,
                viewport:window.innerWidth,
                small:[...document.querySelectorAll('button.pick,button.print,button.secondary,.jump-link')].filter(b=>b.getClientRects().length&&getComputedStyle(b).visibility!=='hidden').map(b=>({text:b.innerText.trim(),w:b.getBoundingClientRect().width,h:b.getBoundingClientRect().height})).filter(b=>b.w<47.5||b.h<47.5),
                cards:[...document.querySelectorAll('.action-card')].map(b=>({width:b.clientWidth,scroll:b.scrollWidth})),
                previews:[...document.querySelectorAll('.mini-sheet')].map(b=>({height:b.clientHeight,scroll:b.scrollHeight}))
            })""")
            check(f"{width}x{height}/{mode}: no page overflow", geometry["documentWidth"] <= width+1, geometry["documentWidth"])
            check(f"{width}x{height}/{mode}: 48px controls", not geometry["small"], geometry["small"])
            check(f"{width}x{height}/{mode}: cards fit", all(c["scroll"]<=c["width"]+1 for c in geometry["cards"]), geometry["cards"])
            check(f"{width}x{height}/{mode}: previews fit", all(c["scroll"]<=c["height"]+1 for c in geometry["previews"]), geometry["previews"])
            check(f"{width}x{height}/{mode}: selected state", page.locator(f'[data-mode="{mode}"]').get_attribute("aria-pressed")=="true" and page.locator(f'[data-mode="{mode}"] .when-active').is_visible())
        if width in (320,390,768,1440):
            page.screenshot(path=str(OUT / f"screen-{width}.png"), full_page=True)
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.locator('[data-mode="station"]').click()
    page.locator("#station-none").click()
    expect(page.locator("#print-button")).to_be_disabled()
    check("disabled print explains missing selection", "種目を1つ以上" in page.locator("#print-reason").inner_text())
    page.locator('[data-station="run"]').focus()
    page.keyboard.press("Space")
    expect(page.locator("#print-button")).to_be_enabled()
    check("keyboard selects station", page.locator('[data-station="run"]').get_attribute("aria-pressed")=="true")
    page.locator("#file").set_input_files({"name":"roster.csv","mimeType":"text/csv","buffer":"出席番号,氏名\n3,サンプル児童003\n8,サンプル児童008".encode()})
    expect(page.locator("#roster")).to_have_value(re.compile("サンプル児童008"))
    expect(page.locator("#summary")).to_contain_text("2人")
    check("CSV import original student number", "8" in page.locator(".sheet .num").last.inner_text())
    page.locator("#clear").click()
    expect(page.locator("#roster")).to_have_value("")
    page.locator("#undo-clear").click()
    check("clear undo preserves roster", "サンプル児童008" in page.locator("#roster").input_value())
    page.locator('[data-mode="class"]').click()

    cases = []
    for paper in sizes:
        for density in ("standard","compact","large"):
            for count in (30,40,41):
                cases.append((paper,density,"class",count,False))
        cases.extend([(paper,"standard","station",41,False),(paper,"standard","individual",9,False),
                      (paper,"standard","class",41,True),(paper,"standard","individual",5,True)])
    # Mixed corner cases: metadata wrapping, long roster names, footer and memo, mono output.
    for idx,(paper,density,mode,count,stress) in enumerate(cases):
        page.locator(f'[data-mode="{mode}"]').click()
        page.locator(f'[data-paper="{paper}"]').click()
        if mode!="individual":
            page.locator(f'[data-density="{density}"]').click()
        if mode=="station":
            page.locator("#station-none").click()
            page.locator('[data-station="run"]').click()
            page.locator('[data-station="grip"]').click()
        page.locator("#roster").fill(roster(count) if not stress else "\n".join(f"{i}\t{'長'*55}{i:03d}" for i in range(1,count+1)))
        page.locator("#school").fill("サンプル小学校" if not stress else "学校名"*20)
        page.locator("#class-custom").fill("1組" if not stress else "特別支援学級"*3)
        page.locator("#test-date").fill("令和8年5月20日" if not stress else "実施日"*14)
        if mode!="individual":
            page.locator("#average").set_checked(True)
            page.locator("#mirror").set_checked(True)
        page.locator("#memo").set_checked(stress)
        tone = "mono" if stress else "color"
        page.locator(f'[data-tone="{tone}"]').click()
        page.wait_for_timeout(160)
        expect(page.locator("#print-button")).to_be_enabled()
        count_expected = page.locator(".sheet").count()
        key = f"{paper}-{density}-{mode}-{count}" + ("-stress" if stress else "")
        data=page.pdf(prefer_css_page_size=True, print_background=True, display_header_footer=False)
        (OUT / (key+".pdf")).write_bytes(data)
        doc=fitz.open(stream=data, filetype="pdf")
        check(key+": PDF page count", len(doc)==count_expected, f"actual={len(doc)} expected={count_expected}")
        dims=sizes[paper]
        check(key+": landscape dimensions", all(abs(pg.rect.width*25.4/72-dims[0])<1 and abs(pg.rect.height*25.4/72-dims[1])<1 for pg in doc))
        text="\n".join(pg.get_text() for pg in doc)
        check(key+": no UI in print", "まなびたね" not in text and "印刷プレビュー" not in text)
        check(key+": no blank pages", all(pg.get_text().strip() for pg in doc))
        # Text bounding boxes should remain within the intended 8 mm margins (allow rounding).
        safe=True
        for pg in doc:
            margin=7*72/25.4
            for block in pg.get_text("blocks"):
                if block[0]<margin or block[1]<margin or block[2]>pg.rect.width-margin or block[3]>pg.rect.height-margin:
                    safe=False
        check(key+": text inside margins",safe)
        doc.close()
    check("no browser JS errors",not errors,errors)
    check("no external requests with names",not external,external)
    browser.close()

(OUT/"qa-results.json").write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding="utf8")
print(f"{len(checks)-len(failures)}/{len(checks)} checks passed",flush=True)
if failures:
    raise SystemExit("Failed checks: "+", ".join(failures))
