# Platanes pour la scène : trois arbres différents, tronc tacheté et branches (modificateur Skin), houppier en touffes bosselées.
# Couleurs de sommets avec occlusion ambiante calculée par Cycles. Lancer : python trees.py -- sortie.glb [rendu.png]
import bpy, bmesh, math, random, sys
from mathutils import Vector, noise

a = sys.argv[sys.argv.index('--') + 1:]
OUT = a[0]; RENDER = a[1] if len(a) > 1 else None
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1.0]
mat = bpy.data.materials.new('tree'); mat.use_nodes = True
vc = mat.node_tree.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
mat.node_tree.links.new(vc.outputs['Color'], mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .9

def link(me, name):
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); me.materials.append(mat); return ob
def select_only(ob):
    for o in bpy.context.selected_objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob

BARK = [lin('#8f8a72'), lin('#b9b29a'), lin('#6f6b55'), lin('#cfc8ad'), lin('#7d7a63')]
LEAF = [lin('#4f6b2c'), lin('#5d7a33'), lin('#43602a'), lin('#6c8a3b'), lin('#3a5426')]

def tree(idx, off):
    random.seed(40 + idx); o = Vector(off)
    V, R, E, tips = [], [], [], []
    def v(p, r): V.append(Vector(p)); R.append(r); return len(V) - 1
    base = v((0, 0, 0), .46); t1 = v((0, 0, 1.6), .34); t2 = v((random.uniform(-.15, .15), random.uniform(-.15, .15), 3.1), .3)
    E += [(base, t1), (t1, t2)]
    def branch(parent, p0, d, length, r, depth):
        p1 = p0 + d * length; i = v(p1, r * .7); E.append((parent, i))
        if depth == 0: tips.append((p1, length)); return
        for k in range(2 if depth > 1 else random.choice((2, 3))):
            az = random.uniform(0, 6.283); nd = (d + Vector((math.cos(az), math.sin(az), 0)) * random.uniform(.35, .7)).normalized()
            nd.z = max(nd.z, .25); nd.normalize()
            branch(i, p1, nd, length * random.uniform(.6, .75), r * .65, depth - 1)
    n0 = random.choice((3, 4))
    for k in range(n0):
        az = k / n0 * 6.283 + random.uniform(-.4, .4)
        d = Vector((math.cos(az) * .6, math.sin(az) * .6, 1)).normalized()
        branch(t2, V[t2], d, random.uniform(2.0, 2.5), .2, 2)
    me = bpy.data.meshes.new('T%d_wood' % idx); me.from_pydata([tuple(p) for p in V], E, [])
    wood = link(me, me.name); select_only(wood)
    bpy.ops.object.modifier_add(type='SKIN'); wood.modifiers['Skin'].use_smooth_shade = True
    for i, r in enumerate(R): me.skin_vertices[0].data[i].radius = (r, r)
    me.skin_vertices[0].data[base].use_root = True
    s = wood.modifiers.new('S', 'SUBSURF'); s.levels = 1
    bpy.ops.object.modifier_apply(modifier='Skin'); bpy.ops.object.modifier_apply(modifier='S')
    d = wood.modifiers.new('D', 'DECIMATE'); d.ratio = .3; bpy.ops.object.modifier_apply(modifier='D')
    col = me.color_attributes.new('Base', 'FLOAT_COLOR', 'POINT')
    for vt, cd in zip(me.vertices, col.data):   # écorce de platane : plaques claires et sombres
        nv = noise.noise(vt.co * 2.6); k = int((nv * .5 + .5) * len(BARK) * .999) % len(BARK); cd.color = BARK[k]
    for p in me.polygons: p.use_smooth = True
    # houppier : une touffe au bout de chaque rameau, plus quelques touffes de remplissage
    bm = bmesh.new()
    centers = [p + Vector((0, 0, .4)) for p, _ in tips]
    top = Vector((0, 0, 0))
    for c in centers: top += c
    top /= len(centers)
    for k in range(1): centers.append(top + Vector((random.uniform(-1.5, 1.5), random.uniform(-1.5, 1.5), random.uniform(.6, 1.6))))
    for c in centers:
        r = random.uniform(1.5, 2.1)
        g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
        verts = g['verts']
        for vt in verts:
            n = vt.co.normalized(); w = noise.noise((vt.co + c) * 1.1) * .45 + noise.noise((vt.co + c) * 3.1) * .22
            vt.co = c + vt.co * Vector((1, 1, .82)) + n * w * r
    crown_me = bpy.data.meshes.new('T%d_leaf' % idx); bm.to_mesh(crown_me); bm.free()
    crown = link(crown_me, crown_me.name)
    col = crown_me.color_attributes.new('Base', 'FLOAT_COLOR', 'POINT')
    for poly in crown_me.polygons: poly.use_smooth = True
    for vt, cd in zip(crown_me.vertices, col.data):
        c = vt.co; nv = noise.noise(c * 1.7 + Vector((idx * 3, 0, 0))); k = int((nv * .5 + .5) * len(LEAF) * .999) % len(LEAF)
        lift = min(1, max(0, (c.z - 4) / 5)) * .25   # un peu plus clair en haut
        cd.color = [x * (1 + lift) for x in LEAF[k][:3]] + [1]
    select_only(wood); crown.select_set(True); bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = 'T%d' % idx
    ob.location = o
    return ob

trees = [tree(i, (i * 14, 0, 0)) for i in range(3)]
gm = bpy.data.meshes.new('ground'); gm.from_pydata([(-30, -30, 0), (60, -30, 0), (60, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
ground = bpy.data.objects.new('ground', gm); sc.collection.objects.link(ground)
sc.world = bpy.data.worlds.new('W'); sc.world.light_settings.distance = 1.6
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 64; sc.render.bake.target = 'VERTEX_COLORS'
for o in bpy.context.selected_objects: o.select_set(False)
for t in trees:
    a = t.data.color_attributes.new('AO', 'FLOAT_COLOR', 'POINT'); t.data.color_attributes.active_color = a; t.select_set(True)
bpy.context.view_layer.objects.active = trees[0]
bpy.ops.object.bake(type='AO')
for t in trees:
    me = t.data; b, ao = me.color_attributes['Base'], me.color_attributes['AO']; c = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    for x, y, z in zip(c.data, b.data, ao.data):
        k = .25 + .75 * z.color[0]; x.color = (y.color[0] * k, y.color[1] * k, y.color[2] * k, 1)
    me.color_attributes.remove(me.color_attributes['Base']); me.color_attributes.remove(me.color_attributes['AO'])
    me.color_attributes.active_color = me.color_attributes['Col']
    print('couleurs', [c.name for c in me.color_attributes])
    for c in [c for c in me.color_attributes if c.name != 'Col']: me.color_attributes.remove(c)
    me.color_attributes.render_color_index = 0
    print(t.name, len(me.polygons), 'faces', sum(len(p.vertices) - 2 for p in me.polygons), 'triangles')

if RENDER:
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (14, -36, 6); cam.rotation_euler = (math.radians(84), 0, 0); cam.data.lens = 35
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.5; sun.rotation_euler = (math.radians(40), 0, math.radians(30)); sc.collection.objects.link(sun)
    sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.55, .65, .8, 1)
    sc.render.resolution_x, sc.render.resolution_y = 1200, 600; sc.render.filepath = RENDER
    bpy.ops.render.render(write_still=True)

for o in bpy.context.selected_objects: o.select_set(False)
for t in trees: t.location = (0, 0, 0); t.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_vertex_color='ACTIVE', export_normals=True,
                          export_texcoords=False, export_materials='EXPORT', export_yup=True, export_apply=True)
print('ok', OUT)
