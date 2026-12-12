import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { Box3, Vector3 } from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'

test('standalone Pocket 4 Pro contains a 16:9 UV-mapped LCD and independently movable controls', async () => {
  const bytes = readFileSync(new URL('../public/retroid-pocket-4-pro.glb', import.meta.url))
  const { scene } = await new GLTFLoader().parseAsync(
    bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength),
    '',
  )
  const model = scene.getObjectByName('Pocket4Pro')
  const size = new Box3().setFromObject(model, true).getSize(new Vector3())
  assert.ok(Math.abs(size.x - 0.1848) < 0.001)
  assert.ok(Math.abs(size.y - 0.0826) < 0.001)
  for (const control of [
    'KeyA',
    'KeyB',
    'KeyX',
    'KeyY',
    'Dpad',
    'Start',
    'Select',
    'Home',
    'Back',
    'LeftStick',
    'RightStick',
    'LeftShoulder',
    'RightShoulder',
    'Rear',
    'Ports',
  ]) {
    assert.ok(model.getObjectByName(control), control)
  }
  const lcd = model.getObjectByName('Display').getObjectByProperty('isMesh', true)
  const dimensions = new Box3().setFromObject(lcd, true).getSize(new Vector3())
  assert.ok(Math.abs(dimensions.x / dimensions.y - 16 / 9) < 0.001)
  const { uv, position } = lcd.geometry.attributes
  assert.equal(uv.count, 4)
  for (let i = 0; i < uv.count; i++) {
    assert.equal(uv.getX(i), Number(position.getX(i) > position.getX(0)))
    assert.equal(uv.getY(i), Number(position.getY(i) > position.getY(1)))
  }
})
