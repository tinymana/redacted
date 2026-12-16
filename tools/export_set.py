"""Turns the Blender bunker into a web set: one mesh with Cycles lighting baked in, plus the moving reels and the two screens.
   pip install bpy   then:   python tools/export_set.py REDACTED_Interview.blend work_dir [texture size] [samples]"""
import bpy, sys, os, time, math
src, out = sys.argv[1], sys.argv[2]
SIZE = int(sys.argv[3]) if len(sys.argv) > 3 else 4096
SPP = int(sys.argv[4]) if len(sys.argv) > 4 else 48
os.makedirs(out, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(src), use_scripts=False)
S = bpy.context.scene
S.frame_set(105)                      # the frame the scene was lit at, with the rear room light on
CAST = ('Walter_Graves', 'Vivian_Cross')
GLOW = {'Cold cathode', 'LCD', 'LED', 'Lightbox', 'Reader', 'Switchable', 'Tungsten'}
def top(o):
    while o.parent: o = o.parent
    return o
def under(o, n):
    while o:
        if o.name.startswith(n): return True
        o = o.parent
    return False
def select(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
def to_mesh(obs):
    for o in obs:
        if o.data.users > 1: o.data = o.data.copy()
    select(obs); bpy.ops.object.convert(target='MESH')
    obs = list(bpy.context.selected_objects)
    for o in obs: o.animation_data_clear()
    select(obs); bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    select(obs); bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return obs
def join(obs, name):
    select(obs)
    if len(obs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name
    return o
geo = [o for o in S.objects if o.type in ('MESH', 'CURVE', 'FONT') and top(o).name not in CAST and not o.hide_render]
reels = {k: [o for o in geo if under(o, 'Reel ' + k)] for k in ('-1', '1')}
pivots = {k: bpy.data.objects['Reel ' + k].matrix_world.copy() for k in reels}
screens = [o for o in geo if o.type == 'MESH' and o.data.materials and o.data.materials[0] and o.data.materials[0].name.startswith('Source ')]
moving = set(sum(reels.values(), [])) | set(screens)
mat = lambda o: o.data.materials[0].name if o.data.materials and o.data.materials[0] else ''
glow = [o for o in geo if o not in moving and mat(o) in GLOW]
solid = [o for o in geo if o not in moving and mat(o) not in GLOW]
print('solid', len(solid), 'glow', len(glow), 'reels', [len(v) for v in reels.values()], 'screens', len(screens), flush=True)
SET = join(to_mesh(solid), 'SET')
GLO = join(to_mesh(glow), 'GLOW')
REEL = {}
for k, v in reels.items():
    o = join(to_mesh(v), 'REEL_' + ('A' if k == '-1' else 'B'))
    m = pivots[k]; o.data.transform(m.inverted() @ o.matrix_world); o.matrix_world = m; REEL[k] = o
for o in screens: o.name = 'SCREEN_' + o.data.materials[0].name[-1]
# second UV set for the light bake
select([SET])
uv = SET.data.uv_layers.new(name='LM'); SET.data.uv_layers.active = uv; uv.active_render = True
for l in [l for l in SET.data.uv_layers if l.name != 'LM']: SET.data.uv_layers.remove(l)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
t = time.time(); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0006, area_weight=0.0, scale_to_bounds=False)
bpy.ops.object.mode_set(mode='OBJECT'); print('unwrap', round(time.time() - t, 1), 's polys', len(SET.data.polygons), flush=True)
img = bpy.data.images.new('BAKE', SIZE, SIZE, float_buffer=True, alpha=False); img.colorspace_settings.name = 'Non-Color'
for m in SET.data.materials:
    n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img
    for x in m.node_tree.nodes: x.select = False
    n.select = True; m.node_tree.nodes.active = n
S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.samples = SPP; S.cycles.use_adaptive_sampling = False
S.cycles.max_bounces = 6; S.cycles.diffuse_bounces = 4; S.cycles.sample_clamp_indirect = 3
S.render.bake.margin = 6; S.render.bake.use_pass_direct = S.render.bake.use_pass_indirect = S.render.bake.use_pass_color = True
select([SET]); t = time.time(); bpy.ops.object.bake(type='DIFFUSE'); print('bake', round(time.time() - t), 's', flush=True)
import numpy as np
a = np.empty(SIZE * SIZE * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(SIZE, SIZE, 4)[..., :3]
np.save(os.path.join(out, 'bake.npy'), a[::-1].astype(np.float16))
for m in SET.data.materials: m.node_tree.nodes.remove(next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == img))
select([SET, GLO, *REEL.values(), *screens])
bpy.ops.export_scene.gltf(filepath=os.path.join(out, 'set_raw.glb'), export_format='GLB', use_selection=True, export_animations=False, export_yup=True, export_apply=False, export_normals=True, export_texcoords=True, export_materials='EXPORT', export_image_format='NONE')
print('done', flush=True)
