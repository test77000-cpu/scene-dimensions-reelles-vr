# Voitures pour la scène : berline, citadine, break surélevé et fourgon. Deux maillages par modèle :
#  Cn_paint (carrosserie, teinte donnée par voiture dans la page) et Cn_trim (vitres, pneus, jantes, feux, pare-chocs).
# Occlusion ambiante calculée par Cycles dans les couleurs de sommets. Lancer : python cars.py -- sortie.glb [rendu.png]
import bpy, bmesh, math, sys
from mathutils import Vector, Matrix

a = sys.argv[sys.argv.index('--') + 1:]
OUT = a[0]; RENDER = a[1] if len(a) > 1 else None
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1.0]
MAT = {}
def mat(name):
    if name not in MAT:
        m = bpy.data.materials.new(name); m.use_nodes = True
        vc = m.node_tree.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
        m.node_tree.links.new(vc.outputs['Color'], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
        MAT[name] = m
    return MAT[name]
def obj(bm, name, part):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); me.materials.append(mat(part)); return ob
def paint(ob, fn):
    me = ob.data; c = me.color_attributes.new('Base', 'FLOAT_COLOR', 'CORNER')
    for p in me.polygons:
        col = fn(p)
        for li in p.loop_indices: c.data[li].color = col

def prism(bm, prof, x0, x1, bevel=0, top_scale=None, z_split=None):
    """profil (y, z) extrudé en largeur de x0 à x1"""
    vs0 = [bm.verts.new((x0, y, z)) for y, z in prof]; vs1 = [bm.verts.new((x1, y, z)) for y, z in prof]
    f0 = bm.faces.new(vs0); f1 = bm.faces.new(list(reversed(vs1)))
    n = len(prof); sides = []
    for i in range(n):
        j = (i + 1) % n; sides.append(bm.faces.new((vs0[j], vs0[i], vs1[i], vs1[j])))
    bm.normal_update()
    if top_scale:
        zmin = min(z for _, z in prof); zmax = max(z for _, z in prof); cx = (x0 + x1) / 2
        for v in vs0 + vs1:
            k = 1 - (1 - top_scale) * (v.co.z - zmin) / (zmax - zmin); v.co.x = cx + (v.co.x - cx) * k
    if bevel:
        edges = [e for e in bm.edges if e.verts[0] in vs0 + vs1 and e.verts[1] in vs0 + vs1 and ((e.verts[0] in vs0) != (e.verts[1] in vs0) or True)]
        bmesh.ops.bevel(bm, geom=list(set(edges)), offset=bevel, segments=2, profile=.6, affect='EDGES', clamp_overlap=True)
    return vs0 + vs1

def car(idx, kind, off):
    o = Vector(off)
    L = {'sedan': 4.4, 'city': 3.9, 'suv': 4.55, 'van': 5.2}[kind]; W = {'sedan': 1.78, 'city': 1.7, 'suv': 1.85, 'van': 1.98}[kind]
    h = L / 2
    if kind == 'van':
        body = [(-h, .32), (-h, .95), (-h + .55, 1.25), (-h + .95, 2.15), (h, 2.2), (h, .32)]
        cab = None
    else:
        belt = {'sedan': .92, 'city': .95, 'suv': 1.08}[kind]; roof = {'sedan': 1.44, 'city': 1.5, 'suv': 1.68}[kind]
        body = [(-h, .3), (-h, .72), (-h + .2, .8), (-h + 1.05, belt), (h - .25, belt), (h, .82), (h, .3)]
        r0, r1 = {'sedan': (-.55, .75), 'city': (-.45, h - .3), 'suv': (-.6, h - .2)}[kind]
        cab = [(-h + 1.0, belt), (r0, roof), (r1, roof), (min(h - .25, r1 + .55), belt)]
    bm = bmesh.new(); prism(bm, body, -W / 2, W / 2, bevel=.07)
    if cab: prism(bm, cab, -W / 2 + .07, W / 2 - .07, bevel=.04, top_scale=.84)
    P = obj(bm, 'C%d_paint' % idx, 'paint')
    zb = belt if cab else 1.25
    def pcol(p):
        c = p.center
        if c.z < .42: return lin('#2a2c2f')                        # pare-chocs, bas de caisse
        if cab and c.z > zb + .03 and p.normal.z < .8: return lin('#1b232b')   # vitres de l'habitacle
        if kind == 'van' and 1.3 < c.z < 1.95 and abs(p.normal.x) > .9 and c.y < -h + 1.3: return lin('#1b232b')
        if kind == 'van' and p.normal.y < -.5 and c.z > 1.25: return lin('#1b232b')   # pare-brise
        return (1, 1, 1, 1)                                         # peinture (teintée dans la page)
    paint(P, pcol)
    # pièces fixes : roues, jantes, feux, plaques
    bm = bmesh.new(); cols = []
    def cyl(c, r, w, col, seg=12):
        g = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=w)
        M = Matrix.Translation(Vector(c)) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
        for v in g['verts']: v.co = M @ v.co
        cols.append((len(bm.faces), col))
    def box(c, s, col):
        g = bmesh.ops.create_cube(bm, size=1)
        for v in g['verts']: v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2])) + Vector(c)
        cols.append((len(bm.faces), col))
    wb = {'sedan': 1.35, 'city': 1.2, 'suv': 1.4, 'van': 1.75}[kind]; rr = .34 if kind != 'van' else .36
    for y in (-wb, wb):
        for s in (-1, 1):
            cyl((s * (W / 2 - .1), y, rr), rr, .22, lin('#141414'), 12)
            cyl((s * (W / 2 - .0), y, rr), rr * .58, .02, lin('#9a9ea3'), 10)
    for s in (-1, 1):
        box((s * (W / 2 - .22), -h - .01, .72 if kind != 'van' else .85), (.3, .04, .12), lin('#efeee4'))
        box((s * (W / 2 - .18), h + .01, .78 if kind != 'van' else .9), (.26, .04, .12), lin('#9c1717'))
    box((0, -h - .02, .45), (.52, .02, .12), lin('#e9e9e6')); box((0, h + .02, .45), (.52, .02, .12), lin('#e9e9e6'))
    bm.faces.ensure_lookup_table()
    me = bpy.data.meshes.new('C%d_trim' % idx); bm.to_mesh(me); bm.free()
    T = bpy.data.objects.new(me.name, me); sc.collection.objects.link(T); me.materials.append(mat('trim'))
    c = me.color_attributes.new('Base', 'FLOAT_COLOR', 'CORNER'); start = 0
    for end, col in cols:
        for p in me.polygons[start:end]:
            for li in p.loop_indices: c.data[li].color = col
        start = end
    for p in P.data.polygons: p.use_smooth = False
    for ob in (P, T): ob.location = o
    return [P, T]

cars = [car(i, k, (i * 4, 0, 0)) for i, k in enumerate(['sedan', 'city', 'suv', 'van'])]
gm = bpy.data.meshes.new('ground'); gm.from_pydata([(-10, -10, 0), (30, -10, 0), (30, 10, 0), (-10, 10, 0)], [], [(0, 1, 2, 3)])
ground = bpy.data.objects.new('ground', gm); sc.collection.objects.link(ground)
sc.world = bpy.data.worlds.new('W'); sc.world.light_settings.distance = 1.2
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 64; sc.render.bake.target = 'VERTEX_COLORS'
allobs = [ob for g in cars for ob in g]
for o in bpy.context.selected_objects: o.select_set(False)
for ob in allobs:
    a = ob.data.color_attributes.new('AO', 'FLOAT_COLOR', 'CORNER'); ob.data.color_attributes.active_color = a; ob.select_set(True)
bpy.context.view_layer.objects.active = allobs[0]
bpy.ops.object.bake(type='AO')
for ob in allobs:
    me = ob.data; b, ao = me.color_attributes['Base'], me.color_attributes['AO']; c = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    for x, y, z in zip(c.data, b.data, ao.data):
        k = .3 + .7 * z.color[0]; x.color = (y.color[0] * k, y.color[1] * k, y.color[2] * k, 1)
    for cc in [cc for cc in me.color_attributes if cc.name != 'Col']: me.color_attributes.remove(cc)
    me.color_attributes.active_color = me.color_attributes['Col']; me.color_attributes.render_color_index = 0
    print(ob.name, sum(len(p.vertices) - 2 for p in me.polygons), 'triangles')

if RENDER:
    pm = MAT['paint']; bs = pm.node_tree.nodes['Principled BSDF']; mx = pm.node_tree.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1
    vc = pm.node_tree.nodes['Color Attribute']; pm.node_tree.links.new(vc.outputs['Color'], mx.inputs['A']); mx.inputs['B'].default_value = (.5, .05, .04, 1); pm.node_tree.links.new(mx.outputs['Result'], bs.inputs['Base Color'])
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (6, -11, 3.2); cam.rotation_euler = (math.radians(76), 0, math.radians(8)); cam.data.lens = 30
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.5; sun.rotation_euler = (math.radians(45), 0, math.radians(-30)); sc.collection.objects.link(sun)
    sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.55, .65, .8, 1)
    sc.render.resolution_x, sc.render.resolution_y = 1200, 600; sc.render.filepath = RENDER
    bpy.ops.render.render(write_still=True)

for o in bpy.context.selected_objects: o.select_set(False)
for ob in allobs: ob.location = (0, 0, 0); ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_vertex_color='ACTIVE', export_normals=True,
                          export_texcoords=False, export_materials='EXPORT', export_yup=True, export_apply=True)
print('ok', OUT)
