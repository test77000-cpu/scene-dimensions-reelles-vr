# Précalcul de l'éclairage de la caserne dans Blender (Cycles).
# Entrée : bakescene.glb, exporté depuis la page (surfaces fixes avec leurs coordonnées « uv1 », et les obstacles qui portent ombre).
# Sorties : lm-atlas.jpg (murs, toits, objets) et lm-ground.jpg (le sol vu de dessus).
# Lancer : python bake_light.py -- bakescene.glb dossier_sortie [échantillons] [taille_atlas] [taille_sol]
import bpy, sys, math, time
import numpy as np
from mathutils import Vector

a = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = a[0], a[1]
SAMPLES = int(a[2]) if len(a) > 2 else 128
SA = int(a[3]) if len(a) > 3 else 4096
SG = int(a[4]) if len(a) > 4 else 2048
GX0, GX1, GZ0, GZ1 = -125, 125, -125, 170        # emprise de lm-ground (mètres du plan), comme LM dans la page
GAIN, L_LIT = 2.0, 1.1                            # la page multiplie par GAIN ; un sol au soleil vaut L_LIT
WB = np.array([1.0, .975, .92], np.float32)       # lumière du soleil légèrement chaude

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=SRC)

# ---------- lumière : soleil (même direction que dans la page) et ciel physique ----------
sun_dir_three = Vector((-40, 70, 30)).normalized()
sun_dir = Vector((sun_dir_three.x, -sun_dir_three.z, sun_dir_three.y))     # axes de Blender (z vers le haut)
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 3.4; sun.data.angle = math.radians(1.2); sun.data.color = (1, .95, .87)
sun.rotation_mode = 'QUATERNION'; sun.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(sun_dir)
world = bpy.data.worlds.new('ciel'); sc.world = world; world.use_nodes = True
nt = world.node_tree; bg = nt.nodes['Background']
sky = nt.nodes.new('ShaderNodeTexSky')
try: sky.sky_type = 'NISHITA'
except Exception: pass
for attr, val in (('sun_disc', False), ('sun_elevation', math.asin(sun_dir.z)), ('sun_rotation', math.atan2(sun_dir.x, sun_dir.y)), ('altitude', 300), ('air_density', 1.2), ('dust_density', 2.0)):
    if hasattr(sky, attr): setattr(sky, attr, val)
nt.links.new(sky.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = .1

# ---------- cibles du précalcul ----------
def target(name, size):
    im = bpy.data.images.new(name, size, size, alpha=False, float_buffer=True)
    im.generated_color = (0, 0, 0, 1)
    return im
IA, IG = target('atlas', SA), target('ground', SG)
lm_a, lm_g = [], []
for ob in sc.objects:
    if ob.type != 'MESH': continue
    if ob.name.startswith('LMA_'): lm_a.append(ob)
    elif ob.name.startswith('LMG_'): lm_g.append(ob)
    else: continue
    me = ob.data
    uv = [l for l in me.uv_layers]
    me.uv_layers.active = uv[-1]          # TEXCOORD_1 = coordonnées d'éclairage
    for m in me.materials:
        n = m.node_tree.nodes; tx = n.new('ShaderNodeTexImage'); tx.image = IA if ob in lm_a else IG
        n.active = tx; tx.select = True
print('atlas:', len(lm_a), 'sol:', len(lm_g), 'uv:', [l.name for l in lm_a[0].data.uv_layers])

sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMPLES
sc.cycles.max_bounces = 3; sc.cycles.diffuse_bounces = 2
bk = sc.render.bake; bk.use_pass_direct = True; bk.use_pass_indirect = True; bk.use_pass_color = False; bk.margin = 3; bk.target = 'IMAGE_TEXTURES'
def bake(objs):
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    t = time.time(); bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, use_clear=True, margin=3); print('bake', len(objs), 'objets', round(time.time() - t), 's')
bake(lm_g)
bake(lm_a)

# ---------- normalisation : un sol en plein soleil vaut L_LIT ; lissage léger du bruit ----------
def arr(im):
    w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); return a.reshape(h, w, 4)[:, :, :3]
G, Aa = arr(IG), arr(IA)
def lum(x): return x[..., 0] * .2126 + x[..., 1] * .7152 + x[..., 2] * .0722
# zone dégagée au soleil : est de la place d'armes, au sud du barrage
px = lambda x, z: (int((x - GX0) / (GX1 - GX0) * SG), int((1 - (z - GZ0) / (GZ1 - GZ0)) * SG))
samples = []
for x in range(24, 31):
    for z in range(-30, -24):
        u, v = px(x, z); samples.append(G[SG - 1 - v, u])
ref = np.median(np.array(samples), axis=0)
print('référence soleil', ref)
k = (L_LIT * WB / ref / GAIN).astype(np.float32)

def denoise(x, valid, r=1):
    """moyenne 3×3 limitée aux texels cuits (pas de mélange avec le vide entre les îlots)"""
    acc = np.zeros_like(x); cnt = np.zeros(x.shape[:2], np.float32)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            w = 1 / (1 + dx * dx + dy * dy)
            acc += np.roll(np.roll(x * valid[..., None], dy, 0), dx, 1) * w
            cnt += np.roll(np.roll(valid, dy, 0), dx, 1) * w
    return np.where(valid[..., None] > 0, acc / np.maximum(cnt, 1e-6)[..., None], x)

def save(im, x, path, r):
    valid = (x.sum(-1) > 1e-6).astype(np.float32)
    x = denoise(x, valid, r) * k
    x = np.clip(x, 0, 1)
    s = np.where(x <= .0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - .055)   # encodage sRGB
    h, w = x.shape[:2]
    out = bpy.data.images.new(im.name + '_8', w, h, alpha=False, float_buffer=False)
    out.colorspace_settings.name = 'Non-Color'                                       # valeurs écrites telles quelles
    px4 = np.concatenate([s, np.ones((h, w, 1), np.float32)], -1).astype(np.float32).ravel()
    out.pixels.foreach_set(px4)
    out.filepath_raw = path; out.file_format = 'JPEG'
    sc.render.image_settings.quality = 90
    out.save(filepath=path, quality=90)
    print('écrit', path, 'moyenne', float(x.mean()))
save(IA, Aa, OUT + '/lm-atlas.jpg', 2)
save(IG, G, OUT + '/lm-ground.jpg', 1)
