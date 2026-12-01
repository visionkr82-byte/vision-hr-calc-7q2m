import json, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path('/workspace')
HTML = (ROOT / 'work/hr-calc/index.html').as_uri()
OUT = ROOT / 'reports/2026-12-01-hr-calc'

def snap(page):
    return page.evaluate("""() => {
      const t = id => (document.getElementById(id)||{}).textContent || '';
      return {
        net: t('sNet'), formula: t('sFormula'), weekdays: t('rWeekdays'), absent: t('rAbsent'),
        days: t('rDays'), base: t('rBase'), late: t('rLate'), act: t('rAct'),
        inc: t('rInc'), gross: t('rGross'), tax: t('rTax'),
        feeHint: t('incSumHint'), period: t('periodHint'),
        errs: window.__errs || []
      };
    }""")

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1280, 'height': 900}, locale='ko-KR')
    page = ctx.new_page()
    errs = []
    page.on('console', lambda m: errs.append(m.type + ': ' + m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(HTML)
    page.wait_for_timeout(400)
    print('초기 ', json.dumps(snap(page), ensure_ascii=False))
    print('errors:', errs)

    # 케이스 1: 기본 (2026-11-01~11-20, 지연2 조기1 미활동1, 수수료 0)
    page.fill('#sStart', '2026-11-01'); page.fill('#sEnd', '2026-11-20')
    page.fill('#sLate', '2'); page.fill('#sEarly', '1'); page.fill('#sAbsent', '1')
    page.wait_for_timeout(150)
    print('케이스1', json.dumps(snap(page), ensure_ascii=False))

    # 케이스 2: 수수료 합산 264만 3건 + 198만 1건 + 기타 500,000
    page.fill('#iCnt264', '3'); page.fill('#iCnt198', '1')
    page.fill('#iEtc', '500000'); page.dispatch_event('#iEtc', 'input')
    page.wait_for_timeout(200)
    print('케이스2', json.dumps(snap(page), ensure_ascii=False))

    # 케이스 3: + 버튼 스테퍼 동작
    page.click('button[data-step="iCnt264:1"]')
    page.wait_for_timeout(150)
    print('케이스3 (+1건)', json.dumps(snap(page), ensure_ascii=False), 'iCnt264=', page.input_value('#iCnt264'))

    # 케이스 4: 월요일 시작 (2026-12-07 월 ~ 12-11)
    page.fill('#iCnt264', '0'); page.fill('#iCnt198', '0'); page.fill('#iEtc', '0')
    page.fill('#sStart', '2026-12-07'); page.fill('#sEnd', '2026-12-11')
    page.fill('#sLate', '0'); page.fill('#sEarly', '0'); page.fill('#sAbsent', '0')
    page.wait_for_timeout(200)
    print('케이스4', json.dumps(snap(page), ensure_ascii=False))

    # 케이스 5: 미활동 4일 (11/2~11/20)
    page.fill('#sStart', '2026-11-02'); page.fill('#sEnd', '2026-11-20')
    page.fill('#sAbsent', '4')
    page.wait_for_timeout(150)
    print('케이스5', json.dumps(snap(page), ensure_ascii=False))

    # 케이스 6: 0원 미만 방어 (미활동 15일)
    page.fill('#sAbsent', '15'); page.fill('#iEtc', '0')
    page.wait_for_timeout(150)
    print('케이스6', json.dumps(snap(page), ensure_ascii=False))

    # 저장 내역 확인
    page.fill('#sAbsent', '1'); page.fill('#iCnt264', '3'); page.fill('#iCnt198', '1'); page.fill('#iEtc', '500000')
    page.wait_for_timeout(200)
    page.click('#sSave')
    page.wait_for_timeout(300)
    print('내역:', page.inner_text('#hList'))

    # 복사 텍스트 가져오기 (clipboard 대신 summary 재현)
    summary = page.evaluate("() => { const el = document.querySelector('#hList .h-main'); return el ? el.textContent : ''; }")
    print('내역 첫줄:', summary)

    # 탭2 확인
    page.click('#tabbtn-penalty')
    page.wait_for_timeout(300)
    print('탭2:', page.evaluate("""() => {
      const t = id => (document.getElementById(id)||{}).textContent || '';
      return {final: t('pFinal'), formula: t('pFormula'), payType: t('pRealInc'), hint: t('incHint'),
              seg: [...document.querySelectorAll('[data-pay]')].map(b=>b.textContent).join('/')};
    }"""))

    # 데스크톱 스크린샷 (탭1)
    page.click('#tabbtn-salary')
    page.wait_for_timeout(300)
    page.evaluate("window.scrollTo(0,0)")
    page.screenshot(path=str(OUT / '21-PC-중도종료정산.png'), full_page=True)

    # 모바일 스크린샷
    m = b.new_context(viewport={'width': 390, 'height': 844}, locale='ko-KR', device_scale_factor=2)
    mp = m.new_page()
    mp.on('pageerror', lambda e: errs.append('mobile pageerror: ' + str(e)))
    mp.goto(HTML)
    mp.wait_for_timeout(400)
    mp.fill('#sStart', '2026-11-01'); mp.fill('#sEnd', '2026-11-20')
    mp.fill('#sLate', '2'); mp.fill('#sEarly', '1'); mp.fill('#sAbsent', '1')
    mp.fill('#iCnt264', '3'); mp.fill('#iCnt198', '1'); mp.fill('#iEtc', '500000')
    mp.dispatch_event('#iEtc', 'input')
    mp.wait_for_timeout(300)
    print('모바일:', json.dumps(snap(mp), ensure_ascii=False))
    mp.screenshot(path=str(OUT / '22-모바일-중도종료정산.png'), full_page=True)
    for w in (360, 390):
        mp.set_viewport_size({'width': w, 'height': 800})
        mp.wait_for_timeout(200)
        print(w, 'px scrollWidth/vw:', mp.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))
    print('errors final:', errs)
    b.close()
