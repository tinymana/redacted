"""Turns a puppet from the Blender scene into a light, jointed web model. One mesh per joint and material; brows, pupils and lids move on their own.
   python tools/export_cast.py REDACTED_Interview.blend work_dir"""
import bpy, sys, os
from mathutils import Matrix, Vector
src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(src), use_scripts=False)
S = bpy.context.scene; S.frame_set(105)
def select(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
EYE = {-1: Vector((-.185, -.444, .335)), 1: Vector((.185, -.444, .335))}
base = lambda n: n.split('.')[0].strip()
for who in ('Walter_Graves', 'Vivian_Cross'):
    root = bpy.data.objects[who]
    kids = [o for o in root.children_recursive]
    # normalise joint names to Shoulder_L etc. L/R are screen left and right
    names = {}
    for o in [root] + kids:
        if o.type != 'EMPTY': continue
        b = base(o.name.replace('.-1', '').replace('.1', '') if o != root else o.name)
        b = {'Walter_Graves': 'Root', 'Vivian_Cross': 'Root'}.get(b, o.name.split('.')[0])
        side = ''
        if b not in ('Root', 'Head', 'Jaw'):
            p = o
            while p.parent and p.parent != root: p = p.parent
            side = '_L' if (root.matrix_world.inverted() @ p.matrix_world.translation).x < 0 else '_R'
        names[o.name] = b + side
    head = next(o for o in kids if names.get(o.name) == 'Head')
    def empty(n, loc):
        e = bpy.data.objects.new(n, None); S.collection.objects.link(e); e.parent = head; e.location = loc; return e
    piv = {}
    for s, t in ((-1, 'L'), (1, 'R')):
        piv['Pupil_' + t] = empty(f'{who}|Pupil_' + t, EYE[s]); piv['Brow_' + t] = empty(f'{who}|Brow_' + t, (s * .215, -.40, .62)); piv['Eye_' + t] = empty(f'{who}|Eye_' + t, EYE[s])
    bpy.context.view_layer.update()
    for e in piv.values(): names[e.name] = e.name.split('|')[1]
    geo = [o for o in kids if o.type in ('MESH', 'CURVE', 'FONT') and not o.hide_render]
    for o in geo:                                  # thinner tubes for hair: same shape, fewer triangles
        if o.data.users > 1: o.data = o.data.copy()
        if o.type == 'CURVE' and base(o.name) in ('Yarn', 'Lock'):
            o.data.bevel_resolution = min(o.data.bevel_resolution, 1); o.data.resolution_u = max(2, min(o.data.resolution_u, 5))
    select(geo); bpy.ops.object.convert(target='MESH'); geo = list(bpy.context.selected_objects)
    groups = {}
    for o in geo:
        p = o.parent; b = base(o.name); x = o.matrix_local.translation.x if abs(o.matrix_local.translation.x) > .02 else sum(v.co.x for v in o.data.vertices) / max(1, len(o.data.vertices))
        t = 'L' if x < 0 else 'R'
        if p == head and b in ('Pupil', 'Glint'): p = piv['Pupil_' + t]
        elif p == head and b == 'Brow': p = piv['Brow_' + t]
        mw = o.matrix_world.copy(); o.data.transform(p.matrix_world.inverted() @ mw); o.parent = p; o.matrix_parent_inverse = Matrix(); o.matrix_basis = Matrix()
        kind = 'hair' if o.data.materials[0].name.split('.')[0] in ('Yarn', 'Chestnut') and b in ('Yarn', 'Lock') else 'nap' if b == 'Fleece nap' else 'body'
        groups.setdefault((p, o.data.materials[0].name, kind), []).append(o)
    final = []
    for (p, m, kind), obs in groups.items():
        for o in obs:
            for u in list(o.data.uv_layers): o.data.uv_layers.remove(u)
        select(obs)
        if len(obs) > 1: bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active; o.name = f'{kind}~{m.split(".")[0]}~{names[p.name]}'; final.append(o)
    for o in [root] + kids + list(piv.values()):
        try:
            if o.type == 'EMPTY': pass
        except ReferenceError: pass
    keep = [root] + [bpy.data.objects[n] for n in names if n != root.name] + final
    root.matrix_world = Matrix()                   # the page places each host
    for n, v in list(names.items()): bpy.data.objects[n].name = 'J_' + v + ('' if who[0] == 'W' else ' ')
    bpy.context.view_layer.update(); select(keep)
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, who.split('_')[0].lower() + '_raw.glb'), export_format='GLB', use_selection=True, export_animations=False, export_yup=True, export_texcoords=False, export_materials='EXPORT', export_image_format='NONE')
    print(who, 'parts', len(final), 'polys', sum(len(o.data.polygons) for o in final), flush=True)
    for o in sorted(final, key=lambda o: -len(o.data.polygons))[:8]: print('  ', o.name, len(o.data.polygons), len(o.data.vertices))
