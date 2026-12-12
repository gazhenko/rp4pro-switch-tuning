import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import { preview } from 'vite'
import { project } from '../scripts/project.js'

const { games, demos } = project()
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
  await p.click('.gold')
  await p.waitForFunction(() => document.querySelector('#gameplay').paused)
  assert.equal(await p.locator('.game').count(), Math.min(games.length, 9))
  await p.click('.pagination .next')
  assert.match(await p.textContent('#matches'), /^10–/)
  await p.click('.pagination .prev')
  await p.getByRole('button', { name: /In progress/ }).click()
  assert.equal(await p.locator('.game.passed').count(), 0)
  await p.fill('input', 'impossible query X123456')
  await p.click('.empty button')
  await p.fill('input', 'pokemon')
  assert.equal(await p.locator('.game').count(), 2)
  await p.fill('input', 'Mario Kart')
  await p.click('.game summary.row')
  assert.ok(await p.locator('.game .plot').isVisible())
  await p.click('nav a[href="#demos"]')
  assert.equal(await p.locator('.clip').count(), demos.length)
  for (const clip of await p.locator('.clip').all()) {
    await clip.click()
    await p.waitForFunction(() => document.querySelector('dialog video').readyState >= 2)
    assert.equal(await p.locator('dialog video').evaluate((v) => v.videoWidth > 0), true)
    await p.click('#close')
  }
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
    assert.ok(await p.evaluate(() => document.body.scrollWidth <= innerWidth), 'overflow at ' + width)
    const [button, device, footer] = await Promise.all(
      ['.gold', '#device', '.horizon'].map((s) => p.locator(s).boundingBox()),
    )
    assert.ok(button.x > 0 && button.y + button.height < footer.y, 'controls at ' + width)
    assert.ok(device.width > 200)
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
