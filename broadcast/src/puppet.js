// One host: joints, eyelids, arms that reach for real places.
import * as THREE from 'three'
import { loader, cloth, V, phone } from './stage.js'
const Q = () => new THREE.Quaternion(), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x))
const CLOTH = { Fleece: { scale: 78, bump: 1.1, mottle: .42, fuzz: .16 }, Nose: { scale: 78, bump: 1, mottle: .4, fuzz: .14 }, Wool: { scale: 120, bump: .8, mottle: .5, fuzz: .06 }, Tie: { scale: 130, bump: .5, mottle: .3, fuzz: .05 }, Tongue: { scale: 110, bump: .6, mottle: .3, fuzz: .05 }, Oxford: { scale: 150, bump: .35, mottle: .14, fuzz: .03 }, Yarn: { scale: 70, bump: 1, mottle: .3, fuzz: .02 }, Chestnut: { scale: 70, bump: 1, mottle: .3, fuzz: .02 } }
export const EYE = { L: [-.185, .335, .444], R: [.185, .335, .444] }, RAD = [.176, .179, .141]
export async function loadPuppet(base, who) {
  const g = await loader().loadAsync(base + `assets/${who === 'W' ? 'walter' : 'vivian'}.glb`), J = {}, root = g.scene
  root.traverse(o => { const m = /^J_(\w+?)_?$/.exec(o.name.trim().replace(/\s/g, '')); if (m) J[m[1]] = o })
  const felt = new THREE.Color()
  root.traverse(o => { if (!o.isMesh) return; const [kind, mat] = (o.name.includes('~') ? o.name : o.parent.name).split('~'); const src = o.material, m = new THREE.MeshStandardMaterial({ color: src.color, roughness: src.roughness ?? .8, metalness: src.metalness ?? 0, side: kind === 'nap' || mat === 'Mouth' ? 2 : 0 })
    if (mat === 'Fleece' && kind === 'body') felt.copy(src.color)
    if (mat === 'Chestnut') m.color.multiplyScalar(.55)
    if (mat === 'Porcelain') { m.roughness = .3 } if (mat === 'Ink' && /Pupil/.test(o.name)) m.roughness = .12
    if (kind === 'nap') { m.roughness = 1; m.color.multiplyScalar(1.12) } else if (CLOTH[mat]) cloth(m, o, CLOTH[mat])
    o.material = m; o.castShadow = kind === 'body'; o.receiveShadow = true; o.frustumCulled = false })
  root.position.set(who === 'W' ? -1.041 : 1.041, -1.075, 0); root.rotation.y = who === 'W' ? .166 : -.166
  // eyelids: felt shells that sit clear of the eye and pupil, so a blink really closes
  const lids = {}
  for (const s of ['L', 'R']) { const p = new THREE.Group(); p.position.set(...EYE[s]); p.scale.set(RAD[0] * 1.08, RAD[1] * 1.08, RAD[2] * 1.27)
    const mk = (lo) => { const gm = new THREE.SphereGeometry(1, 40, 18, 0, Math.PI * 2, 0, Math.PI / 2); const mt = new THREE.MeshStandardMaterial({ color: felt.clone().multiplyScalar(lo ? .86 : .93), roughness: .85, side: 2 }); const o = new THREE.Mesh(gm, mt); o.castShadow = o.receiveShadow = true; const n = new THREE.Group(); n.add(o); cloth(mt, o, { scale: 14, bump: .5, mottle: .42, fuzz: .1 }); p.add(n); return n }
    lids[s] = { up: mk(false), low: mk(true) }; J.Head.add(p) }
  root.updateMatrixWorld(true)
  const inv = root.matrixWorld.clone().invert(), arm = {}
  for (const s of ['L', 'R']) { const S = J['Shoulder_' + s], E = J['Elbow_' + s], W = J['Wrist_' + s], pos = o => o.getWorldPosition(V()).applyMatrix4(inv), rq = o => { const q = o.getWorldQuaternion(Q()); return root.getWorldQuaternion(Q()).invert().multiply(q) }
    arm[s] = { S, E, W, s0: pos(S), e0: pos(E), w0: pos(W), qS: rq(S), qE: rq(E), qW: rq(W), l1: pos(S).distanceTo(pos(E)), l2: pos(E).distanceTo(pos(W)) } }
  const rest = { head: J.Head.position.clone(), pupil: { L: J.Pupil_L.position.clone(), R: J.Pupil_R.position.clone() }, brow: { L: J.Brow_L.position.clone(), R: J.Brow_R.position.clone() }, q: root.quaternion.clone(), p: root.position.clone() }
  const d1 = V(), d2 = V(), n = V(), T = V(), E0 = V(), q1 = Q(), q2 = Q(), q3 = Q(), up = V(), tilt = Q(), tmp = V()
  /** Put a wrist at T (host space). hand: extra rotation of the hand. out: how far the elbow swings away from the body. */
  function reach(s, target, handQ, out, w) {
    const a = arm[s], sg = s === 'L' ? -1 : 1; T.copy(a.w0).lerp(target, w)
    // the body leans but hands stay on the desk: bring the desk point into the leaning body's space
    if (w < 1) { tmp.copy(a.w0).applyQuaternion(tilt).lerp(a.w0, w * .5); T.add(tmp.sub(a.w0).multiplyScalar(1 - w)) }
    d1.subVectors(T, a.s0); let d = d1.length(); const mx = (a.l1 + a.l2) * .985; if (d > mx) { d1.multiplyScalar(mx / d); T.copy(a.s0).add(d1); d = mx } d1.normalize()
    const c = clamp((a.l1 * a.l1 + d * d - a.l2 * a.l2) / (2 * a.l1 * d), -1, 1), sn = Math.sqrt(1 - c * c)
    n.subVectors(a.e0, a.s0); n.x += sg * out * w; n.y -= .25 * out * w; n.addScaledVector(d1, -n.dot(d1)).normalize()
    E0.copy(a.s0).addScaledVector(d1, a.l1 * c).addScaledVector(n, a.l1 * sn)
    q1.setFromUnitVectors(d2.subVectors(a.e0, a.s0).normalize(), up.subVectors(E0, a.s0).normalize()).multiply(a.qS)
    q2.setFromUnitVectors(d2.subVectors(a.w0, a.e0).normalize(), up.subVectors(T, E0).normalize()).multiply(a.qE)
    q3.copy(a.qW); if (handQ) q3.slerp(tmpQ.copy(handQ).multiply(a.qW), w)
    a.S.quaternion.copy(q1); a.E.quaternion.copy(tmpQ.copy(q1).invert().multiply(q2)); a.W.quaternion.copy(tmpQ.copy(q2).invert().multiply(q3))
  }
  const tmpQ = Q()
  function pose(p) { // p: {yaw,nod,roll,jaw,gx,gy,lid,squint,browL,browR,browTilt,lean,sway,bob,hands:{L:{t,q,w,out},R:{}}}
    J.Head.rotation.set(p.nod, p.yaw, p.roll, 'YXZ'); J.Head.position.copy(rest.head); J.Head.position.y += p.bob || 0
    J.Jaw.rotation.set(.02 + .34 * p.jaw, 0, 0)
    const body = new THREE.Euler(p.lean, p.twist || 0, p.sway, 'YXZ'); const bq = q1.setFromEuler(body).clone(); tilt.copy(bq).invert()
    root.quaternion.copy(rest.q).multiply(bq); root.position.copy(rest.p); tmp.set(0, 2.3, 0); up.copy(tmp).applyQuaternion(bq); tmp.sub(up).applyQuaternion(rest.q); root.position.add(tmp); // tip from the waist
    for (const s of ['L', 'R']) { const o = rest.pupil[s], P = J['Pupil_' + s], dx = clamp(p.gx, -1, 1) * .082, dy = clamp(p.gy, -1, 1) * .078; const drop = RAD[2] * (1 - Math.sqrt(Math.max(.2, 1 - (dx / RAD[0]) ** 2 - (dy / RAD[1]) ** 2))); P.position.set(o.x + dx, o.y + dy, o.z - drop); P.rotation.set(-dy / RAD[1] * .75, dx / RAD[0] * .75, 0)
      const b = J['Brow_' + s], r = rest.brow[s], sg = s === 'L' ? 1 : -1; b.position.set(r.x, r.y + (s === 'L' ? p.browL : p.browR) * .075, r.z - Math.max(0, s === 'L' ? p.browL : p.browR) * .02); b.rotation.z = sg * (p.browTilt || 0) * .3
      const c = clamp(Math.max(p.lid, p.squint * .42)), L = lids[s]; L.up.visible = c > .03; L.low.visible = c > .2; L.up.rotation.x = -1.35 + c * 2.62; L.low.rotation.x = Math.PI - .45 - Math.max(0, c - .2) * .55 }
    root.updateMatrixWorld(true)
    for (const s of ['L', 'R']) { const h = p.hands[s]; reach(s, h.t || arm[s].w0, h.q, h.out || 0, h.w || 0) }
  }
  return { who, root, J, arm, pose, rest }
}
