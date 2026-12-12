// Home hero background: a 3D dot field (Three.js) that waves and tilts toward the pointer.
import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.min.js";

const cv = document.querySelector("canvas.em-hero-dots");
let renderer;
try { renderer = cv && new THREE.WebGLRenderer({ canvas: cv, alpha: true, antialias: true }); } catch (e) { /* no WebGL: plain hero */ }

if (renderer) {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(50, 1, 0.1, 100);
  const COLS = 70, ROWS = 40, GAP = 0.45;
  const pos = new Float32Array(COLS * ROWS * 3), col = new Float32Array(COLS * ROWS * 3);
  const lime = new THREE.Color("#c6f432"), dim = new THREE.Color("#4a4f5c");
  for (let i = 0; i < COLS * ROWS; i++) {
    pos[i * 3] = ((i % COLS) - (COLS - 1) / 2) * GAP;
    pos[i * 3 + 2] = (Math.floor(i / COLS) - (ROWS - 1) / 2) * GAP;
    (Math.random() < 0.05 ? lime : dim).toArray(col, i * 3);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
  scene.add(new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.07, vertexColors: true })));

  let px = 0, py = 0, visible = true, frame = 0;
  const draw = (t = 0) => {
    for (let i = 0; i < COLS * ROWS; i++) {
      const x = pos[i * 3], z = pos[i * 3 + 2];
      pos[i * 3 + 1] = Math.sin(x * 0.7 + t / 1100) * 0.35 + Math.cos(z * 0.9 + t / 1500) * 0.35;
    }
    geo.attributes.position.needsUpdate = true;
    camera.position.x += (px * 2 - camera.position.x) * 0.04;
    camera.position.y += (4 - py * 1.5 - camera.position.y) * 0.04;
    camera.lookAt(0, 0, 0);
    renderer.render(scene, camera);
  };
  const loop = (t) => { draw(t); frame = visible ? requestAnimationFrame(loop) : 0; };

  camera.position.set(0, 4, 9);
  new ResizeObserver(() => {
    const w = cv.clientWidth, h = cv.clientHeight;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    draw(performance.now());
  }).observe(cv);

  if (!still) {
    cv.parentElement.addEventListener("pointermove", (e) => {
      const r = cv.getBoundingClientRect();
      px = (e.clientX - r.left) / r.width - 0.5;
      py = (e.clientY - r.top) / r.height - 0.5;
    });
    cv.parentElement.addEventListener("pointerleave", () => (px = py = 0));
    new IntersectionObserver(([en]) => {
      visible = en.isIntersecting;
      if (visible && !frame) frame = requestAnimationFrame(loop);
    }).observe(cv);
  }
}
