import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import { preview } from 'vite'
import { project } from '../scripts/project.js'

const { games, demos, optimizations } = project()
const server = await preview({ preview: { host: '127.0.0.1', port: 0, open: false } })
const url = server.resolvedUrls.local[0]
let browser
try {
  browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
    args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'],
  })
  const errors = []
  const p = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  p.setDefaultTimeout(20000)
  p.on('pageerror', (err) => errors.push(err.message))
  p.on('response', (resp) => {
    if (resp.status() >= 400) errors.push(resp.url())
  })
  await p.goto(url)
  await p.waitForSelector('#device.ready')
  const feed = p.locator('#gameplay')
  const playing = () =>
    p.waitForFunction(() => {
      const v = document.querySelector('#gameplay')
      return v.muted && v.playsInline && !v.paused && v.currentTime > 0.12 && v.videoWidth > 0
    })
  await playing()
  assert.equal(await p.textContent('#playing'), demos[0].name)
  // The in-world control must hit the LCD, not an invisible page overlay.
  await p.mouse.click(985, 430)
  await p.waitForFunction(() => document.querySelector('#gameplay').paused)
  await p.click('#transport')
  await playing()
  for (let i = 1; i <= demos.length; i++) {
    await feed.evaluate((v) => {
      v.currentTime = v.duration - 0.17
    })
    await p.waitForFunction(
      (name) => document.querySelector('#playing').textContent === name,
      demos[i % demos.length].name,
    )
    await playing()
  }
  await p.click('#skip')
  await playing()
  assert.equal(await p.textContent('#playing'), demos[1].name)
  await p.click('#watch')
  assert.equal(await p.textContent('#demo-name'), demos[1].name)
  assert.ok(await feed.evaluate((v) => v.paused))
  await p.keyboard.press('Escape')
  await playing()
  await p.mouse.move(985, 430)
  await p.mouse.down()
  await p.mouse.move(1350, 480, { steps: 6 })
  await p.mouse.up()
  await p.click('.picker .next')
  await p.waitForFunction(() => document.querySelector('#landscape').src.endsWith('land-1.png'))
  await p.emulateMedia({ reducedMotion: 'reduce' })
  await p.waitForFunction(() => document.querySelector('#gameplay').paused)
  await p.evaluate(
    () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
  )
  // The red A button and D-pad change both the recording and the world.
  const box = await p.locator('#device').boundingBox()
  const tap = (x, y) => p.mouse.click(box.x + box.width * x, box.y + box.height * y)
  await tap(0.842, 0.207)
  await p.waitForFunction(() => document.querySelector('#name').textContent === 'Sky Islands')
  assert.equal(await p.textContent('#playing'), demos[2].name)
  await tap(0.174, 0.51)
  await p.waitForFunction(() => document.querySelector('#name').textContent === 'Aurora Lake')
  assert.equal(await p.textContent('#playing'), demos[1].name)
  for (const i of [2, 3, 0]) {
    await p.click('.picker .next')
    await p.waitForFunction((i) => document.querySelector('#landscape').src.endsWith('land-' + i + '.png'), i)
  }
  await p.locator('.picker .next').press('ArrowLeft')
  await p.waitForFunction(() => document.querySelector('#name').textContent === 'Ember Peaks')
  await p.locator('.picker .prev').press('ArrowRight')
  await p.waitForFunction(() => document.querySelector('#name').textContent === 'Sunset Ridge')
  await p.click('#sound')
  assert.equal(await p.getAttribute('#sound', 'aria-pressed'), 'true')
  await p.click('#watch')
  await p.waitForFunction(() => document.querySelector('dialog video').currentTime > 0)
  await p.keyboard.press('Escape')
  assert.equal(await p.locator('dialog[open]').count(), 0)
  await p.click('#sound')
  await p.click('#transport')
  await playing()
  await p.click('.calls .gold')
  await p.waitForFunction(() => document.querySelector('#gameplay').paused)
  assert.equal(await p.locator('.game').count(), Math.min(games.length, 9))
  await p.click('.pagination .next')
  assert.match(await p.textContent('#matches'), /^10–/)
  await p.click('.pagination .prev')
  await p.locator('#benchmarks .filters').getByRole('button', { name: /In progress/ }).click()
  assert.equal(await p.locator('.game').count(), Math.min(games.filter((g) => g.stage === 1).length, 9))
  assert.equal(await p.locator('.game:not(.stage-progress)').count(), 0)
  assert.equal(await p.locator('.stagebar button').count(), games.length)
  assert.equal(await p.locator('.stage-legend li').count(), 5)
  // Pass stages count every game at that stage or later, so the legend matches the headline.
  const legend = (await p.locator('.stage-legend b').allTextContents()).map(Number)
  const reached = (i) => games.filter((g) => (i >= 2 ? g.stage >= i : g.stage === i)).length
  assert.deepEqual(legend, [4, 3, 2, 1, 0].map(reached))
  assert.equal(legend[1], games.filter((g) => g.soak && g.stage >= 3).length)
  await p.fill('#benchmarks input', 'impossible query X123456')
  await p.click('.empty button')
  await p.fill('#benchmarks input', 'pokemon')
  assert.equal(await p.locator('.game').count(), 2)
  await p.fill('#benchmarks input', 'Mario Kart')
  await p.click('.game summary.row')
  assert.ok(await p.locator('.game .plot').isVisible())
  await p.click('.game [data-tuning]')
  assert.equal(await p.inputValue('#tune-game'), 'Mario Kart 8 Deluxe')
  const kart = games.find((g) => g.name === 'Mario Kart 8 Deluxe')
  const profile = await p.textContent('.tune-profile')
  assert.ok(profile.includes(kart.driver))
  for (const [key, value] of Object.entries(kart.settings)) {
    assert.ok(profile.includes(key + (value === 'true' ? '' : '=' + value)))
  }
  await p.click('#tune-reset')
  await p.click('nav a[href="#mali"]')
  const mali = p.locator('#mali')
  await mali.locator('input').fill('Mario Kart')
  await mali.locator('summary').first().click()
  assert.match(await mali.locator('details[open]').textContent(), /Frame times/)
  await mali.getByRole('button', { name: 'Intro & menu' }).click()
  assert.equal(await mali.locator('summary').count(), 0)
  await mali.getByRole('button', { name: 'Issues', exact: true }).click()
  await mali.locator('input').fill('Metroid Prime')
  assert.equal(await mali.locator('summary').count(), 2)
  assert.deepEqual(await mali.locator('summary b').allTextContents(), ['—', '—'])
  await mali.locator('input').fill('')
  await mali.getByRole('button', { name: 'All', exact: true }).click()
  await p.click('nav a[href="#optimizations"]')
  const tuning = p.locator('#optimizations')
  const multi = tuning.getByRole('checkbox', { name: /multiple games/ })
  const overview = tuning.locator('.tune-coverage')
  await multi.check()
  const repeated = optimizations.filter((c) => c.tested.length > 1)
  assert.match(await p.textContent('#tune-count'), new RegExp(' of ' + repeated.length + ' changes$'))
  await tuning.getByRole('button', { name: /^Driver/ }).click()
  const drivers = repeated.filter((c) => c.area === 'Driver')
  assert.deepEqual(await tuning.locator('.change summary strong').allTextContents(),
    drivers.slice(0, 6).map((c) => c.name))
  await overview.locator('summary').click()
  assert.equal(await overview.locator('tbody tr').count(), games.length)
  const kartRow = overview.locator('tbody tr').filter({ hasText: kart.name })
  assert.equal(await kartRow.locator('small').textContent(), kart.driver)
  const counts = ['Emulator', 'Driver'].map((area) =>
    String(optimizations.filter((c) => c.area === area && c.tested.includes(kart.name)).length))
  assert.deepEqual(await kartRow.locator('td').allTextContents(), counts)
  await kartRow.getByRole('button', { name: kart.name, exact: true }).click()
  assert.equal(await p.inputValue('#tune-game'), kart.name)
  assert.equal(await multi.isChecked(), false)
  assert.equal(await overview.locator('table').isVisible(), false)
  await p.click('#tune-reset')
  assert.ok(await tuning.locator('.component.driver').count() > 0)
  assert.ok(await tuning.locator('.component.emulator').count() > 0)
  const firstDefault = tuning.locator('.change').filter({ has: p.locator('.check-gaps') }).first()
  await firstDefault.locator(':scope > summary').click()
  const gaps = firstDefault.locator('.check-gaps')
  await gaps.locator('summary').click()
  assert.match(await gaps.textContent(), /PanVK 5m/)
  await p.click('#tune-more')
  assert.ok(await gaps.locator('p').first().isVisible())
  assert.ok(await tuning.locator('.change[open]').first().isVisible())
  assert.ok(await tuning.locator('.change').count() > 6)
  await tuning.getByRole('button', { name: /^Driver/ }).click()
  await p.selectOption('#tune-scope', 'Trial')
  await tuning.getByRole('searchbox').fill('kakariko')
  assert.equal(await tuning.locator('.check-gaps').count(), 0)
  assert.ok(await tuning.locator('.change').count() > 0)
  assert.equal(await tuning.locator('.component.emulator').count(), 0)
  assert.equal(await tuning.locator('.scope:not([data-scope="Trial"])').count(), 0)
  await p.click('#tune-reset')
  const untested = games.find((g) =>
    !Object.keys(g.settings).length && !optimizations.some((c) => c.tested.includes(g.name)),
  )
  if (untested) {
    await p.selectOption('#tune-game', { label: untested.name })
    assert.ok((await p.textContent('.tune-profile')).includes(untested.driver))
    assert.match(await p.textContent('.tune-list'), /No change/)
    const shared = tuning.getByRole('checkbox', { name: /Include shared defaults/ })
    await shared.check()
    assert.match(await p.textContent('.tune-list'), /Shared only/)
    assert.equal(await tuning.locator('.scope:not([data-scope="Default"])').count(), 0)
    await tuning.locator('.change summary').first().click()
    assert.match(await tuning.locator('.change-body').first().textContent(), /no recorded check/)
    await p.selectOption('#tune-game', { label: 'Tinykin' })
    assert.equal(await shared.isChecked(), false)
    await shared.check()
    assert.match(await tuning.locator('.build').first().textContent(), /Checked/)
    await tuning.getByRole('button', { name: /^Driver/ }).click()
    assert.doesNotMatch(await p.textContent('.tune-list'), /Shared only/)
    await p.click('#tune-reset')
  }
  await tuning.getByRole('searchbox').fill('rp4_wfi_noevent')
  await tuning.locator('.change summary').first().click()
  assert.match(await tuning.locator('.switch').first().textContent(), /Super Mario Bros\. Wonder/)
  assert.ok(await tuning.locator('.change-body a').first().isVisible())
  const events = optimizations.find((c) => c.settings.some((s) => s.key === 'rp4_wfi_noevent'))
  const savedOnly = games.find((g) => g.settings.rp4_wfi_noevent && !events.tested.includes(g.name))
  if (savedOnly) {
    await p.selectOption('#tune-game', { label: savedOnly.name })
    assert.match(await p.textContent('.tune-list .build'), /Saved only/)
    await tuning.locator('.change summary').first().click()
    assert.match(await p.textContent('.change-body'), /effect is unverified/)
  }
  await p.click('#tune-reset')
  await firstDefault.locator(':scope > summary').click()
  await gaps.locator('summary').click()
  await p.click('nav a[href="#demos"]')
  assert.equal(await p.locator('.clip').count(), demos.length)
  for (const clip of await p.locator('.clip').all()) {
    await clip.click()
    await p.waitForFunction(() => document.querySelector('dialog video').readyState >= 2)
    assert.equal(await p.locator('dialog video').evaluate((v) => v.videoWidth > 0), true)
    await p.click('#close')
  }
  const types = p.locator('#demos .filters button')
  await types.nth(2).click()
  const stories = await p.locator('.clip:visible').count()
  await types.nth(1).click()
  assert.equal(await p.locator('.clip:visible').count(), demos.length - stories)
  await types.first().click()
  const recorded = new Set(demos.map((d) => d.name))
  if (recorded.size < games.length) {
    await p.click('#queue')
    assert.equal(await p.inputValue('#benchmarks input'), '')
    assert.ok((await p.textContent('#matches')).endsWith('of ' + (games.length - recorded.size) + ' games'))
    assert.equal(await p.locator('.game [data-demo]').count(), 0)
  } else {
    assert.equal(await p.locator('#queue').count(), 0)
    await p.click('nav a[href="#benchmarks"]')
  }
  await p.getByRole('button', { name: /With demo/ }).click()
  await p.fill('#benchmarks input', demos[0].name)
  await p.click('.game summary.row')
  await p.click('.game [data-demo]')
  assert.equal(await p.textContent('#demo-name'), demos[0].name)
  await p.click('#close')
  await p.click('nav a[href="#overview"]')
  for (const [width, height] of [
    [320, 640],
    [390, 844],
    [768, 1024],
    [844, 390],
    [860, 760],
    [1024, 768],
    [1536, 864],
  ]) {
    await p.setViewportSize({ width, height })
    await p.evaluate(() => document.fonts.ready)
    await overview.evaluate((el) => { el.open = true })
    assert.ok(await overview.locator('[role=region]').evaluate((el) => el.scrollWidth <= el.clientWidth),
      'checks table overflow at ' + width)
    await overview.evaluate((el) => { el.open = false })
    assert.ok(await p.evaluate(() => document.body.scrollWidth <= innerWidth), 'overflow at ' + width)
    const [button, device, footer] = await Promise.all(
      ['.calls .gold', '#device', '.horizon'].map((s) => p.locator(s).boundingBox()),
    )
    assert.ok(button.x > 0 && button.y + button.height < footer.y, 'controls at ' + width)
    assert.ok(device.width > 200)
    if (width > 840) {
      const [brand, nav, actions] = await Promise.all(
        ['header .wordmark', 'nav', '.header-actions'].map((s) => p.locator(s).boundingBox()),
      )
      assert.ok(brand.x + brand.width < nav.x && nav.x + nav.width < actions.x, 'header at ' + width)
    }
    assert.ok(await tuning.locator('.change[open]').first().isVisible())
    assert.ok(await gaps.evaluate((el) => el.open && el.scrollWidth <= el.clientWidth + 1),
      'unchecked profiles overflow at ' + width)
    if (process.env.TUNING_SHOTS && (width === 390 || width === 1536)) {
      await tuning.evaluate((el) => el.scrollIntoView({ block: 'start', behavior: 'instant' }))
      await p.screenshot({ path: process.env.TUNING_SHOTS + '/tuning-' + width + '.png' })
      await gaps.evaluate((el) => el.scrollIntoView({ block: 'start', behavior: 'instant' }))
      await p.screenshot({ path: process.env.TUNING_SHOTS + '/gaps-' + width + '.png' })
    }
    if (width === 390) {
      await p.click('.menu')
      await p.click('nav a[href="#devlog"]')
      assert.equal(await p.getAttribute('.menu', 'aria-expanded'), 'false')
      await p.click('footer a')
    }
  }
  assert.deepEqual(errors, [])
  const fallback = await browser.newPage({ reducedMotion: 'reduce' })
  await fallback.addInitScript(() => {
    const context = HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext = function (name, ...args) {
      return name === 'webgl2' ? null : context.call(this, name, ...args)
    }
  })
  await fallback.goto(url)
  await fallback.click('.picker .prev')
  await fallback.waitForFunction(
    () =>
      document.querySelector('#poster').src.endsWith('retroid.webp') &&
      document.querySelector('#poster').naturalWidth > 0,
  )
  assert.equal(await fallback.locator('#device.ready').count(), 0)
  await fallback.click('#transport')
  await fallback.waitForFunction(() => document.querySelector('#gameplay').currentTime > 0.1)
  const lcd = await fallback.locator('#gameplay').boundingBox()
  const unit = await fallback.locator('#device').boundingBox()
  assert.ok(lcd.width > unit.width * 0.35 && lcd.width < unit.width * 0.55)
  assert.ok(lcd.x > unit.x && lcd.x + lcd.width < unit.x + unit.width)
  console.log(
    'Passed WebGL, motion, controls, search, charts, recordings, responsive layout and non-WebGL playback checks.',
  )
} finally {
  await browser?.close()
  await server.close()
}
