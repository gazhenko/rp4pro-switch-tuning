// Run with the Vite dev server on port 4174 after regenerating the model.
import { chromium } from 'playwright'
import { writeFile } from 'node:fs/promises'

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM,
  args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'],
})
try {
  const page = await browser.newPage({ reducedMotion: 'reduce' })
  await page.goto('http://127.0.0.1:4174/')
  await page.waitForSelector('#device.ready')
  const poster = await page.evaluate(async () => {
    const { createScene } = await import('/src/scene.js')
    const canvas = document.createElement('canvas')
    canvas.style.cssText = 'width:1344px;height:800px'
    document.body.appendChild(canvas)
    const video = document.createElement('video')
    video.poster = document.querySelector('#gameplay').poster
    const loaded = new Promise((resolve) => canvas.addEventListener('repaint', resolve, { once: true }))
    const scene = await createScene(canvas, video)
    await loaded
    scene.resize()
    scene.render(0, 0, 0, 1, 0, 0)
    return canvas.toDataURL('image/webp', 0.94).split(',')[1]
  })
  await writeFile('public/retroid.webp', Buffer.from(poster, 'base64'))
} finally {
  await browser.close()
}
