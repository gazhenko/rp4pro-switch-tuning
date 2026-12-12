import { playlist } from './player.js'
const names = ['Sunset Ridge', 'Aurora Lake', 'Sky Islands', 'Ember Peaks']
const asset = (index) => import.meta.env.BASE_URL + 'worlds/land-' + index + '.png'
const $ = (selector) => document.querySelector(selector)
const reduced = matchMedia('(prefers-reduced-motion: reduce)')

let still = reduced.matches

function atmosphere() {
  const sky = $('#sky')
  const ctx = sky.getContext('2d')
  sky.width = 640
  sky.height = 384
  const sparks = Array.from({ length: 96 }, () => [
    Math.random() * 640,
    Math.random() * 384,
    Math.random() * 6,
  ])
  const colors = ['#ffce79', '#a8ffed', '#ffd6ad', '#ff9051']
  return (time, index, image, progress) => {
    ctx.clearRect(0, 0, 640, 384)
    // Staggered columns sweep across the valley together with the display.
    if (progress < 1) {
      for (let x = 0; x < 640; x += 4) {
        const h = Math.min(
          384,
          Math.floor((progress * 580 - x * 0.18 - 42 * Math.sin(x * 1.68) - 42) / 4) * 4,
        )
        if (h <= 0) continue
        ctx.drawImage(image, x, 384 - h, 4, h, x, 384 - h, 4, h)
        ctx.fillStyle = colors[index]
        ctx.fillRect(x, 384 - h, 4, 2)
      }
    }
    for (const [x, y, phase] of sparks) {
      const t = time * 0.9 + phase
      const strength = Math.sin(t)
      if (strength < 0) continue
      ctx.globalAlpha = strength
      const px = Math.floor(x + Math.sin(t) * 3),
        py = Math.floor(y + Math.cos(t) * 4)
      ctx.fillStyle = y > 210 ? colors[index] : '#fffad7'
      ctx.fillRect(px, py, 1, 1)
      if (phase > 4.8) {
        ctx.globalAlpha *= 0.7
        ctx.fillRect(px - 2, py, 5, 1)
        ctx.fillRect(px, py - 2, 1, 5)
      }
    }
    for (let j = 0; j < 33; j++) {
      const x = 360 + Math.sin(j * 69) * j * 1.41 + Math.sin(time + j) * 4
      ctx.globalAlpha = 0.24 * Math.max(0, Math.sin(time * 2 + j * 0.4))
      ctx.fillStyle = '#fff5b4'
      ctx.fillRect(Math.round(x), 273 + j * 2, (j % 7) + 2, 1)
    }
    const comet = (time % 11) - 2
    if (comet > 0 && comet < 1.4) {
      for (let j = 0; j < 20; j++) {
        ctx.globalAlpha = Math.sin((comet / 1.4) * Math.PI) * (1 - j / 20)
        ctx.fillStyle = '#fff3b3'
        ctx.fillRect(Math.floor(461 - comet * 111 + j * 2), Math.floor(12 + comet * 55 - j), 2, 1)
      }
    }
    ctx.globalAlpha = 1
  }
}

export function start(games, dialog) {
  const hero = $('#overview')
  const device = $('#device')
  const backdrop = $('#landscape')
  const canvas = $('#model')
  const images = names.map((_, i) => {
    const image = new Image()
    image.src = asset(i)
    return image
  })
  let active = true,
    scene,
    frame,
    last = 0,
    time = 0,
    startTime = -1000
  let from = 0,
    index = 0,
    target = 0,
    turn = 0,
    pitch = 0,
    yaw = 0,
    pointer
  const player = playlist(games, dialog, reduced, wake)
  const drawSky = atmosphere()
  function paint(now) {
    frame = 0
    if (!active || document.hidden || dialog.open) return
    if (now - last < 1000 / 40 && !still) return wake()
    const elapsed = Math.min(66, now - last)
    last = now
    if (!still) time += elapsed * 0.001
    const progress = still ? 1 : Math.min(1, (now - startTime) / 760)
    const image = images[index]
    if (progress === 1 && from !== index) {
      backdrop.src = image.src
      from = index
    }
    const smooth = still ? 1 : 1 - Math.exp(-elapsed * (pointer ? 0.025 : 0.011))
    pitch += (turn - pitch) * smooth
    yaw += (target - yaw) * smooth
    drawSky(time, index, image, progress)
    scene?.render(time, from, index, progress, yaw, pitch)
    if (!still || !player.video.paused) wake()
  }
  function wake() {
    if (!frame) frame = requestAnimationFrame(paint)
  }
  const observer = new IntersectionObserver(([entry]) => {
    active = entry.isIntersecting
    player.show(active)
    if (active) {
      last = 0
      wake()
    }
  })
  observer.observe(device)
  dialog.addEventListener('close', wake)
  canvas.addEventListener('repaint', wake)
  document.addEventListener('visibilitychange', wake)
  reduced.addEventListener('change', (event) => {
    still = event.matches
    if (still) time = 0
    turn = target = yaw = pitch = 0
    wake()
  })
  const size = new ResizeObserver(() => {
    if (scene) scene.resize()
    else projectFallback(player.video, device)
    wake()
  })
  size.observe(device)
  let desired = 0
  async function change(delta) {
    desired = (desired + delta + names.length) % names.length
    const next = desired
    await images[next].decode()
    if (next !== desired || next === index) return
    from = index
    backdrop.src = images[from].src
    index = next
    startTime = performance.now()
    $('#name').textContent = names[index]
    $('#number').textContent = 'World 0' + (index + 1) + ' / 0' + names.length
    wake()
  }
  $('.picker .prev').onclick = () => change(-1)
  $('.picker .next').onclick = () => change(1)
  $('.picker').onkeydown = (event) => {
    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return
    event.preventDefault()
    change(event.key === 'ArrowLeft' ? -1 : 1)
  }

  const actions = {
    previous() {
      change(-1)
      player.advance(-1)
    },
    next() {
      change(1)
      player.advance(1)
    },
    skip() {
      player.advance(1)
    },
    toggle: player.toggle,
    home() {
      change(-index)
      target = turn = 0
    },
  }
  device.addEventListener('pointerdown', (event) => {
    if (!event.isPrimary || event.button !== 0) return
    device.setPointerCapture(event.pointerId)
    pointer = {
      x: event.clientX,
      y: event.clientY,
      dragged: false,
      action: scene?.pick(event.clientX, event.clientY, true),
    }
    wake()
  })
  device.addEventListener('pointermove', (event) => {
    if (!pointer) {
      if (event.pointerType === 'mouse')
        device.style.cursor = scene?.pick(event.clientX, event.clientY) ? 'pointer' : ''
      return
    }
    const dx = event.clientX - pointer.x,
      dy = event.clientY - pointer.y
    if (Math.hypot(dx, dy) < 6 && !pointer.dragged) return
    pointer.dragged = true
    scene?.release()
    device.style.cursor = 'grabbing'
    target = (dx * 2 * Math.PI) / (device.clientWidth * 0.8)
    turn = Math.max(-1.1, Math.min(1.78, (dy * 3.6) / device.clientHeight))
    wake()
  })
  device.addEventListener('pointerup', (event) => {
    if (!pointer || pointer.dragged) return
    if (!scene) player.toggle()
    else actions[pointer.action]?.()
  })
  device.addEventListener('lostpointercapture', () => {
    pointer = null
    scene?.release()
    device.style.cursor = ''
    // Recover by the shortest path after a full turn.
    yaw = Math.atan2(Math.sin(yaw), Math.cos(yaw))
    turn = target = 0
    wake()
  })
  hero.addEventListener('pointermove', (event) => {
    if (pointer || still || event.pointerType !== 'mouse') return
    target = (event.clientX / innerWidth - 0.5) * 0.12
    turn = (event.clientY / innerHeight - 0.5) * 0.1
  })
  hero.addEventListener('pointerleave', () => {
    if (!pointer) turn = target = 0
  })
  function fallback() {
    scene = null
    device.classList.remove('ready')
    canvas.hidden = true
    projectFallback(player.video, device)
  }
  canvas.addEventListener('webglcontextlost', fallback)
  if (canvas.getContext('webgl2', { alpha: true, antialias: true })) {
    import('./scene.js')
      .then(async ({ createScene }) => {
        scene = await createScene(canvas, player.video)
        scene.resize()
        scene.render(0, index, index, 1, 0, 0)
        device.classList.add('ready')
        device.title =
          'Drag to rotate. Tap the display to pause, or use the D-pad to switch games and worlds.'
        wake()
      })
      .catch((error) => {
        fallback()
        console.warn('Using the rendered shell.', error)
      })
  } else fallback()
  return player
}

// The still shell has the same projection as the resting model. Keep video
// playback in the LCD area even if WebGL isn't available.
function projectFallback(video, device) {
  const { width: w, height: h } = device.getBoundingClientRect()
  if (!w || !h) return
  video.style.transform =
    'matrix3d(' +
    [
      0.35586587,
      (-0.21274951 * h) / w,
      0,
      -0.08922595 / w,
      (-0.00076256 * w) / h,
      0.35529155,
      0,
      -0.05509369 / h,
      0,
      0,
      1,
      0,
      0.27358473 * w,
      0.37901121 * h,
      0,
      1,
    ].join(',') +
    ')'
}
