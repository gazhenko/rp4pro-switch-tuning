import * as T from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'

// Bake the short, soft contact shadows once in faceplate coordinates. They
// stay under the physical controls while the sky light moves across the model.
function contacts() {
  const canvas = document.createElement('canvas')
  canvas.width = 1024
  canvas.height = 448
  const ctx = canvas.getContext('2d')
  ctx.scale(canvas.width / 18.48, canvas.height / 8.1)
  ctx.translate(9.24, 4.05)
  ctx.fillStyle = '#1c1129'
  ctx.shadowColor = '#211839'
  ctx.shadowBlur = 9
  ctx.shadowOffsetY = 5
  ctx.globalAlpha = 0.46
  for (let i = 0; i < 4; i++) {
    ctx.beginPath()
    ctx.arc(
      7.51 + 0.855 * Math.cos((i * Math.PI) / 2),
      -1.59 - 0.824 * Math.sin((i * Math.PI) / 2),
      0.38,
      0,
      Math.PI * 2,
    )
    ctx.fill()
  }
  ctx.beginPath()
  ctx.roundRect(-7.865, -2.53, 0.77, 1.94, 0.14)
  ctx.roundRect(-8.45, -1.945, 1.94, 0.77, 0.14)
  ctx.fill()
  ctx.globalAlpha = 0.28
  for (const side of [-1, 1]) {
    ctx.beginPath()
    ctx.roundRect(side * 7.11 - 0.89, 2.53, 1.78, 0.53, 0.245)
    ctx.fill()
  }
  const material = new T.MeshBasicMaterial({
    map: new T.CanvasTexture(canvas),
    transparent: true,
    depthWrite: false,
  })
  const shadow = new T.Mesh(new T.PlaneGeometry(18.48, 8.1), material)
  shadow.position.z = 0.792
  shadow.raycast = () => {}
  return shadow
}

export async function createScene(canvas, video) {
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true })
  const camera = new T.PerspectiveCamera(21.5, 1.68, 0.1, 70)
  camera.position.z = 35.85
  const scene = new T.Scene()
  const gltf = await new GLTFLoader().loadAsync(import.meta.env.BASE_URL + 'retroid-pocket-4-pro.glb')
  const model = gltf.scene.getObjectByName('Pocket4Pro')
  model.scale.setScalar(1)
  model.add(contacts())
  scene.add(model)
  const lcd = model.getObjectByName('Display').getObjectByProperty('isMesh', true)
  const feed = new T.VideoTexture(video)
  feed.colorSpace = T.SRGBColorSpace
  const display = new T.MeshBasicMaterial({ toneMapped: false, color: 0x101019 })
  lcd.material = display
  let still
  const loader = new T.TextureLoader()
  async function updatePoster() {
    const url = video.poster
    if (!url) return
    const map = await loader.loadAsync(url)
    if (video.poster !== url) {
      map.dispose()
      return
    }
    map.colorSpace = T.SRGBColorSpace
    still?.dispose()
    still = map
    canvas.dispatchEvent(new Event('repaint'))
  }
  video.addEventListener('loadstart', updatePoster)
  await updatePoster()
  scene.add(new T.HemisphereLight(0xfffaff, 0xaaa5d2, 1.37))
  function light(color, intensity, x, y, z) {
    const l = new T.DirectionalLight(color, intensity)
    l.position.set(x, y, z)
    scene.add(l)
    return l
  }
  light(0xfff3e7, 1.74, -4, 8, 7)
  light(0xe4e6ff, 0.92, 8, -1, 6)
  const rim = light(0xff955c, 2.92, -4, -6, -4)
  light(0xf0f2ff, 1.8, 5, 7, -7)
  const colors = [0xff955c, 0x5efff7, 0xffffff, 0xff534e].map((c) => new T.Color(c))

  // Pick the closest physical surface, including the back when it occludes the buttons.
  const ray = new T.Raycaster()
  const actions = {
    KeyA: 'next',
    KeyX: 'next',
    KeyY: 'previous',
    KeyB: 'previous',
    Start: 'toggle',
    Display: 'toggle',
    Select: 'skip',
    Back: 'previous',
    Home: 'home',
  }
  let pressing, depth
  function release() {
    if (pressing) pressing.position.z = depth
    pressing = null
  }
  return {
    pick(clientX, clientY, press = false) {
      const rect = canvas.getBoundingClientRect()
      const x = ((clientX - rect.left) / rect.width) * 2 - 1
      const y = 1 - ((clientY - rect.top) / rect.height) * 2
      ray.setFromCamera({ x, y }, camera)
      const result = ray.intersectObject(model)[0]
      if (!result) return
      let part = result.object
      while (part.parent !== model) part = part.parent
      let action = actions[part.name]
      if (part.name === 'Dpad') {
        const point = part.worldToLocal(result.point)
        action = point.x + point.y > 0 ? 'next' : 'previous'
      }
      if (action && press && part.name !== 'Display') {
        pressing = part
        depth = part.position.z
        part.position.z -= part.name.startsWith('Key') || part.name === 'Dpad' ? 0.095 : 0.038
      }
      return action
    },
    release,
    resize() {
      const w = canvas.clientWidth,
        h = canvas.clientHeight
      renderer.setPixelRatio(Math.min(2, devicePixelRatio, 1500 / w))
      renderer.setSize(w, h, false)
      camera.aspect = w / h
      camera.updateProjectionMatrix()
    },
    render(time, from, index, progress, yaw, pitch) {
      const map = video.readyState >= 2 && video.currentTime > 0 ? feed : still
      if (display.map !== map) {
        if (map === feed) feed.needsUpdate = true
        display.color.set(map ? 0xffffff : 0x101019)
        display.map = map
        display.needsUpdate = true
      }
      const leap = Math.sin(progress * Math.PI)
      model.position.y = 0.19 * Math.sin(time * 1.22) + leap * 0.26
      model.rotation.set(
        -0.36 + pitch + 0.026 * Math.sin(time * 0.72) + leap * 0.22,
        -0.35 + yaw + 0.035 * Math.sin(time * 0.93),
        0.117 + 0.016 * Math.sin(time * 0.67) + leap * 0.07,
        'ZXY',
      )
      // Back away from the frame edges for the steepest inspection angles.
      model.position.z = -4 * Math.abs(Math.sin(yaw) * Math.sin(pitch - 0.36))
      rim.color.copy(colors[from]).lerp(colors[index], progress)
      renderer.render(scene, camera)
    },
  }
}
