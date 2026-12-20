# Mobilier urbain : lampadaire en fonte à lanterne, banc à lattes de bois, poubelle debout, poubelle renversée
# avec ses déchets répandus. Couleurs et occlusion ambiante (Cycles) dans les couleurs de sommets.
# Lancer : bl/bin/python furniture.py -- sortie.glb [rendu.png]
# Repère Blender : z vers le haut, l'avant du banc regarde vers −y ; glTF : (x, z, −y).
import bpy, bmesh, math, random, sys
from mathutils import Vector, Matrix, noise

a = sys.argv[sys.argv.index('--') + 1:]
OUT = a[0]; RENDER = a[1] if len(a) > 1 else None
random.seed(21)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1.0]
M = bpy.data.materials.new('furniture'); M.use_nodes = True
vc = M.node_tree.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Base'
M.node_tree.links.new(vc.outputs['Color'], M.node_tree.nodes['Principled BSDF'].inputs['Base Color'])

class Part:
    """accumule des maillages colorés dans un seul bmesh"""
    def __init__(self, name): self.name = name; self.bm = bmesh.new(); self.col = self.bm.loops.layers.float_color.new('Base')
    def _paint(self, faces, col):
        for f in faces:
            for l in f.loops: l[self.col] = col
    def take(self, geom, col, M_=None, smooth=True):
        vs = [e for e in geom if isinstance(e, bmesh.types.BMVert)]
        if M_ is not None:
            for v in vs: v.co = M_ @ v.co
        fs = set(f for v in vs for f in v.link_faces)
        for f in fs: f.smooth = smooth
        self._paint(fs, col)
    def box(self, c, s, col, rot=None, bevel=0):
        g = bmesh.ops.create_cube(self.bm, size=1)
        for v in g['verts']: v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2]))
        R = (Matrix.Translation(Vector(c)) @ (rot.to_4x4() if rot else Matrix()))
        self.take(g['verts'], col, R, smooth=False)
    def cyl(self, p0, p1, r0, r1, col, seg=12):
        p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
        g = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=d.length)
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        self.take(g['verts'], col, Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4())
    def lathe(self, prof, col, seg=16, at=(0, 0, 0), M_=None):
        """profil [(rayon, z)] tourné autour de z"""
        rings = []
        for r, z in prof: rings.append([self.bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
        fs = []
        for a_, b_ in zip(rings, rings[1:]):
            for i in range(seg):
                j = (i + 1) % seg; fs.append(self.bm.faces.new((a_[i], a_[j], b_[j], b_[i])))
        if prof[0][0] > 1e-4: fs.append(self.bm.faces.new(list(reversed(rings[0]))))
        if prof[-1][0] > 1e-4: fs.append(self.bm.faces.new(rings[-1]))
        vs = [v for r in rings for v in r]
        T = Matrix.Translation(Vector(at)) @ (M_ if M_ is not None else Matrix())
        for v in vs: v.co = T @ v.co
        for f in fs: f.smooth = True
        self._paint(fs, col)
    def blob(self, c, s, col, sub=1, rough=.25, seed=0):
        g = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1)
        for v in g['verts']:
            k = 1 + rough * noise.noise(v.co * 2.3 + Vector((seed, seed * .7, 0)))
            v.co = Vector((v.co.x * s[0] * k, v.co.y * s[1] * k, v.co.z * s[2] * k)) + Vector(c)
        self.take(g['verts'], col)
    def obj(self):
        me = bpy.data.meshes.new(self.name); self.bm.normal_update(); self.bm.to_mesh(me); self.bm.free()
        ob = bpy.data.objects.new(self.name, me); sc.collection.objects.link(ob); me.materials.append(M); return ob

IRON = lin('#1f3029'); IRON2 = lin('#2a3d34'); GLASS = lin('#cfdde0'); GOLD = lin('#8c7440')

# ---------- lampadaire (4,6 m) ----------
L = Part('LAMP')
L.lathe([(0, 0), (.2, 0), (.2, .06), (.17, .1), (.15, .18), (.15, .45), (.12, .52), (.1, .58), (.085, .62), (.09, .66), (.07, .7)], IRON, 12)   # socle
for i in range(8):   # cannelures du socle
    a_ = 2 * math.pi * i / 8; L.box((.152 * math.cos(a_), .152 * math.sin(a_), .31), (.02, .02, .24), IRON2, rot=Matrix.Rotation(a_, 3, 'Z'))
L.lathe([(.07, .7), (.065, 1.0), (.058, 2.0), (.05, 3.2), (.045, 3.9)], IRON, 10)                   # fût
for z in (1.0, 2.2, 3.4):
    L.lathe([(.045, z - .03), (.075, z - .01), (.075, z + .01), (.045, z + .03)], IRON2, 10)          # bagues
L.lathe([(.045, 3.9), (.085, 3.95), (.1, 4.02), (.06, 4.08)], IRON, 10)                              # chapiteau
# lanterne : verres trapézoïdaux, montants, toit, fleuron
zb, zt, rb, rt = 4.08, 4.55, .12, .22
for i in range(4):
    a0, a1 = math.pi / 4 + i * math.pi / 2, math.pi / 4 + (i + 1) * math.pi / 2
    p = [Vector((rb * math.cos(a0), rb * math.sin(a0), zb)), Vector((rb * math.cos(a1), rb * math.sin(a1), zb)), Vector((rt * math.cos(a1), rt * math.sin(a1), zt)), Vector((rt * math.cos(a0), rt * math.sin(a0), zt))]
    f = L.bm.faces.new([L.bm.verts.new(q * .97) for q in p]); L._paint([f], GLASS)
    f2 = L.bm.faces.new([L.bm.verts.new(q * .97) for q in reversed(p)]); L._paint([f2], GLASS)
    L.cyl((rb * math.cos(a0), rb * math.sin(a0), zb), (rt * math.cos(a0), rt * math.sin(a0), zt), .012, .012, IRON, 6)
L.lathe([(.13, zb - .02), (.13, zb + .02)], IRON, 4, M_=Matrix.Rotation(math.pi / 4, 4, 'Z'))
L.lathe([(.0, zt + .12), (.15, zt + .06), (.27, zt), (.25, zt - .02), (.0, zt - .02)][::-1], IRON, 4, M_=Matrix.Rotation(math.pi / 4, 4, 'Z'))
L.lathe([(0, zt + .1), (.03, zt + .12), (.02, zt + .2), (.035, zt + .24), (0, zt + .3)], GOLD, 8)
L.blob((0, 0, (zb + zt) / 2 - .02), (.05, .05, .07), lin('#f2ead2'), 1, 0)                         # ampoule
lamp = L.obj()

# ---------- banc (1,8 m) ----------
B = Part('BENCH')
WOOD = [lin('#8a5a35'), lin('#7c5030'), lin('#94633b')]
for x in (-.75, .75):   # pieds en fonte : montant avant, montant arrière incliné, accoudoir
    B.box((x, -.22, .22), (.05, .05, .44), IRON); B.box((x, .2, .4), (.05, .05, .82), IRON, rot=Matrix.Rotation(math.radians(-12), 3, 'X'))
    B.box((x, -.02, .42), (.05, .46, .05), IRON); B.box((x, -.05, .02), (.07, .55, .04), IRON)
    B.box((x, -.12, .64), (.06, .38, .04), IRON); B.cyl((x, -.3, .44), (x, -.3, .64), .02, .02, IRON, 6)
for k, y in enumerate((-.24, -.12, 0, .12)):   # assise
    B.box((0, y, .46), (1.8, .1, .035), WOOD[k % 3])
for k, z in enumerate((.6, .74, .88)):        # dossier
    B.box((0, .22 + (z - .6) * .2, z), (1.8, .03, .1), WOOD[(k + 1) % 3], rot=Matrix.Rotation(math.radians(-12), 3, 'X'))
bench = B.obj()

# ---------- poubelle debout ----------
GREEN = lin('#2f5b3c'); BAG = lin('#1d1f22')
def bin_body(P, M_):
    prof = [(0, .02), (.23, .02), (.25, .05), (.26, .75), (.28, .78), (.28, .8), (.25, .8), (.24, .06), (0, .06)]
    P.lathe(prof, GREEN, 18, M_=M_)
    for i in range(18):   # nervures verticales
        a_ = 2 * math.pi * i / 18
        P.box((.262 * math.cos(a_), .262 * math.sin(a_), .4), (.018, .018, .66), lin('#28503a'), rot=Matrix.Rotation(a_, 3, 'Z'))
        for v in P.bm.verts[-8:]: pass
    return prof
U = Part('BIN')
bin_body(U, Matrix())
U.lathe([(.25, .78), (.3, .83), (.22, .86), (0, .87)], BAG, 14)   # sac qui déborde
U.box((0, .3, .55), (.06, .06, .5), IRON); U.box((0, .29, .0), (.18, .18, .04), IRON)   # pied arrière et platine
binU = U.obj()
# le corps est tourné à part pour la version renversée
D = Part('BIN_DOWN')
Rdown = Matrix.Translation((0, 0, .27)) @ Matrix.Rotation(math.radians(90), 4, 'X') @ Matrix.Rotation(math.radians(8), 4, 'Y')
g0 = len(D.bm.verts)
bin_body(D, Matrix())
for v in D.bm.verts[g0:]: v.co = Rdown @ v.co
D.bm.verts.ensure_lookup_table()
# sac éventré qui sort, déchets répandus
D.blob((0, -.95, .16), (.26, .3, .15), BAG, 2, .3, 1)
D.blob((.25, -1.3, .07), (.16, .18, .08), BAG, 1, .35, 2)
rng = random.Random(4)
for i in range(26):
    ang = rng.uniform(-1.1, 1.1); d = rng.uniform(.9, 2.3); x, y = math.sin(ang) * d, -math.cos(ang) * d
    k = rng.random()
    if k < .45:   # papiers froissés
        D.blob((x, y, .04), (.05 + rng.random() * .04, .05 + rng.random() * .04, .035), rng.choice([lin('#eeece4'), lin('#d9d2c0'), lin('#c8b89a')]), 1, .45, i)
    elif k < .65:   # bouteilles couchées
        a_ = rng.uniform(0, 6.3); dv = Vector((math.cos(a_), math.sin(a_), 0)) * .26
        D.cyl((x, y, .04), Vector((x, y, .04)) + dv, .038, .022, rng.choice([lin('#2e6b3a'), lin('#5b3a1e'), lin('#a9c4c8')]), 8)
    elif k < .85:   # canettes
        a_ = rng.uniform(0, 6.3); dv = Vector((math.cos(a_), math.sin(a_), 0)) * .12
        D.cyl((x, y, .033), Vector((x, y, .033)) + dv, .033, .033, rng.choice([lin('#b3261e'), lin('#c9cdd1'), lin('#1f4fa0')]), 8)
    else:           # emballages
        D.box((x, y, .03), (.18, .12, .05), rng.choice([lin('#d8a32a'), lin('#e5e1d4'), lin('#a3302a')]), rot=Matrix.Rotation(rng.uniform(0, 6.3), 3, 'Z'))
D.lathe([(0, 0), (.3, 0), (.3, .02), (0, .03)], lin('#2c2a26'), 16, at=(.15, -1.05, .003))   # tache de jus
binD = D.obj()

objs = [lamp, bench, binU, binD]
for i, ob in enumerate(objs): ob.location = (i * 3, 0, 0)
# ---------- occlusion ambiante ----------
gm = bpy.data.meshes.new('ground'); gm.from_pydata([(-5, -5, 0), (15, -5, 0), (15, 5, 0), (-5, 5, 0)], [], [(0, 1, 2, 3)])
ground = bpy.data.objects.new('ground', gm); sc.collection.objects.link(ground)
sc.world = bpy.data.worlds.new('W'); sc.world.light_settings.distance = .6
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 64; sc.render.bake.target = 'VERTEX_COLORS'
for o in bpy.context.selected_objects: o.select_set(False)
for ob in objs:
    aa = ob.data.color_attributes.new('AO', 'FLOAT_COLOR', 'CORNER'); ob.data.color_attributes.active_color = aa; ob.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.bake(type='AO')
for ob in objs:
    me = ob.data; b, ao = me.color_attributes['Base'], me.color_attributes['AO']; c = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    for x, y, z in zip(c.data, b.data, ao.data):
        k = .3 + .7 * z.color[0]; x.color = (y.color[0] * k, y.color[1] * k, y.color[2] * k, 1)
    me.color_attributes.active_color = c
vc.layer_name = 'Col'
for ob in objs:
    me = ob.data
    for cc in [cc for cc in me.color_attributes if cc.name != 'Col']: me.color_attributes.remove(cc)
    me.color_attributes.render_color_index = 0
    print(ob.name, sum(len(p.vertices) - 2 for p in me.polygons), 'triangles')
if RENDER:
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (4.5, -8.5, 3.4); cam.rotation_euler = (math.radians(74), 0, math.radians(0)); cam.data.lens = 20
    s = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); s.data.energy = 3.5; s.rotation_euler = (math.radians(45), 0, math.radians(-30)); sc.collection.objects.link(s)
    sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.55, .65, .8, 1)
    sc.render.resolution_x, sc.render.resolution_y = 1200, 700; sc.render.filepath = RENDER
    bpy.ops.render.render(write_still=True)
for o in bpy.context.selected_objects: o.select_set(False)
for ob in objs: ob.location = (0, 0, 0); ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_vertex_color='ACTIVE', export_normals=True,
                          export_texcoords=False, export_materials='EXPORT', export_yup=True, export_apply=True)
print('ok', OUT)
