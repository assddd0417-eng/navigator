// Navigator 로컬 시연 녹화 (Playwright Chromium, 화면 표시 모드)
// 사용: node record.mjs [--out 파일.mp4]   (서비스가 BASE 에 떠 있어야 함)
// 비밀번호를 쓰지 않는다: 로컬 담당자 화면은 역할을 골라 들어간다.
import { chromium } from 'playwright'
import ffmpegPath from 'ffmpeg-static'
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

// 녹화용 서버는 메일을 보내지 않게 MAILER=mock 으로 따로 띄운다 (README 참고)
const BASE = process.env.BASE ?? 'http://127.0.0.1:8012'
const COMPANY = { search: '한빛', bizno: '999-81-00015' }       // (가상)한빛전자통신
const ANN_OK = '전술통신 부품국산화 개발지원'                    // 자격요건 검토: 신청 가능 (첫 카드, 기본 펼침)
const ANN = '방산 중소기업 컨설팅 지원사업'                       // 자격요건 검토: 확인 필요
const CONCERN = '수출 지원사업 신청 가능 여부와 준비 과제 상담'
const EDIT = ' 다음 상담에서 품질보증체계 준비 일정을 함께 점검하기로 함.'
const argOut = process.argv.indexOf('--out')
const OUT = argOut > 0 ? process.argv[argOut + 1] : path.join(os.homedir(), 'Movies', 'Navigator_로컬시연_v3.mp4')
const WORK = path.join(path.dirname(new URL(import.meta.url).pathname), 'out')
const W = 1920, H = 1080

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const rand = (a, b) => a + Math.random() * (b - a)
const log = (...a) => console.log(new Date().toISOString().slice(11, 19), ...a)

// 윈도우 기본 화살표 포인터. 실제 마우스 이벤트를 따라 움직이고, 누를 때만 살짝 작아진다
const CURSOR = () => {
  const mount = () => {
    if (document.getElementById('__demo_cursor')) return
    const d = document.createElement('div')
    d.id = '__demo_cursor'
    d.innerHTML = '<svg width="14" height="22" viewBox="0 0 14 22" xmlns="http://www.w3.org/2000/svg">'
      + '<path d="M1 1 V18.2 L5.1 14.3 L7.7 20.4 L10.3 19.3 L7.8 13.4 L13.2 13.4 Z" fill="#fff" stroke="#000" stroke-width="1" stroke-linejoin="round"/></svg>'
    const s = d.style
    s.position = 'fixed'; s.left = '0'; s.top = '0'; s.zIndex = '2147483647'; s.pointerEvents = 'none'
    s.transformOrigin = '1px 1px'; s.transition = 'scale 70ms ease-out'; s.willChange = 'transform'
    const p = JSON.parse(sessionStorage.getItem('__demo_cursor') || '[960,540]')
    s.transform = `translate(${p[0] - 1}px, ${p[1] - 1}px)`
    document.documentElement.appendChild(d)
  }
  const at = (e) => {
    mount()
    document.getElementById('__demo_cursor').style.transform = `translate(${e.clientX - 1}px, ${e.clientY - 1}px)`
    sessionStorage.setItem('__demo_cursor', JSON.stringify([e.clientX, e.clientY]))
  }
  const press = (v) => { mount(); document.getElementById('__demo_cursor').style.scale = v }
  addEventListener('mousemove', at, true)
  addEventListener('mousedown', () => press('0.88'), true)
  addEventListener('mouseup', () => press('1'), true)
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', mount)
  else mount()
}

class Human {
  constructor(page) { this.page = page; this.x = W / 2; this.y = H / 2 }

  // 약간 휜 곡선, 출발은 빠르고 도착은 느리게, 0.4~0.9초
  async moveTo(x, y) {
    const { x: x0, y: y0 } = this
    const dist = Math.hypot(x - x0, y - y0)
    if (dist < 2) return
    const dur = rand(400, 900)
    const bend = rand(-0.18, 0.18) * dist
    const cx = (x0 + x) / 2 - ((y - y0) / dist) * bend
    const cy = (y0 + y) / 2 + ((x - x0) / dist) * bend
    const n = Math.max(12, Math.round(dur / 16))
    const t0 = Date.now()
    for (let i = 1; i <= n; i++) {
      const t = 1 - Math.pow(1 - i / n, 3)
      const px = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x
      const py = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y
      await this.page.mouse.move(px, py)
      const wait = t0 + (dur * i) / n - Date.now()
      if (wait > 0) await sleep(wait)
    }
    this.x = x; this.y = y
  }

  async point(loc) {
    await loc.waitFor({ state: 'visible', timeout: 120_000 })
    await this.reveal(loc)
    const b = await loc.boundingBox()
    return { x: b.x + b.width * rand(0.35, 0.65), y: b.y + b.height * rand(0.35, 0.65) }
  }

  async hover(loc) { const p = await this.point(loc); await this.moveTo(p.x, p.y) }

  async click(loc) {
    await this.hover(loc)
    await sleep(rand(300, 600))
    // 머무는 동안 화면이 움직였으면 (저장 후 다시 그려짐 등) 다시 맞춘다
    for (let i = 0; i < 3; i++) {
      const b = await loc.boundingBox()
      if (b && this.x >= b.x + 2 && this.x <= b.x + b.width - 2 && this.y >= b.y + 2 && this.y <= b.y + b.height - 2) break
      await this.hover(loc)
      await sleep(rand(200, 350))
    }
    // 처리 중이라 버튼이 잠겨 있으면 풀릴 때까지 기다렸다 누른다
    for (let i = 0; i < 300 && !(await loc.isEnabled().catch(() => true)); i++) await sleep(200)
    await this.page.mouse.down()
    await sleep(rand(60, 120))
    await this.page.mouse.up()
  }

  // 한 글자씩 실제 키 입력, 60~180ms 불규칙, 단어 사이 가끔 더 쉼
  async type(text) {
    for (const ch of text) {
      await this.page.keyboard.type(ch)
      await sleep(rand(60, 180))
      if (ch === ' ' && Math.random() < 0.35) await sleep(rand(150, 450))
    }
  }

  // 마우스 휠로 조금씩. 한 번에 몰아 내리지 않는다
  async scroll(px) {
    const dir = Math.sign(px)
    let left = Math.abs(px)
    while (left > 0) {
      const step = Math.min(left, Math.round(rand(70, 120)))
      await this.page.mouse.wheel(0, dir * step)
      left -= step
      await sleep(rand(110, 190))
      if (Math.random() < 0.08) await sleep(rand(400, 900))
    }
    await sleep(rand(300, 500))
  }

  // 요소가 화면 안쪽에 들어올 때까지 휠로 천천히
  async reveal(loc, top = 140, bottom = H - 160) {
    for (let i = 0; i < 80; i++) {
      const b = await loc.boundingBox()
      if (!b) return
      if (b.y >= top && b.y + Math.min(b.height, bottom - top) <= bottom) return
      const delta = b.y < top ? b.y - top : Math.min(b.y - top, b.y + b.height - bottom)
      const atBottom = await this.page.evaluate(() => innerHeight + scrollY >= document.documentElement.scrollHeight - 2)
      if (delta > 0 && atBottom) return
      await this.page.mouse.wheel(0, Math.sign(delta) * Math.min(Math.abs(delta), Math.round(rand(70, 120))))
      await sleep(rand(110, 190))
    }
  }

  // 화면 아래로 읽어 내려가기: 한 화면씩 쉬어 가며
  async read(px, pause = [1200, 2000]) {
    let left = px
    while (left > 0) {
      const chunk = Math.min(left, Math.round(rand(260, 420)))
      await this.scroll(chunk)
      left -= chunk
      await sleep(rand(...pause))
    }
  }

  async toTop() {
    const y = await this.page.evaluate(() => scrollY)
    if (y > 0) await this.scroll(-y)
  }

  async wiggle() { await this.moveTo(this.x + rand(-160, 160), Math.min(H - 80, Math.max(160, this.y + rand(-120, 120)))) }
}

async function main() {
  if (fs.existsSync(OUT) && !process.argv.includes('--overwrite')) throw new Error(`이미 있는 파일: ${OUT} (덮어쓰려면 --overwrite)`)
  fs.mkdirSync(WORK, { recursive: true })
  process.env.REAL_CHROME = chromium.executablePath()
  const browser = await chromium.launch({ headless: false,
    executablePath: process.platform === 'darwin' ? path.join(path.dirname(new URL(import.meta.url).pathname), 'chrome-ko.sh') : undefined,
    args: [`--window-size=${W},${H + 120}`, '--force-device-scale-factor=1', '--lang=ko-KR'] })

  // 1) 로그인 (녹화 전): 기관 담당자 역할 선택
  const pre = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1, locale: 'ko-KR' })
  const lp = await pre.newPage()
  await lp.goto(`${BASE}/login`)
  await lp.locator('button', { hasText: '기업지원 담당자' }).click()
  await lp.waitForURL('**/staff/consult**')
  const state = await pre.storageState()
  await pre.close()

  // 2) 녹화
  const ctx = await browser.newContext({
    viewport: { width: W, height: H }, deviceScaleFactor: 1, locale: 'ko-KR', storageState: state,
    acceptDownloads: true, recordVideo: { dir: WORK, size: { width: W, height: H }, fps: 30 },
  })
  await ctx.addInitScript(CURSOR)
  const page = await ctx.newPage()
  const tPage = Date.now()
  const h = new Human(page)
  const steps = {}
  const step = async (name, fn) => {
    log('▶', name)
    let timer
    const limit = new Promise((_, rej) => { timer = setTimeout(() => rej(new Error('단계 시간 초과(240초)')), 240_000) })
    try { await Promise.race([fn(), limit]); clearTimeout(timer); steps[name] = '정상'; log('  ✓', name) }
    catch (e) {
      clearTimeout(timer)
      await page.screenshot({ path: path.join(WORK, 'fail.png') }).catch(() => {})
      steps[name] = `실패: ${String(e.message ?? e).split('\n')[0]}`; log('  ✗', name, e.message); throw e }
  }

  await page.goto(`${BASE}/staff/consult`)
  await page.getByLabel('기업 검색').waitFor()
  await page.mouse.move(h.x, h.y)
  await sleep(1500)
  const tStart = (Date.now() - tPage) / 1000 - 0.3
  await sleep(1200)

  try {
    await step('1. 기업 검색·선택, 검토업무, 상담 내용', async () => {
      await h.click(page.getByLabel('기업 검색'))
      await sleep(rand(300, 500))
      await h.type(COMPANY.search)
      await sleep(1200)
      await h.click(page.locator('button', { hasText: COMPANY.bizno }))
      await sleep(1500)
      await h.click(page.locator('button', { hasText: 'C. 종합 성장경로' }))
      await sleep(rand(500, 800))
      await h.click(page.getByRole('textbox', { name: /상담 내용/ }))
      await sleep(rand(300, 500))
      await h.type(CONCERN)
      await sleep(900)
    })

    await step('2. D-STATE 진단', async () => {
      await h.click(page.getByRole('button', { name: '실행', exact: true }))
      await page.locator('[role=tab].on', { hasText: 'D-ROUTE' }).waitFor({ timeout: 180_000 })
      await sleep(1800)
      await h.click(page.getByRole('tab', { name: 'D-STATE 진단결과' }))
      await sleep(2500)
      await h.wiggle()
      await h.read(650)
      await sleep(1000)
      await h.read(400)
      await sleep(1200)
      await h.toTop()
    })

    await step('3. 자격요건 검토', async () => {
      await sleep(rand(500, 900))
      await h.click(page.getByRole('tab', { name: '자격요건 검토' }))
      await sleep(2500)
      const ok = page.locator('section.card', { has: page.locator('h3', { hasText: ANN_OK }) })
      await h.hover(ok.locator('h3'))
      await sleep(1500)
      await h.reveal(ok, 120, 300)
      await sleep(2000)
      await h.read(600, [1200, 1800])
      await sleep(1200)
      await h.click(ok.getByRole('button', { name: '접기' }))
      await sleep(1200)
      const more = page.getByRole('button', { name: /더 보기/ })
      await h.click(more)
      await sleep(1000)
      const card = page.locator('section.card', { has: page.locator('h3', { hasText: ANN }) })
      await h.click(card.getByRole('button', { name: '펼치기' }))
      await sleep(1500)
      await h.reveal(card, 120, 300)
      await sleep(2500)
      await h.read(700, [1200, 1800])
      await sleep(1500)
      await h.toTop()
    })

    await step('4. D-ROUTE 성장경로', async () => {
      await sleep(rand(500, 900))
      await h.click(page.getByRole('tab', { name: 'D-ROUTE 성장경로' }))
      await sleep(2800)
      await h.wiggle()
      await h.read(1000, [1300, 1900])
      await sleep(1500)
      await h.toTop()
    })

    await step('5. 상담결과서 수정·확정·PDF', async () => {
      await sleep(rand(500, 900))
      const saveBtn = page.getByRole('button', { name: '결과 저장 · 상담결과서 초안' })
      await h.click(saveBtn)
      if (!(await page.getByRole('button', { name: '확정' }).waitFor({ timeout: 20_000 }).then(() => true, () => false))) {
        await saveBtn.click()   // 처리 중이라 첫 클릭이 안 먹었으면 같은 자리에서 한 번 더
        await page.getByRole('button', { name: '확정' }).waitFor({ timeout: 120_000 })
      }
      await sleep(2500)
      const ta = page.locator('textarea').first()
      await h.click(ta)
      await sleep(rand(300, 500))
      await page.keyboard.press(process.platform === 'darwin' ? 'Meta+ArrowDown' : 'Control+End')
      await sleep(rand(300, 500))
      await h.type(EDIT)
      await sleep(1500)
      await h.click(page.getByRole('button', { name: '저장', exact: true }))
      await page.getByText('저장했습니다').first().waitFor({ timeout: 60_000 }).catch(() => {})
      await sleep(1500)
      const notify = page.getByLabel('기업 이메일로 안내')
      if (await notify.isChecked()) { await h.click(notify); await sleep(600) }
      const ok = page.getByRole('button', { name: '확정', exact: true })
      await h.click(ok)
      if (!(await ok.waitFor({ state: 'detached', timeout: 15_000 }).then(() => true, () => false))) {
        await ok.click()   // 저장 직후 화면이 다시 그려져 첫 클릭이 빠졌으면 같은 자리에서 한 번 더
        await ok.waitFor({ state: 'detached', timeout: 60_000 })
      }
      await sleep(1500)
      await h.toTop()
      await sleep(1200)
      const dl = page.waitForEvent('download', { timeout: 60_000 })
      await h.click(page.getByRole('button', { name: 'PDF 내려받기' }))
      const d = await dl
      await d.saveAs(path.join(WORK, 'report.pdf'))
      await sleep(2500)
    })

    await step('6. 기업 화면 조회', async () => {
      await h.click(page.getByRole('link', { name: '기업 화면' }))
      await sleep(2000)
      const box = page.getByPlaceholder(/사업자등록번호/)
      await h.click(box)
      await sleep(rand(300, 500))
      await h.type(COMPANY.bizno)
      await sleep(600)
      await h.click(page.getByRole('button', { name: '조회', exact: true }))
      await sleep(3000)
      await h.click(page.getByRole('button', { name: '회사 정보 입력·수정' }))
      // 화면에 나온 확인 코드를 읽고, 입력 칸을 비운 뒤 한 글자씩 직접 입력
      const codeBox = page.getByLabel('확인 코드')
      await codeBox.waitFor()
      await sleep(2000)
      const code = (await codeBox.inputValue()).trim()
      await h.click(codeBox)
      await sleep(rand(300, 500))
      await page.keyboard.press(process.platform === 'darwin' ? 'Meta+A' : 'Control+A')
      await sleep(rand(150, 300))
      await page.keyboard.press('Backspace')
      await sleep(rand(500, 800))
      await h.type(code)
      await sleep(900)
      await h.click(page.getByRole('button', { name: '열기', exact: true }))
      await page.waitForURL('**/navigator/manage**')
      await sleep(2000)
      await h.click(page.getByRole('tab', { name: /상담·결과 안내/ }))
      await sleep(2500)
      const res = page.locator('section.card', { has: page.locator('h3', { hasText: '상담 결과' }) }).first()
      await h.reveal(res, 120, 300)
      await sleep(2000)
      await h.read(400, [1500, 2000])
      await sleep(3000)
    })
  } finally {
    const tEnd = (Date.now() - tPage) / 1000
    const video = page.video()
    await ctx.close()
    await browser.close()
    const webm = await video.path()
    console.log('\n단계 결과'); for (const [k, v] of Object.entries(steps)) console.log(` ${k}: ${v}`)
    fs.mkdirSync(path.dirname(OUT), { recursive: true })
    execFileSync(ffmpegPath, ['-y', '-loglevel', 'error', '-ss', tStart.toFixed(2), '-i', webm, '-t', (tEnd - tStart).toFixed(2),
      '-vf', `scale=${W}:${H},fps=30`, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
      '-movflags', '+faststart', '-an', OUT])
    log('저장:', OUT, `(${(tEnd - tStart).toFixed(1)}초)`)
  }
}

main().catch((e) => { console.error(e); process.exit(1) })
