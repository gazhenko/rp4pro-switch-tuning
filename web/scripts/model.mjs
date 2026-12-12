// Pocket 4 Pro, 16Bit. Dimensions here are centimetres, exported as metres.
// Front, side, rear and edge views used for proportions are linked in README.md.
import * as T from 'three'
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js'
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js'
import { openSync } from 'fontkit'
import { execFileSync } from 'node:child_process'
import { mkdtempSync, writeFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const model = new T.Group()
model.name = 'Pocket4Pro'
model.scale.setScalar(0.01)
function group(name, x = 0, y = 0, z = 0) {
  const part = new T.Group()
  part.name = name
  part.position.set(x, y, z)
  model.add(part)
  return part
}
function finish(name, color, roughness = 0.49, metalness = 0) {
  return new T.MeshStandardMaterial({ name, color, roughness, metalness })
}
const shell = finish('WarmGrey', 0xe1ded8, 0.52)
const edge = finish('Moulding', 0xbdbbb6)
const key = finish('Pearl', 0xe9e7e3, 0.39)
const joint = finish('Seam', 0x686662)
const gasket = finish('Gasket', 0x27252a)
const cavity = finish('Recess', 0x100e16, 0.75)
const rubber = finish('Graphite', 0x444445, 0.67)
const grip = finish('Grip', 0x303033, 0.58)
const pad = finish('Charcoal', 0x555556, 0.38)
const trim = finish('Satin', 0x898888, 0.38, 0.28)
const steel = finish('Steel', 0xbababe, 0.29, 0.65)
const paint = finish('Lettering', 0xfdfbf6, 0.42)
const glass = finish('Bezel', 0x101017, 0.23)
const half = Math.PI / 2

function mesh(parent, geometry, material, x, y, z) {
  const part = new T.Mesh(geometry, material)
  part.position.set(x, y, z)
  parent.add(part)
  return part
}
function contour(w, h, r) {
  const shape = new T.Shape()
  const x = w / 2 - r,
    y = h / 2 - r
  shape.absarc(x, y, r, 0, half)
  shape.absarc(-x, y, r, half, 2 * half)
  shape.absarc(-x, -y, r, 2 * half, 3 * half)
  shape.absarc(x, -y, r, 3 * half, 4 * half)
  shape.closePath()
  return shape
}
function solid(parent, shape, d, b, m, x, y, z, segments = 3) {
  const geometry = new T.ExtrudeGeometry(shape, {
    depth: d - 2 * b,
    bevelThickness: b,
    bevelSize: b,
    bevelSegments: segments,
    curveSegments: d < 0.15 ? 2 : 7,
  }).translate(0, 0, b - d / 2)
  return mesh(parent, geometry, m, x, y, z)
}
function box(parent, x, y, z, w, h, d, r, b, m) {
  return solid(parent, contour(w - 2 * b, h - 2 * b, r - b), d, b, m, x, y, z, d < 0.15 ? 1 : 3)
}
function disc(parent, x, y, z, r, d, m, segments = 36) {
  const geometry = new T.CylinderGeometry(r, r, d, segments).rotateX(half)
  return mesh(parent, geometry, m, x, y, z)
}
// Profile runs from the rear to the front of the part, with the axis facing the player.
function turned(parent, x, y, profile, material) {
  const geo = new T.LatheGeometry(
    profile.map(([r, z]) => new T.Vector2(r, z)),
    56,
  )
  return mesh(parent, geo.rotateX(half), material, x, y, 0)
}
const faceFont = openSync('node_modules/@fontsource-variable/outfit/files/outfit-latin-wght-normal.woff2')
function legend(parent, text, x, y, z, w, h, m, weight = 600) {
  const path = new T.ShapePath()
  const run = faceFont.getVariation({ wght: weight }).layout(text)
  let advance = 0
  for (const [i, g] of run.glyphs.entries()) {
    for (const { command, args } of g.path.commands) {
      if (command === 'closePath') path.currentPath.closePath()
      else path[command](...args.map((v, n) => (n % 2 ? v : v + advance)))
    }
    advance += run.positions[i].xAdvance
  }
  const geo = new T.ShapeGeometry(path.toShapes(), 4).center()
  geo.computeBoundingBox()
  const size = geo.boundingBox.getSize(new T.Vector3())
  geo.scale(w / size.x, h / size.y, 1)
  return mesh(parent, geo, m, x, y, z)
}

// Two rounded mouldings with a narrow parting line. Lofting the perimeter
// separately leaves real apertures in the face for the recessed thumbsticks.
const body = group('Enclosure')
const stickX = 7.11,
  stickY = -1.1
function moulding(front) {
  const sign = front ? 1 : -1,
    bevel = front ? 0.56 : 0.69
  const face = contour(18.48 - 2 * bevel, 8.1 - 2 * bevel, 1.76 - bevel)
  if (front) {
    for (const side of [-1, 1]) {
      const cut = new T.Path()
      cut.absarc(stickX * side, stickY, 1.11, 0, Math.PI * 2, true)
      face.holes.push(cut)
    }
  }
  const surface = new T.ShapeGeometry(face, 18)
  mesh(body, surface, shell, 0, 0, sign * 0.79).rotation.y = front ? 0 : Math.PI
  const points = [],
    faces = []
  const bands = 9,
    n = 18,
    stride = 4 * (n + 1)
  for (let row = 0; row <= bands; row++) {
    const a = (Math.max(0, row - 1) * half) / (bands - 1)
    const off = bevel * (1 - Math.cos(a))
    const z = sign * (row === 0 ? 0.012 : 0.79 - bevel + bevel * Math.sin(a))
    for (let i = 0; i < stride; i++) {
      const corner = Math.floor(i / (n + 1)),
        theta = half * (corner + (i % (n + 1)) / n)
      points.push(
        (corner === 0 || corner === 3 ? 1 : -1) * 7.48 + (1.76 - off) * Math.cos(theta),
        (corner < 2 ? 1 : -1) * 2.29 + (1.76 - off) * Math.sin(theta),
        z,
      )
      if (!row) continue
      const j = (row - 1) * stride + i,
        k = (row - 1) * stride + ((i + 1) % stride)
      faces.push(j, k, j + stride, k, k + stride, j + stride)
    }
  }
  const geo = new T.BufferGeometry()
  geo.setAttribute('position', new T.Float32BufferAttribute(points, 3))
  geo.setIndex(front ? faces : faces.reverse())
  geo.computeVertexNormals()
  mesh(body, geo, shell, 0, 0, 0)
}
moulding(true)
moulding(false)
box(body, 0, 0, 0, 18.452, 8.072, 0.044, 1.74, 0.007, joint)
box(body, 0, 0, 0.791, 11.91, 6.665, 0.03, 0.115, 0.012, joint)
box(body, 0, 0, 0.807, 11.86, 6.61, 0.035, 0.097, 0.014, glass)
const screen = group('Display', 0, -0.046, 0.827)
mesh(screen, new T.PlaneGeometry(10.52, (10.52 * 9) / 16), finish('LCD', 0x141419), 0, 0, 0)
disc(body, -6.315, 3.13, 0.791, 0.059, 0.017, edge)
disc(body, -6.315, 3.13, 0.803, 0.041, 0.01, cavity)

for (const side of [-1, 1]) {
  const x = side * stickX,
    y = stickY
  // Recessed dish, swivel, stem and thumb cap with a rolled edge and concave centre.
  turned(
    body,
    x,
    y,
    [
      [1.117, 0.79],
      [1.107, 0.794],
      [1.09, 0.786],
      [1.005, 0.738],
      [0.935, 0.671],
      [0.881, 0.583],
      [0.87, 0.55],
    ],
    edge,
  )
  turned(
    body,
    x,
    y,
    [
      [0.878, 0.55],
      [0.85, 0.54],
      [0.81, 0.544],
      [0.76, 0.55],
    ],
    joint,
  )
  turned(
    body,
    x,
    y,
    [
      [0.78, 0.54],
      [0.696, 0.592],
      [0.58, 0.647],
      [0.425, 0.703],
      [0.22, 0.74],
      [0, 0.749],
    ],
    grip,
  )
  disc(body, x, y, 0.784, 0.26, 0.28, cavity)
  const thumb = group(side > 0 ? 'RightStick' : 'LeftStick', x, y, 0)
  turned(
    thumb,
    0,
    0,
    [
      [0, 0.87],
      [0.52, 0.87],
      [0.62, 0.885],
      [0.67, 0.92],
      [0.701, 0.986],
      [0.703, 1.116],
      [0.69, 1.18],
      [0.662, 1.21],
      [0.622, 1.217],
      [0.609, 1.207],
    ],
    rubber,
  )
  turned(
    thumb,
    0,
    0,
    [
      [0.61, 1.208],
      [0.594, 1.213],
      [0.578, 1.196],
      [0.563, 1.192],
      [0.538, 1.179],
      [0.41, 1.163],
      [0.24, 1.145],
      [0, 1.14],
    ],
    grip,
  )
  for (let j = 0; j < 4; j++) {
    const a = j * half
    box(
      thumb,
      0.612 * Math.sin(a),
      0.612 * Math.cos(a),
      1.21,
      0.024,
      0.108,
      0.016,
      0.011,
      0.005,
      pad,
    ).rotation.z = -a
  }

  // The angled key pairs below the sticks are handed.
  const sy = -2.802
  box(body, x, sy, 0.805, 1.884, 0.63, 0.068, 0.31, 0.029, key)
  for (const dir of [-1, 1]) {
    const glyph = side === 1 ? (dir === 1 ? 'Start' : 'Select') : dir === 1 ? 'Back' : 'Home'
    const button = group(glyph, x + 0.449 * dir, sy, 0.805)
    const s = new T.Shape()
    s.moveTo(-0.35, 0.202)
    s.lineTo(0.19, 0.202)
    s.absarc(0.19, 0, 0.202, half, -half, true)
    s.lineTo(-0.35, -0.202)
    s.lineTo(-0.35, 0.202)
    function cap(m, bevel, d, z) {
      const obj = solid(button, s, d, bevel, m, 0, 0, z)
      const pos = obj.geometry.attributes.position
      for (let i = 0; i < pos.count; i++) {
        const xx = pos.getX(i),
          yy = pos.getY(i)
        if (xx < 0) pos.setX(i, xx - (0.465 * (yy * side * dir) * xx) / -0.35)
      }
      obj.geometry.computeVertexNormals()
      obj.rotation.z = dir === 1 ? 0 : Math.PI
    }
    cap(joint, 0.033, 0.076, 0.018)
    cap(key, 0.016, 0.099, 0.057)
    legend(button, glyph.toUpperCase(), 0, 0, 0.109, 0.536, 0.12, trim, 500)
  }
}

// Split the directional pad into four chamfered arms with engraved arrows.
const dpad = group('Dpad', -7.48, 1.56, 0.79)
const cross = new T.Shape()
for (let i = 0; i < 4; i++) {
  const a = i * half
  for (const [x, y] of [
    [-0.37, 0.37],
    [-0.37, 0.88],
    [-0.315, 0.954],
    [0, 0.992],
    [0.315, 0.954],
    [0.37, 0.88],
    [0.37, 0.37],
  ]) {
    const px = x * Math.cos(a) + y * Math.sin(a),
      py = -x * Math.sin(a) + y * Math.cos(a)
    if (!cross.curves.length && i === 0 && x === -0.37 && y === 0.37) cross.moveTo(px, py)
    else cross.lineTo(px, py)
  }
}
cross.closePath()
solid(dpad, cross, 0.162, 0.066, cavity, 0, 0, 0.043)
solid(dpad, cross, 0.215, 0.012, grip, 0, 0, 0.123)
for (let i = 0; i < 4; i++) {
  const arm = new T.Shape()
  arm.moveTo(0, 0.049)
  arm.lineTo(0.325, 0.384)
  arm.lineTo(0.325, 0.843)
  arm.quadraticCurveTo(0.315, 0.96, 0, 0.955)
  arm.quadraticCurveTo(-0.315, 0.96, -0.325, 0.843)
  arm.lineTo(-0.325, 0.384)
  arm.closePath()
  solid(dpad, arm, 0.116, 0.026, pad, 0, 0, 0.222).rotation.z = i * half
  const arrow = new T.Shape()
  arrow.moveTo(-0.098, 0.594)
  arrow.lineTo(0, 0.705)
  arrow.lineTo(0.098, 0.594)
  arrow.closePath()
  mesh(dpad, new T.ShapeGeometry(arrow), grip, 0, 0, 0.282).rotation.z = i * half
  box(
    dpad,
    -0.54 * Math.sin(i * half),
    0.54 * Math.cos(i * half),
    0.284,
    0.18,
    0.035,
    0.012,
    0.012,
    0.004,
    trim,
  ).rotation.z = i * half
}

const buttons = [
  ['A', 0xe93337],
  ['X', 0x334aa0],
  ['Y', 0x16a979],
  ['B', 0xffd324],
]
for (const [i, [letter, color]] of buttons.entries()) {
  const x = 7.51 + 0.855 * Math.cos(i * half),
    y = 1.59 + 0.824 * Math.sin(i * half)
  disc(body, x, y, 0.787, 0.41, 0.027, joint)
  disc(body, x, y, 0.797, 0.397, 0.039, cavity)
  const part = group('Key' + letter, x, y, 0.8)
  turned(
    part,
    0,
    0,
    [
      [0.369, 0],
      [0.376, 0.111],
      [0.375, 0.17],
      [0.367, 0.195],
      [0.343, 0.222],
      [0.289, 0.242],
      [0.21, 0.253],
      [0, 0.257],
    ],
    finish('Keycap' + letter, color, 0.26),
  )
  legend(part, letter, 0, 0, 0.259, 0.255, 0.3, paint, 680)
}

// Upper and lower edges. Positive x on the front points toward the ABXY group.
const ports = group('Ports')
function slot(top, x, z, w, h, d, r, m, y = 0) {
  const side = top ? 1 : -1
  const surface = top ? 4.05 + y : 4.05 - d * 0.43 + y * 0.16
  const obj = box(ports, x, side * surface, z, w, h, d, r, Math.min(0.018, d * 0.29, r * 0.5), m)
  obj.rotation.x = -side * half
  return obj
}
slot(true, 0, 0.065, 10.42, 1.018, 0.05, 0.465, edge)
slot(true, 0, 0.065, 10.36, 0.974, 0.052, 0.45, shell, 0.009)
for (let i = 0; i < 9; i++) {
  const x = -3.092 + i * 0.399
  slot(true, x, 0.043, 0.308, 0.598, 0.064, 0.152, joint, 0.015)
  slot(true, x, 0.043, 0.27, 0.547, 0.073, 0.133, cavity, 0.023)
}
for (const [x, w] of [
  [4.42, 1.15],
  [2.32, 2.34],
]) {
  slot(true, x, 0.052, w, 0.537, 0.055, 0.265, joint, 0.034)
  slot(true, x, 0.052, w - 0.055, 0.472, 0.131, 0.231, key, 0.078)
}
for (const [text, x] of [
  ['+', 2.98],
  ['-', 1.67],
]) {
  const obj = legend(ports, text, x, 4.198, 0.05, 0.145, text === '-' ? 0.03 : 0.145, trim)
  obj.rotation.x = -half
}
slot(true, -4.364, -0.054, 0.746, 0.347, 0.063, 0.115, joint, 0.016)
slot(true, -4.364, -0.054, 0.692, 0.304, 0.07, 0.106, steel, 0.027)
slot(true, -4.364, -0.054, 0.609, 0.238, 0.077, 0.081, cavity, 0.035)
slot(true, -4.364, -0.054, 0.487, 0.063, 0.083, 0.029, trim, 0.043)
slot(false, -4.586, 0.073, 2.32, 0.581, 0.057, 0.28, joint)
slot(false, -4.586, 0.073, 2.268, 0.542, 0.075, 0.268, shell, 0.012)
legend(ports, 'TF CARD', -4.586, -4.064, 0.073, 1.17, 0.174, trim).rotation.x = half
for (const [r, m, d] of [
  [0.284, trim, 0.042],
  [0.249, gasket, 0.059],
  [0.192, cavity, 0.079],
]) {
  disc(ports, -2.532, -4.05 + d * 0.39, 0.088, r, d, m).rotation.x = half
}
slot(false, -0.766, -0.103, 0.983, 0.412, 0.082, 0.201, edge)
slot(false, -0.766, -0.103, 0.942, 0.364, 0.093, 0.176, steel, 0.013)
slot(false, -0.766, -0.103, 0.87, 0.295, 0.115, 0.142, cavity, 0.019)
slot(false, -0.766, -0.103, 0.631, 0.084, 0.13, 0.041, trim, 0.027)
for (const side of [-1, 1]) {
  slot(false, side * 7.08, -0.246, 1.345, 0.159, 0.039, 0.077, joint, -0.002)
  slot(false, side * 7.08, -0.246, 1.299, 0.118, 0.053, 0.058, cavity)
}

// Rear intake and fasteners. The product has two rear shoulder swells
// rather than a constant thickness from the grips to the top corners.
const rear = group('Rear')
for (let col = 0; col < 14; col++) {
  for (let row = 0; row < 4; row++) {
    const x = -(0.473 + 0.344 * col + (row % 2) * 0.044)
    const y = 1.409 - 0.829 * row - (col % 2) * 0.18
    const angle = -0.681
    mesh(
      rear,
      new T.ShapeGeometry(contour(0.116, 0.837, 0.04), 1).rotateY(Math.PI),
      edge,
      x,
      y,
      -0.793,
    ).rotation.z = angle
    mesh(
      rear,
      new T.ShapeGeometry(contour(0.089, 0.801, 0.025), 1).rotateY(Math.PI),
      cavity,
      x,
      y,
      -0.795,
    ).rotation.z = angle
  }
}
for (const [text, x, w, h] of [
  ['RETROID', 3.89, 2.76, 0.515],
  ['pocket', 1.914, 1.054, 0.282],
]) {
  const obj = legend(rear, text, x, 0.056, -0.795, w, h, edge, text === 'pocket' ? 500 : 870)
  obj.geometry.applyMatrix4(new T.Matrix4().makeShear(0, 0, -0.17, 0, 0, 0))
  obj.rotation.y = Math.PI
}
for (const side of [-1, 1]) {
  for (const [x, y] of [
    [side * 5.32, 3.61],
    [side * 8.27, -2.998],
  ]) {
    disc(rear, x, y, -0.79, 0.211, 0.017, edge)
    disc(rear, x, y, -0.8, 0.143, 0.024, joint)
    disc(rear, x, y, -0.815, 0.114, 0.016, trim)
    disc(rear, x, y, -0.826, 0.07, 0.022, cavity, 6)
  }
  // Surface loft from the flat back to the stepped trigger pocket.
  const grid = [],
    index = []
  const rings = [
    [0.53, 0.76, 1.4],
    [0.96, 0.827, 1.5],
    [1.33, 0.983, 1.55],
    [1.85, 1.286, 1.57],
    [2.38, 1.509, 1.601],
    [2.93, 1.648, 1.626],
    [3.34, 1.65, 1.58],
    [3.52, 1.571, 1.48],
    [3.62, 0.68, 1.4],
  ]
  const slices = 26
  rings.forEach(([y, depth, r], row) => {
    for (let col = 0; col <= slices; col++) {
      const t = (col * 2) / slices - 1
      const h = Math.max(0, 1 - t * t)
      grid.push(side * (7.37 + t * r), y, -0.683 - (depth - 0.683) * h ** 0.51)
      if (col === 0 || row === 0) continue
      const p = row * (slices + 1) + col
      index.push(p - slices - 2, p - 1, p, p - slices - 2, p, p - slices - 1)
    }
  })
  const geometry = new T.BufferGeometry()
  geometry.setAttribute('position', new T.Float32BufferAttribute(grid, 3))
  geometry.setIndex(side > 0 ? index : index.reverse())
  geometry.computeVertexNormals()
  mesh(rear, geometry, shell, 0, 0, 0)
  const shoulder = group(side > 0 ? 'RightShoulder' : 'LeftShoulder')
  function bumper(mat, offset, z, depth) {
    const shape = new T.Shape()
    shape.moveTo(6.103, 4.108 + offset)
    shape.lineTo(7.497, 4.108 + offset)
    shape.absarc(7.497, 2.36, 1.748 + offset, half, 0.295, true)
    shape.lineTo(8.363, 3.096)
    shape.lineTo(7.36, 3.725)
    shape.lineTo(6.103, 3.799)
    shape.closePath()
    const obj = solid(shoulder, shape, depth, 0.061, mat, 0, 0, z)
    obj.position.x = -0.041 * side
    obj.scale.x = side
  }
  bumper(joint, -0.058, -0.038, 0.686)
  bumper(key, 0.05, 0.061, 0.518)
  // A curved trigger pad, narrow at the pivot, flared on the rear.
  const trigger = new T.Shape()
  trigger.moveTo(5.96, -0.395)
  trigger.lineTo(8.911, -0.395)
  trigger.quadraticCurveTo(8.801, -1.261, 7.89, -1.743)
  trigger.bezierCurveTo(6.606, -2.229, 6.063, -1.45, 5.96, -0.395)
  trigger.closePath()
  const k = solid(shoulder, trigger, 0.858, 0.055, shell, 0, 3.634, 0)
  const p = k.geometry.attributes.position
  for (let n = 0; n < p.count; n++) {
    const localY = p.getY(n),
      localZ = p.getZ(n)
    const taper = Math.max(0, -localY - 0.45)
    p.setXYZ(n, p.getX(n), localZ * (1 - taper * 0.49) + taper * 0.252, -localY)
  }
  k.geometry.scale(-1, 1, -1)
  k.geometry.computeVertexNormals()
  k.scale.x = -side
  const prefix = side === 1 ? 'R' : 'L'
  for (const [keyNumber, y, z] of [
    [1, 4.222, 0.058],
    [2, 4.136, -1.003],
  ]) {
    const obj = legend(shoulder, prefix + keyNumber, 7.23 * side, y, z, 0.348, 0.192, trim)
    obj.rotation.x = -half
    obj.rotation.z = 0
  }
}

// Batch the stationary parts of each control by finish. Only the LCD needs UVs.
for (const part of model.children) {
  if (part === screen) continue
  const buckets = new Map()
  for (const obj of part.children) {
    obj.updateMatrix()
    const g = obj.geometry.index ? obj.geometry.toNonIndexed() : obj.geometry
    g.deleteAttribute('uv')
    g.applyMatrix4(obj.matrix)
    if (obj.matrix.determinant() < 0) {
      for (const attr of [g.attributes.position, g.attributes.normal]) {
        for (let i = 0; i < attr.count; i += 3) {
          const v = new T.Vector3().fromBufferAttribute(attr, i + 1)
          attr.copyAt(i + 1, attr, i + 2)
          attr.setXYZ(i + 2, v.x, v.y, v.z)
        }
      }
    }
    if (!buckets.has(obj.material)) buckets.set(obj.material, [])
    buckets.get(obj.material).push(g)
  }
  part.clear()
  for (const [mat, geometries] of buckets) {
    part.add(new T.Mesh(mergeVertices(mergeGeometries(geometries)), mat))
  }
}

// GLTFExporter reads its binary buffers through the browser FileReader API.
globalThis.FileReader ??= class {
  async readAsArrayBuffer(blob) {
    this.result = await blob.arrayBuffer()
    this.onloadend()
  }
}
const temp = mkdtempSync(join(tmpdir(), 'rp4pro-'))
try {
  const raw = join(temp, 'model.glb')
  const binary = await new GLTFExporter().parseAsync(model, { binary: true })
  writeFileSync(raw, new Uint8Array(binary))
  // Keep the controls and display addressable. No external decoder required.
  execFileSync(
    process.execPath,
    [
      'node_modules/gltfpack/cli.js',
      '-i',
      raw,
      '-o',
      'public/retroid-pocket-4-pro.glb',
      '-kn',
      '-km',
      '-kv',
      '-vp',
      '16',
      '-vt',
      '16',
      '-v',
    ],
    { stdio: 'inherit' },
  )
} finally {
  rmSync(temp, { recursive: true, force: true })
}
