// Shrinks the raw Blender exports for the web: simplify hair, quantize, compress.
// node tools/pack_models.mjs <work dir>   (expects cast/walter_raw.glb, cast/vivian_raw.glb, set/set_raw.glb)
import { NodeIO } from '@gltf-transform/core'
import { EXTMeshoptCompression, KHRMeshQuantization, KHRMaterialsEmissiveStrength } from '@gltf-transform/extensions'
import { weld, simplifyPrimitive, quantize, reorder, dedup, prune } from '@gltf-transform/functions'
import { MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer'
import fs from 'node:fs'
const W = process.argv[2] || 'work'; await MeshoptEncoder.ready; await MeshoptSimplifier.ready
const io = new NodeIO().registerExtensions([EXTMeshoptCompression, KHRMeshQuantization, KHRMaterialsEmissiveStrength]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder })
async function pack(src, dst, { cast }) {
  const d = await io.read(src)
  await d.transform(dedup(), weld())
  for (const n of d.getRoot().listNodes()) {
    const m = n.getMesh(); if (!m) continue
    if (cast && n.getName().startsWith('hair~')) for (const p of m.listPrimitives()) simplifyPrimitive(p, { simplifier: MeshoptSimplifier, ratio: .5, error: .004 })
  }
  let tri = 0; for (const m of d.getRoot().listMeshes()) for (const p of m.listPrimitives()) tri += p.getIndices().getCount() / 3
  await d.transform(prune({ keepAttributes: true }), reorder({ encoder: MeshoptEncoder }), quantize({ quantizePosition: cast ? 14 : 16, quantizeNormal: 8, quantizeTexcoord: 16 }))
  d.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER })
  await io.write(dst, d); console.log(dst, Math.round(tri), 'triangles', (fs.statSync(dst).size / 1e6).toFixed(2), 'MB')
}
const A = 'broadcast/assets/'
await pack(`${W}/cast/walter_raw.glb`, A + 'walter.glb', { cast: true })
await pack(`${W}/cast/vivian_raw.glb`, A + 'vivian.glb', { cast: true })
if (fs.existsSync(`${W}/set/set_raw.glb`)) await pack(`${W}/set/set_raw.glb`, A + 'set.glb', { cast: false })
