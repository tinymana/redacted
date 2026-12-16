// The bunker, the light and the cameras.
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js'
export const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z)
export const phone = typeof navigator !== 'undefined' && (/iPhone|iPad|Android/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.userAgent)))
const b = (x, y, z) => V(x, z, -y)                                        // Blender's axes to the web's
// The same look as the Blender file: AgX with its medium high contrast setting
{ const cc = THREE.ShaderChunk, m = 'color = agxDefaultContrastApprox( color );'; if (!cc.tonemapping_pars_fragment.includes(m)) console.warn('AgX patch point missing')
  cc.tonemapping_pars_fragment = cc.tonemapping_pars_fragment.replace(m, m + '\n color = pow(max(color, vec3(0.)), vec3(1.27)); float lk = dot(color, vec3(.2126, .7152, .0722)); color = max(vec3(0.), lk + 1.22 * (color - lk));') }
const NOISE = `
float h31(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fb(vec3 p){return (vn(p)+.5*vn(p*2.03+7.1))/1.5;}`
/** Felt, wool and yarn: fine grain in color and surface, fading out before it can shimmer. */
export function cloth(m, mesh, { scale = 95, bump = 1, mottle = .34, fuzz = .1 } = {}) {
  mesh.updateMatrix(); const loc = mesh.matrix.clone()
  m.onBeforeCompile = s => { s.uniforms.uLoc = { value: loc }
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform mat4 uLoc;varying vec3 vObj;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvObj=(uLoc*vec4(position,1.)).xyz;')
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vObj;' + NOISE + 'float gn,fd;')
      .replace('#include <color_fragment>', `#include <color_fragment>\nvec3 q=vObj*${scale.toFixed(1)};fd=1.-smoothstep(.35,1.5,length(fwidth(q)));gn=fb(q);float big=fb(vObj*9.);diffuseColor.rgb*=1.+${mottle.toFixed(2)}*((gn-.5)*1.7*max(fd,.12)+(big-.5)*.5);`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>\nif(fd>.01){vec3 o=vec3(.4,0,0);vec3 g=vec3(fb(q+o.xyy)-gn,fb(q+o.yxy)-gn,fb(q+o.yyx)-gn)*${(bump * 1.25).toFixed(2)};vec3 gv=normalMatrix0(g);normal=normalize(normal-fd*(gv-dot(gv,normal)*normal));}`)
      .replace('void main() {', 'uniform mat3 uNm;vec3 normalMatrix0(vec3 g){return uNm*g;}\nvoid main() {')
      .replace('#include <opaque_fragment>', `float rim=pow(1.-saturate(dot(normal,normalize(vViewPosition))),3.);outgoingLight+=diffuseColor.rgb*rim*${fuzz.toFixed(2)}*(reflectedLight.directDiffuse+reflectedLight.indirectDiffuse)*8.;\n#include <opaque_fragment>`)
    s.uniforms.uNm = { value: mesh.userData.nm = new THREE.Matrix3() } }
  mesh.onBeforeRender = (r, sc, cam) => { if (mesh.userData.nm) mesh.userData.nm.setFromMatrix4(_m.multiplyMatrices(cam.matrixWorldInverse, mesh.parent.matrixWorld)) }
  m.customProgramCacheKey = () => 'cloth' + scale + bump + mottle + fuzz; return m
}
const _m = new THREE.Matrix4()
export const loader = () => { const l = new GLTFLoader(); l.setMeshoptDecoder(MeshoptDecoder); return l }
// Lens and place for every camera. The first eight come from the Blender file.
const fov = lens => 2 * Math.atan(18 / lens * 9 / 16) * 180 / Math.PI
const C = (p, t, lens, p2, t2) => ({ p: b(...p), t: b(...t), fov: fov(lens), p2: p2 && b(...p2), t2: t2 && b(...t2) })
const at = (p, d, k) => p.map((x, i) => x + d[i] * k)
const W_ = [.313, -4.06, 3.303], V_ = [-.313, -4.06, 3.303], Wd = [-.305, .949, -.085], Vd = [.305, .949, -.085]
export const CAMS = {
  wide: C([.0, -10.27, 3.284], [0, 0, 2.84], 31.6, [.35, -9.75, 3.3], [0, 0, 2.86]),
  two: C([0, -8.4, 3.418], [0, 0, 2.5], 42, [0, -8.05, 3.39], [0, 0, 2.52]),
  walter: C([.4, -4.5, 3.3], [-.98, 0, 2.98], 43, [.38, -4.35, 3.3], [-.98, 0, 2.98]), vivian: C([-.4, -4.5, 3.36], [.98, 0, 3.08], 41, [-.38, -4.35, 3.36], [.98, 0, 3.08]),
  walterReact: C([.95, -3.7, 3.25], [-1.02, 0, 3.08], 45), vivianReact: C([-.95, -3.7, 3.3], [1.02, 0, 3.18], 43),
  pushW: C([-.55, -4.7, 3.22], [-1.0, 0, 2.94], 42, [-.66, -3.85, 3.22], [-1.0, 0, 3.06]), pushV: C([.55, -4.7, 3.22], [1.0, 0, 3.04], 40, [.66, -3.85, 3.24], [1.0, 0, 3.16]),
  screenA: C([-1.9, -5.4, 3.2], [-2.2, 1, 2.98], 46, [-2.2, -4.5, 3.15], [-2.45, 1, 2.98]), screenB: C([1.9, -5.4, 3.2], [2.2, 1, 2.98], 46, [2.2, -4.5, 3.15], [2.45, 1, 2.98]),
  ots: C([2.35, -3.1, 3.42], [-1.1, -.2, 3.02], 40, [2.2, -3.0, 3.4], [-1.1, -.2, 3.04]),
  wall: C([0, -9.3, 3.9], [0, 1, 3.0], 36, [0, -8.9, 3.75], [0, 1, 3.0]), archive: C([-.35, 3.75, 3.35], [.1, 8, 3.0], 24, [.15, 4.15, 3.3], [.1, 8, 2.95]),
  table: C([.35, -2.38, 5.19], [.15, -1.6, 2.85], 37, [.1, -2.38, 5.1], [.05, -1.6, 2.75]), tape: C([.25, -3.5, 2.75], [0, -1.49, 1.84], 58, [.0, -3.2, 2.7], [0, -1.49, 1.84]),
}
CAMS.split = CAMS.two; CAMS.document = CAMS.two
export async function buildStage(canvas, base) {
  const R = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: !!window.__film }); R.toneMapping = THREE.AgXToneMapping; R.toneMappingExposure = 1
  R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFShadowMap
  const scene = new THREE.Scene(); scene.background = new THREE.Color(.004, .007, .012)
  const [g, bake] = await Promise.all([loader().loadAsync(base + 'assets/set.glb'), new THREE.TextureLoader().loadAsync(base + (phone ? 'assets/set_light_small.webp' : 'assets/set_light.webp'))])
  bake.flipY = false; bake.colorSpace = THREE.NoColorSpace; bake.anisotropy = 8
  const screens = {}, reels = []
  g.scene.traverse(o => { if (!o.isMesh) return; const src = o.material, top = (function up(n) { return /^(SET|GLOW|REEL|SCREEN|Display)/.test(n.name) || !n.parent ? n : up(n.parent) })(o).name
    if (top.startsWith('SET')) { const m = new THREE.MeshStandardMaterial({ color: src.color, roughness: src.roughness, metalness: src.metalness, map: bake })
      m.onBeforeCompile = s => { s.fragmentShader = s.fragmentShader.replace('#include <map_fragment>', 'vec3 baked=pow(texture2D(map,vMapUv).rgb,vec3(2.4))*BAKE_MAX;'.replace('BAKE_MAX', (4).toFixed(1))).replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.directDiffuse=baked;reflectedLight.indirectDiffuse=vec3(0.);') }
      o.material = m; o.receiveShadow = false
    } else if (top.startsWith('GLOW')) { const k = src.emissiveIntensity || 1; o.material = new THREE.MeshBasicMaterial({ color: src.emissive.clone().multiplyScalar(k) }); o.userData.glow = src.name; o.userData.c = o.material.color.clone() }
    else if (top.startsWith('REEL')) { o.material = new THREE.MeshStandardMaterial({ color: src.color, roughness: src.roughness, metalness: src.metalness, envMapIntensity: 1.4 }) }
    else { const k = /B$/.test(top) ? 'B' : 'A'; o.material = new THREE.MeshBasicMaterial({ color: 0x010304 }); screens[k] = o } })
  g.scene.children.slice().forEach(n => { if (/^REEL/.test(n.name)) { n.userData.q = n.quaternion.clone(); reels.push(n) } }); scene.add(g.scene)
  // Lamps, at the strength Blender gives them (watts to candela)
  const spot = (E, c, p, t, { a = 1.05, pen = 1, sh = 0, area = 1, reach = 14 } = {}) => { const l = new THREE.SpotLight(new THREE.Color(...c), E / (area ? Math.PI : 4 * Math.PI), 0, a, pen, 2); l.position.copy(b(...p)); l.target.position.copy(b(...t)); scene.add(l, l.target)
    if (sh && (!phone || sh > 1)) { l.castShadow = true; l.shadow.mapSize.setScalar(phone ? 1024 : 2048); l.shadow.camera.near = .6; l.shadow.camera.far = reach; l.shadow.bias = -.0006; l.shadow.normalBias = .018; l.shadow.radius = 5 } return l }
  const w = [-1, 0, 3], v = [1, 0, 3], warm = [1, .75, .52], cyan = [.27, .73, 1]
  spot(151, warm, [-1.51, -3.67, 4.63], at([-1.51, -3.67, 4.63], [.52, .76, -.39], 4), { sh: 2 }); spot(151, warm, [1.51, -3.67, 4.63], at([1.51, -3.67, 4.63], [-.52, .76, -.39], 4), { sh: 2 })
  spot(202, cyan, [-1.84, .84, 4.87], at([-1.84, .84, 4.87], [.41, -.41, -.81], 3), { sh: 1, a: 1.2 }); spot(202, cyan, [1.84, .84, 4.87], at([1.84, .84, 4.87], [-.41, -.41, -.81], 3), { sh: 1, a: 1.2 })
  spot(115, [.55, .82, 1], [0, -.3, 5.65], [0, -.2, 2], { a: 1.2, sh: 1 }); spot(47, [.37, .57, .72], [0, -4, 1.17], [0, 0, 1.9], { a: 1.25 })
  const rear = spot(1220, [1, .69, .41], [0, 6.34, 4.71], [0, 6.9, 1], { a: .79, pen: .6, area: 0 })
  // Reflections and fill: a cube photo of the lit room with the lamps in it
  const lamps = new THREE.Group(), quad = (E, c, p, d, W = 1, H = .25) => { const o = new THREE.Mesh(new THREE.PlaneGeometry(W, H), new THREE.MeshBasicMaterial({ color: new THREE.Color(...c).multiplyScalar(E / (W * H * Math.PI) * .16), side: 2 })); o.position.copy(b(...p)); o.lookAt(b(...at(p, d, 1))); lamps.add(o) }
  quad(151, warm, [-1.51, -3.67, 4.63], [.52, .76, -.39], 2.4); quad(151, warm, [1.51, -3.67, 4.63], [-.52, .76, -.39], 2.4); quad(115, [.55, .82, 1], [0, -.3, 5.65], [0, .06, -1], 2.5); quad(47, [.37, .57, .72], [0, -4, 1.17], [0, .98, .18], 3); quad(202, cyan, [-1.84, .84, 4.87], [.41, -.41, -.81], 1.2); quad(202, cyan, [1.84, .84, 4.87], [-.41, -.41, -.81], 1.2)
  scene.add(lamps); const rt = new THREE.WebGLCubeRenderTarget(128, { type: THREE.HalfFloatType }), cc = new THREE.CubeCamera(.05, 40, rt); cc.position.copy(b(0, -1.6, 3.0)); const tm = R.toneMapping; R.toneMapping = THREE.NoToneMapping; cc.update(R, scene); R.toneMapping = tm
  const pm = new THREE.PMREMGenerator(R); scene.environment = pm.fromCubemap(rt.texture).texture; scene.remove(lamps); rt.dispose()
  const cam = new THREE.PerspectiveCamera(30, 16 / 9, .1, 60), _p = V(), _t = V()
  const glows = []; g.scene.traverse(o => o.userData.glow && glows.push(o))
  const setShot = (s, t) => { const c = CAMS[s.cam] || CAMS.two, u = Math.min(1, Math.max(0, (t - s.s) / Math.max(1, s.e - s.s))), e = s.cam.startsWith('push') ? u * u * (3 - 2 * u) : u
    _p.copy(c.p); _t.copy(c.t); if (c.p2) { _p.lerp(c.p2, e); _t.lerp(c.t2, e) } _p.x += .006 * Math.sin(t * .61); _p.y += .005 * Math.sin(t * .83 + 1); cam.position.copy(_p); cam.lookAt(_t); cam.fov = c.fov; cam.updateProjectionMatrix() }
  const dress = t => { reels.forEach((r, i) => { r.quaternion.copy(r.userData.q); r.rotateY(-t * (i ? 1.5 : 1.25)) }) // reels turn about their own spindle
    for (const o of glows) { const f = o.userData.glow === 'LCD' ? .85 + .15 * Math.sin(t * 2.1 + Math.sin(t * .7) * 3) : o.userData.glow === 'LED' ? (t % 1.6 < 1.1 ? 1 : .35) : 1; o.material.color.copy(o.userData.c).multiplyScalar(f) } }
  const tex = {}
  const setScreen = (k, cv) => { const m = screens[k]; if (!m) return; if (!cv) { m.material.map = null; m.material.color.set(0x010304); m.material.needsUpdate = true; return }
    if (!tex[k]) { const x = tex[k] = new THREE.CanvasTexture(cv); x.colorSpace = THREE.SRGBColorSpace; x.flipY = false; x.anisotropy = 8 } tex[k].image = cv; tex[k].needsUpdate = true; if (m.material.map !== tex[k]) { m.material.map = tex[k]; m.material.needsUpdate = true } m.material.color.setScalar(.62) }
  const render = (shot, t, w, h) => { R.setScissorTest(false); R.setViewport(0, 0, w, h)
    if (shot.cam === 'split') { R.setScissorTest(true); const hw = Math.floor(w / 2), gap = Math.max(1, Math.round(w * .003)); for (const [k, x] of [['walter', 0], ['vivian', hw + gap]]) { setShot({ ...shot, cam: k }, t); cam.aspect = (hw - gap) / h; cam.fov = CAMS[k].fov * 1.16; cam.updateProjectionMatrix(); R.setViewport(x, 0, hw - gap, h); R.setScissor(x, 0, hw - gap, h); R.render(scene, cam) } R.setScissorTest(false); cam.aspect = w / h; return }
    setShot(shot, t); cam.aspect = w / h; cam.updateProjectionMatrix(); R.render(scene, cam) }
  return { THREE, R, scene, cam, render, dress, setScreen, rear, screens }
}
