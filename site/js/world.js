// The archipelago: one island per game, built from its benchmark frame times.
import * as THREE from 'three';
import {
  terrainVert, terrainFrag, heightVert, heightFrag, waterVert, waterFrag,
  skyVert, skyFrag, seaLabelVert, seaLabelFrag,
} from './shaders.js';
import { shapeQ } from './charts.js';

const K = 0.0135;         // world units per millisecond of lateness
const QN = 65;            // quantile samples per island
const PAL = {
  paper: '#dce4e7', skyTop: '#9db3c2', horizon: '#e1e7e6', sun: '#fff0d8',
  deep: '#3d6372', shoal: '#93b6b9', foam: '#f3f5f0', sand: '#d8d0b8',
  t1: '#a3ae86', t2: '#c9a66b', t3: '#a65f3f', t4: '#6e4f45', ink: '#172633', signal: '#a8326e',
};

const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const damp = (a, b, k, dt) => a + (b - a) * (1 - Math.exp(-k * dt));
function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

export class World {
  constructor(canvas, labelsEl, data, opts = {}) {
    this.canvas = canvas;
    this.labelsEl = labelsEl;
    this.data = data;
    this.games = data.games;
    this.reduced = !!opts.reduced;
    this.onPick = opts.onPick || (() => {});
    this.onHover = opts.onHover || (() => {});
    this.mobile = matchMedia('(max-width: 820px)').matches || matchMedia('(pointer: coarse)').matches;

    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, this.mobile ? 1.5 : 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.autoClear = false;
    this.renderer = renderer;

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(34, 1, 0.1, 400);
    this.cam = { pos: new THREE.Vector3(-2, 3.2, 14), target: new THREE.Vector3(0.5, 0.2, 0), fov: 34, shift: 0 };
    this.goal = { pos: this.cam.pos.clone(), target: this.cam.target.clone(), fov: 34, shift: 0 };

    this.s = 0;                // week progress 0..1
    this.time = 0;
    this.revealT = this.reduced ? 1 : 0;
    this.ripples = [];
    this.focusId = null;
    this.hotId = null;
    this.active = true;

    this.prepareGames();
    this.layout();
    this.build();
    this.buildLabels();
    this.resize();
    this.setProgress(0, true);

    addEventListener('resize', () => { this.resize(); });
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this.last = performance.now(); });
    this.last = performance.now();
    renderer.setAnimationLoop(() => this.frame());
    window.__world = this;
  }

  // -------------------------------------------------------------- data
  prepareGames() {
    const span = this.data.span;
    this.tStart = span.start;
    this.tEnd = Math.max(span.end, span.start + 3600);
    for (const [i, g] of this.games.entries()) {
      g.row = i;
      const ks = g.keyframes || [];
      if (!ks.length) {
        // No matched runs: treat as on time, the README says where it stands.
        ks.push({ t: this.tStart, fps: g.target, q: new Array(QN).fill(-0.5) });
      }
      for (const k of ks) k.qv = shapeQ(k.q);
      g._k = ks;
      const q0 = ks[0].q;
      g.severity = q0.reduce((a, v) => a + Math.max(0, Math.min(v, 72)), 0) / QN;
    }
  }

  // Warp: equal scroll per benchmark run, with a floor so quiet nights still pass.
  setActivity(warp) { this.warp = warp; for (const g of this.games) g._k.forEach((k) => { k.s = warp.sOf(k.t); }); this.setProgress(this.s, true); }

  layout() {
    const portrait = innerHeight > innerWidth * 1.05;
    this.portrait = portrait;
    const n = this.games.length;
    const cols = portrait ? 4 : 9;
    const rows = Math.ceil(n / cols);
    const sx = 3.25, sz = 3.05;
    const cells = [];
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const x = (c - (cols - 1) / 2) * sx + (r % 2 ? sx * 0.25 : -sx * 0.25);
        const z = (r - (rows - 1) / 2) * sz;
        cells.push({ x, z, d: Math.hypot(x / (portrait ? 1.0 : 1.6), z * (portrait ? 0.55 : 1.0) + (portrait ? 0 : 0.8)) });
      }
    }
    cells.sort((a, b) => a.d - b.d);
    const order = [...this.games].sort((a, b) => b.severity - a.severity);
    const rnd = rng(1207);
    order.forEach((g, i) => {
      const cell = cells[i];
      g.x = cell.x + (rnd() - 0.5) * 0.55;
      g.z = cell.z + (rnd() - 0.5) * 0.5;
      g.seed = 1 + rnd() * 9;
    });
    const xs = this.games.map((g) => g.x), zs = this.games.map((g) => g.z);
    const pad = 2.2;
    this.bounds = { x0: Math.min(...xs) - pad, z0: Math.min(...zs) - pad, x1: Math.max(...xs) + pad, z1: Math.max(...zs) + pad };
    this.extent = { w: this.bounds.x1 - this.bounds.x0, d: this.bounds.z1 - this.bounds.z0 };
  }

  // -------------------------------------------------------------- scene
  build() {
    const c = (h) => new THREE.Color(h);
    const n = this.games.length;
    this.qData = new Float32Array(QN * n);
    this.qTex = new THREE.DataTexture(this.qData, QN, n, THREE.RedFormat, THREE.FloatType);
    this.qTex.minFilter = this.qTex.magFilter = THREE.NearestFilter;
    this.qTex.needsUpdate = true;

    const tilePx = 16 * Math.min(2, Math.max(1, Math.round(this.renderer.getPixelRatio())));
    const shared = {
      uReveal: { value: this.revealT }, uTile: { value: tilePx }, uTiles: { value: new THREE.Vector2(1, 1) },
      uPaper: { value: c(PAL.paper) }, uSkyTop: { value: c(PAL.skyTop) }, uHorizon: { value: c(PAL.horizon) },
      uSunDir: { value: new THREE.Vector3(-0.84, 0.44, -0.32).normalize() }, uSunColor: { value: c(PAL.sun) },
      uFog: { value: 0.018 }, uInk: { value: c(PAL.ink) }, uTime: { value: 0 },
    };
    this.shared = shared;

    // Sky
    const sky = new THREE.Mesh(new THREE.SphereGeometry(300, 32, 16),
      new THREE.ShaderMaterial({ vertexShader: skyVert, fragmentShader: skyFrag, uniforms: shared, side: THREE.BackSide, depthWrite: false }));
    sky.renderOrder = -1;
    this.scene.add(sky);

    // Height field for the water (top-down orthographic render of every island)
    const res = this.mobile ? 512 : 1024;
    const aspect = this.extent.w / this.extent.d;
    const rw = aspect >= 1 ? res : Math.round(res * aspect);
    const rh = aspect >= 1 ? Math.round(res / aspect) : res;
    this.heightRT = new THREE.WebGLRenderTarget(rw, rh, { type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
    const b = this.bounds;
    this.heightCam = new THREE.OrthographicCamera(b.x0, b.x1, -b.z0, -b.z1, -10, 10);
    this.heightCam.position.set(0, 5, 0);
    this.heightCam.up.set(0, 0, -1);
    this.heightCam.lookAt(0, 0, 0);
    // With up = -z, screen-up is world -z, so map top = z0 (north). The camera frustum
    // top/bottom are in view space: top = -z0? Keep explicit below.
    this.heightCam.left = b.x0; this.heightCam.right = b.x1;
    this.heightCam.top = -b.z0; this.heightCam.bottom = -b.z1;
    this.heightCam.updateProjectionMatrix();
    this.heightScene = new THREE.Scene();

    const iData = new Float32Array(4 * n);
    const islandAttr = () => new THREE.InstancedBufferAttribute(iData, 4).setUsage(THREE.DynamicDrawUsage);

    const quad = new THREE.PlaneGeometry(2.95, 2.95, 1, 1).rotateX(-Math.PI / 2);
    const hGeo = new THREE.InstancedBufferGeometry().copy(quad);
    hGeo.instanceCount = n;
    this.hAttr = islandAttr();
    hGeo.setAttribute('iData', this.hAttr);
    const hMat = new THREE.ShaderMaterial({
      vertexShader: heightVert, fragmentShader: heightFrag,
      uniforms: { uQ: { value: this.qTex }, uK: { value: K } },
      blending: THREE.CustomBlending, blendEquation: THREE.MaxEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
      depthTest: false, depthWrite: false,
    });
    const hMesh = new THREE.Mesh(hGeo, hMat);
    hMesh.frustumCulled = false;
    // Sea floor: a full quad at -0.85 (stored +1)
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(b.x1 - b.x0 + 2, b.z1 - b.z0 + 2).rotateX(-Math.PI / 2),
      new THREE.ShaderMaterial({ vertexShader: 'void main(){ gl_Position = projectionMatrix * viewMatrix * modelMatrix * vec4(position,1.0); }',
        fragmentShader: 'void main(){ gl_FragColor = vec4(0.15,0.0,0.0,1.0); }',
        blending: THREE.CustomBlending, blendEquation: THREE.MaxEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, depthTest: false, depthWrite: false }));
    floor.position.set((b.x0 + b.x1) / 2, 0, (b.z0 + b.z1) / 2);
    this.heightScene.add(floor, hMesh);
    this.heightDirty = true;

    // Islands
    const seg = this.mobile ? 84 : 132;
    const plane = new THREE.PlaneGeometry(2.95, 2.95, seg, seg).rotateX(-Math.PI / 2);
    const tGeo = new THREE.InstancedBufferGeometry().copy(plane);
    this.tData = new Float32Array(4 * n);
    this.tAttr = new THREE.InstancedBufferAttribute(this.tData, 4).setUsage(THREE.DynamicDrawUsage);
    tGeo.setAttribute('iData', this.tAttr);
    tGeo.instanceCount = 0;
    this.tGeo = tGeo;
    const tMat = new THREE.ShaderMaterial({
      vertexShader: terrainVert, fragmentShader: terrainFrag,
      uniforms: {
        ...shared, uQ: { value: this.qTex }, uK: { value: K },
        uSand: { value: c(PAL.sand) }, uT1: { value: c(PAL.t1) }, uT2: { value: c(PAL.t2) }, uT3: { value: c(PAL.t3) }, uT4: { value: c(PAL.t4) },
      },
    });
    const terrain = new THREE.Mesh(tGeo, tMat);
    terrain.frustumCulled = false;
    this.scene.add(terrain);
    // all islands always present in the height pass
    for (const g of this.games) iData.set([g.x, g.z, g.seed, g.row], g.row * 4);
    this.hAttr.needsUpdate = true;

    // Water
    this.ripU = Array.from({ length: 6 }, () => new THREE.Vector4(0, 0, -99, 0));
    const water = new THREE.Mesh(new THREE.PlaneGeometry(400, 400, 1, 1).rotateX(-Math.PI / 2),
      new THREE.ShaderMaterial({
        vertexShader: waterVert, fragmentShader: waterFrag,
        uniforms: {
          ...shared, uHeight: { value: this.heightRT.texture },
          uBounds: { value: new THREE.Vector4(b.x0, b.z0, b.x1 - b.x0, b.z1 - b.z0) },
          uSignal: { value: c(PAL.signal) }, uDeep: { value: c(PAL.deep) }, uShoal: { value: c(PAL.shoal) }, uFoam: { value: c(PAL.foam) },
          uCalm: { value: this.reduced ? 0.35 : 1 }, uRipples: { value: this.ripU }, uRing: { value: new THREE.Vector4(0, 0, 1.3, 0) },
        },
        }));
    water.frustumCulled = false;
    this.water = water;
    this.scene.add(water);

    this.buildSeaLabel();
  }

  buildSeaLabel() {
    const cv = document.createElement('canvas');
    cv.width = 2048; cv.height = 256;
    const ctx = cv.getContext('2d');
    const draw = () => {
      ctx.clearRect(0, 0, cv.width, cv.height);
      ctx.fillStyle = '#000';
      ctx.font = 'italic 300 150px Newsreader, Georgia, serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      if ('letterSpacing' in ctx) ctx.letterSpacing = '42px';
      ctx.fillText('on time', cv.width / 2, cv.height / 2);
      tex.needsUpdate = true;
    };
    const tex = new THREE.CanvasTexture(cv);
    tex.anisotropy = 8;
    draw();
    document.fonts && document.fonts.ready.then(draw);
    const w = Math.min(9, this.extent.w * 0.4);
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, w / 8).rotateX(-Math.PI / 2),
      new THREE.ShaderMaterial({
        vertexShader: seaLabelVert, fragmentShader: seaLabelFrag, transparent: true, depthWrite: false,
        uniforms: { ...this.shared, uMap: { value: tex }, uOpacity: { value: 0.3 } },
      }));
    mesh.position.set(this.portrait ? 0 : 4.5, 0.004, this.bounds.z1 + 0.9);
    if (this.portrait) { mesh.rotation.y = 0; mesh.position.z = this.bounds.z1 + 0.6; mesh.scale.setScalar(0.62); }
    this.seaLabel = mesh;
    this.scene.add(mesh);
  }

  // -------------------------------------------------------------- labels
  buildLabels() {
    this.labelsEl.textContent = '';
    for (const g of this.games) {
      const b = document.createElement('button');
      b.className = 'lbl';
      b.type = 'button';
      b.tabIndex = -1;
      b.innerHTML = `<span class="n"></span><span class="f"></span>`;
      b.querySelector('.n').textContent = g.short;
      b.addEventListener('click', () => this.onPick(g.id));
      b.addEventListener('pointerenter', () => this.onHover(g.id, true));
      b.addEventListener('pointerleave', () => this.onHover(g.id, false));
      g._lbl = b;
      g._fpsEl = b.querySelector('.f');
      this.labelsEl.appendChild(b);
    }
  }

  // -------------------------------------------------------------- time
  // s: week progress 0..1. Each game's island blends between its record runs.
  setProgress(s, force) {
    if (!force && Math.abs(s - this.s) < 1e-5) return;
    const prev = this.s;
    this.s = s;
    const w = 0.006;
    let vis = 0;
    for (const g of this.games) {
      const ks = g._k;
      const base = g.row * QN;
      const q = this.qData;
      for (let j = 0; j < QN; j++) q[base + j] = ks[0].qv[j];
      let fps = ks[0].fps;
      for (let i = 1; i < ks.length; i++) {
        const ki = ks[i];
        const a = smooth((ki.s ?? 0) - w, (ki.s ?? 0) + w, s);
        if (a <= 0) break;
        const kp = ks[i - 1];
        for (let j = 0; j < QN; j++) q[base + j] += (ki.qv[j] - kp.qv[j]) * a;
        fps += (ki.fps - kp.fps) * a;
      }
      g.fpsNow = fps;
      g.peak = Math.max(-0.09, (q[base] * K - 0.09) * 1.15);
      g.pending = s < (ks[0].s ?? 0) - w;
      if (g.peak > -0.02) { this.tData.set([g.x, g.z, g.seed, g.row], vis * 4); vis++; }
      // crossing a record that reaches the target: ripple
      if (!force) {
        for (let i = 1; i < ks.length; i++) {
          const si = ks[i].s ?? 0;
          if (prev < si && s >= si) this.ripple(g, ks[i].fps >= g.target - 0.6 ? 1 : 0.45);
        }
      }
    }
    this.tGeo.instanceCount = vis;
    this.tAttr.needsUpdate = true;
    this.qTex.needsUpdate = true;
    this.heightDirty = true;
    this.updateLabelText();
  }

  ripple(g, strength) {
    if (this.reduced) return;
    this.ripples.push({ x: g.x, z: g.z, t: this.time, w: strength });
    if (this.ripples.length > 6) this.ripples.shift();
    this.ripples.forEach((r, i) => this.ripU[i].set(r.x, r.z, r.t, r.w));
  }

  updateLabelText() {
    for (const g of this.games) {
      const f = g.fpsNow;
      const txt = g.native ? 'own rate' : f.toFixed(1) + (g.target === 30 ? '<small> /30</small>' : '');
      if (g._fpsText !== txt) { g._fpsEl.innerHTML = txt; g._fpsText = txt; }
      const sunk = g.peak <= 0.0;
      g._lbl.classList.toggle('sunk', sunk);
      g._lbl.classList.toggle('pending', !!g.pending);
      g._lbl.classList.toggle('wip', !sunk && this.s >= 0.999 && g.status === 'wip');
    }
  }

  // -------------------------------------------------------------- camera
  shot(name, opts = {}) {
    const P = this.portrait;
    const g = this.goal;
    const ext = this.extent;
    if (name === 'hero') {
      if (P) { g.pos.set(0.3, 3.4, ext.d * 0.5 + 9); g.target.set(0, 0.0, ext.d * 0.12); g.fov = 48; }
      else { g.pos.set(0.2, 3.7, ext.d * 0.5 + 6.6); g.target.set(1.4, 0.05, -0.9); g.fov = 34; }
      g.shift = P ? 0 : 0.2;
    } else if (name === 'week') {
      const s = opts.s ?? 0;
      if (P) { g.pos.set(0, 13 + 2 * s, ext.d * 0.5 + 7 - s * 4); g.target.set(0, 0, ext.d * 0.08 - s * 3); g.fov = 50; g.shift = 0; }
      else {
        const x = -3.5 + 7 * s;
        g.pos.set(x, 10.5 - s * 1.5, ext.d * 0.5 + 7.6 - s * 1.2); g.target.set(x * 0.6 + 1.6, 0, -0.6); g.fov = 36; g.shift = 0.14;
      }
    } else if (name === 'focus') {
      const f = this.games.find((x) => x.id === opts.id);
      if (!f) return;
      const h = Math.max(0.12, f.peak);
      const near = 0.75 + Math.min(1, h * 1.6) * 0.45;   // small islands get a closer look
      if (P) { g.pos.set(f.x + 0.5 * near, (2.6 + h) * near, f.z + 5.2 * near); g.target.set(f.x, h * 0.35, f.z - 0.3); g.fov = 50; g.shift = 0; }
      else { g.pos.set(f.x + 2.0 * near, (1.9 + h * 1.2) * near, f.z + 3.9 * near); g.target.set(f.x - 0.15, h * 0.4, f.z); g.fov = 36; g.shift = 0.2; }
    } else if (name === 'games') {
      if (P) { g.pos.set(0, 19, ext.d * 0.5 + 6); g.target.set(0, 0, 0); g.fov = 50; g.shift = 0; }
      else { g.pos.set(0, 15, ext.d * 0.5 + 9.5); g.target.set(0, 0, -0.4); g.fov = 34; g.shift = 0.27; }
      const f = opts.id && this.games.find((x) => x.id === opts.id);
      if (f && !P) { g.pos.lerp(new THREE.Vector3(f.x + 1.5, 5.2, f.z + 7.6), 0.55); g.target.lerp(new THREE.Vector3(f.x, 0.2, f.z), 0.65); }
    }
    if (this.reduced || opts.jump) this.snap();
  }

  snap() {
    this.cam.pos.copy(this.goal.pos); this.cam.target.copy(this.goal.target);
    this.cam.fov = this.goal.fov; this.cam.shift = this.goal.shift;
  }

  highlight(id) {
    this.hotId = id;
    for (const g of this.games) g._lbl.classList.toggle('hot', g.id === id);
    const ring = this.water.material.uniforms.uRing.value;
    const f = id && this.games.find((x) => x.id === id);
    if (f) ring.set(f.x, f.z, 1.48, 1); else ring.w = 0;
  }

  setLabelMode(mode) {
    this.labelsEl.classList.toggle('hidden', mode === 'hidden');
    this.labelsEl.classList.toggle('quiet', mode === 'quiet');
  }

  setActive(on) { this.active = on; if (on) this.last = performance.now(); }

  startReveal() { this.revealStart = performance.now(); }

  // -------------------------------------------------------------- loop
  resize() {
    const w = innerWidth, h = innerHeight;
    this.w = w; this.h = h;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    const pr = this.renderer.getPixelRatio();
    const tile = this.shared.uTile.value;
    this.shared.uTiles.value.set(Math.ceil((w * pr) / tile), Math.ceil((h * pr) / tile));
    const portrait = h > w * 1.05;
    if (portrait !== this.portrait && this.qTex) {
      // re-lay the archipelago for the new orientation
      this.layout();
      const iData = this.hAttr.array;
      for (const g of this.games) iData.set([g.x, g.z, g.seed, g.row], g.row * 4);
      this.hAttr.needsUpdate = true;
      const b = this.bounds;
      Object.assign(this.heightCam, { left: b.x0, right: b.x1, top: -b.z0, bottom: -b.z1 });
      this.heightCam.updateProjectionMatrix();
      this.water.material.uniforms.uBounds.value.set(b.x0, b.z0, b.x1 - b.x0, b.z1 - b.z0);
      this.seaLabel.position.set(this.portrait ? 0 : 4.5, 0.004, b.z1 + (this.portrait ? 0.6 : 0.9));
      this.seaLabel.scale.setScalar(this.portrait ? 0.62 : 1);
      this.setProgress(this.s, true);
      this.shot(this.lastShot || 'hero', { jump: true });
    }
  }

  frame() {
    const now = performance.now();
    const dt = Math.min(0.05, (now - this.last) / 1000);
    this.last = now;
    if (!this.active || document.hidden) return;
    this.time += this.reduced ? 0 : dt;
    this.shared.uTime.value = this.time;

    if (this.revealStart !== undefined && this.revealT < 1) {
      this.revealT = Math.min(1, (now - this.revealStart) / 1500);
      const e = this.revealT;
      this.shared.uReveal.value = e < 1 ? 1 - Math.pow(1 - e, 2.2) : 1;
    }

    // camera
    const k = 2.0;
    const c = this.cam, g = this.goal;
    c.pos.x = damp(c.pos.x, g.pos.x, k, dt); c.pos.y = damp(c.pos.y, g.pos.y, k, dt); c.pos.z = damp(c.pos.z, g.pos.z, k, dt);
    c.target.x = damp(c.target.x, g.target.x, k * 1.2, dt); c.target.y = damp(c.target.y, g.target.y, k * 1.2, dt); c.target.z = damp(c.target.z, g.target.z, k * 1.2, dt);
    c.fov = damp(c.fov, g.fov, k, dt);
    c.shift = damp(c.shift, g.shift, k, dt);
    const drift = this.reduced ? 0 : 1;
    const cam = this.camera;
    cam.position.set(c.pos.x + Math.sin(this.time * 0.07) * 0.45 * drift, c.pos.y + Math.sin(this.time * 0.11) * 0.08 * drift, c.pos.z);
    cam.fov = c.fov;
    cam.lookAt(c.target);
    if (Math.abs(c.shift) > 0.002) cam.setViewOffset(this.w, this.h, -c.shift * this.w, 0, this.w, this.h);
    else cam.clearViewOffset();
    cam.updateProjectionMatrix();

    const r = this.renderer;
    if (this.heightDirty) {
      r.setRenderTarget(this.heightRT);
      r.setClearColor(0x000000, 1);
      r.clear(true, false, false);
      r.render(this.heightScene, this.heightCam);
      r.setRenderTarget(null);
      this.heightDirty = false;
    }
    r.setClearColor(PAL.paper, 1);
    r.clear(true, true, false);
    r.render(this.scene, cam);
    this.placeLabels();
  }

  setAvoid(rects) { this.avoid = rects; }

  placeLabels() {
    const v = new THREE.Vector3();
    const avoid = this.avoid || [];
    const w = this.w, h = this.h;
    const camPos = this.camera.position;
    for (const g of this.games) {
      v.set(g.x, Math.max(0.02, g.peak) + 0.06, g.z);
      const dist = v.distanceTo(camPos);
      v.project(this.camera);
      const el = g._lbl;
      if (v.z > 1 || v.x < -1.2 || v.x > 1.2 || v.y < -1.2 || v.y > 1.2 || dist > 60) {
        if (!g._off) { el.style.transform = 'translate3d(-9999px,0,0)'; g._off = true; }
        continue;
      }
      g._off = false;
      const x = (v.x * 0.5 + 0.5) * w, y = (-v.y * 0.5 + 0.5) * h;
      const blocked = avoid.some((r) => x > r.left - 40 && x < r.right + 40 && y > r.top - 8 && y < r.bottom + 34);
      if (blocked !== g._blocked) { el.style.opacity = blocked ? '0' : ''; el.style.pointerEvents = blocked ? 'none' : ''; g._blocked = blocked; }
      const s = Math.max(0.72, Math.min(1.12, 16 / dist));
      el.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) translate(-50%, -100%) scale(${s.toFixed(3)})`;
      el.style.zIndex = String(1000 - Math.round(dist * 10));
    }
  }
}
