# Voiture en cours de casse (place d'armes) : berline cabossée, toit enfoncé, capot plié et soulevé,
# vitres latérales brisées (habitacle visible), pare-chocs arraché, phare cassé, pneu crevé, rayures.
# Carrosserie remaillée en voxels (Remesh) pour pouvoir la déformer, couleurs et occlusion ambiante
# (Cycles) dans les couleurs de sommets. Pare-brise et lunette : quads texturés dans la page (matériau "crack").
# Lancer : bl/bin/python wreck.py -- sortie.glb [rendu.png]
# Repère : longueur selon x (avant en +x), largeur selon y, z vers le haut ; glTF : (x, z, -y).
import bpy, bmesh, math, random, sys
from mathutils import Vector, Matrix, noise

a = sys.argv[sys.argv.index('--') + 1:]
OUT = a[0]; RENDER = a[1] if len(a) > 1 else None
random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1.0]
MAT = {}
def mat(name):
    if name not in MAT:
        m = bpy.data.materials.new(name); m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        if name == 'crack':
            b.inputs['Base Color'].default_value = (.03, .05, .06, 1)
        else:
            vc = m.node_tree.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Base'
            m.node_tree.links.new(vc.outputs['Color'], b.inputs['Base Color'])
        MAT[name] = m
    return MAT[name]
def mkobj(bm, name, part='wreck'):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); me.materials.append(mat(part)); return ob
def paint(ob, fn):
    me = ob.data; c = me.color_attributes.new('Base', 'FLOAT_COLOR', 'CORNER')
    for p in me.polygons:
        col = fn(p)
        for li in p.loop_indices: c.data[li].color = col
def solid_col(ob, col): paint(ob, lambda p: col)

def prism(bm, prof, y0, y1, top_scale=None):
    """profil (x, z) extrudé en largeur de y0 à y1"""
    v0 = [bm.verts.new((x, y0, z)) for x, z in prof]; v1 = [bm.verts.new((x, y1, z)) for x, z in prof]
    bm.faces.new(v0); bm.faces.new(list(reversed(v1)))
    n = len(prof)
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((v0[j], v0[i], v1[i], v1[j]))
    if top_scale:
        zs = [z for _, z in prof]; z0, z1 = min(zs), max(zs)
        for v in v0 + v1:
            k = 1 - (1 - top_scale) * (v.co.z - z0) / (z1 - z0); v.co.y *= k
    bm.normal_update()

PAINT = lin('#8f98a1'); PLASTIC = lin('#26282b'); DARK = lin('#0c0e10'); GLASS = lin('#9fb8c2')
H, W = 2.2, 1.78
BODY = [(-H, .3), (-H, .78), (-H + .12, .92), (-1.15, .96), (1.0, .96), (H - .12, .84), (H, .7), (H, .3)]
CAB = [(-1.2, .95), (-.62, 1.43), (.36, 1.45), (1.02, .95)]
WHEELS = [(-1.35, -1), (-1.35, 1), (1.35, -1), (1.35, 1)]

# ---------- carrosserie remaillée ----------
bm = bmesh.new(); prism(bm, BODY, -W / 2, W / 2); prism(bm, CAB, -W / 2 + .06, W / 2 - .06, top_scale=.82)
body = mkobj(bm, 'WRECK_body')
bpy.context.view_layer.objects.active = body; body.select_set(True)
rm = body.modifiers.new('R', 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = .03; rm.adaptivity = 0
bpy.ops.object.modifier_apply(modifier='R')
sm = body.modifiers.new('S', 'SMOOTH'); sm.factor = .5; sm.iterations = 4; bpy.ops.object.modifier_apply(modifier='S')
# passages de roue : creuser la carrosserie autour des roues
me = body.data
for v in me.vertices:
    for wx, _ in WHEELS:
        d = math.hypot(v.co.x - wx, v.co.z - .34)
        if d < .41 and abs(v.co.y) > .45:      # passage de roue en creux : la roue dépasse
            v.co.y = math.copysign(min(abs(v.co.y), .62 + .27 * max(0, (d - .37) / .04)), v.co.y)
# bosses : toit enfoncé (le manifestant y saute), capot et portières cabossés, petites bosses partout
DENTS = [(-.1, 0, 1.45, .42, .06, 'z'), (-.15, -.89, .68, .22, .05, 'y'), (.45, -.89, .62, .18, .045, 'y'), (-.6, .89, .7, .2, .05, 'y'),
         (.3, .89, .6, .16, .04, 'y'), (-1.6, -.5, .95, .2, .035, 'z'), (-1.8, .4, .93, .15, .03, 'z'), (2.15, .5, .6, .2, .06, 'x')]
for v in me.vertices:
    p = v.co.copy(); n = v.normal
    d = 0
    for x, y, z, r, depth, ax in DENTS:
        q = (p - Vector((x, y, z))).length
        if q < r * 2.2: d += depth * math.exp(-(q / r) ** 2)
    d += max(0, noise.noise(p * 3.5)) * .014
    v.co = p - n * d
for pl in me.polygons: pl.use_smooth = True

def in_box(c, x0, x1, z0, z1): return x0 < c.x < x1 and z0 < c.z < z1
def body_col(pl):
    c, n = pl.center, pl.normal
    side = abs(n.y) > .55
    # vitres latérales : brisées, on voit l'habitacle ; restes de verre sur les bords
    if c.z > 1.0 and side:
        for x0, x1 in ((-1.0, -.25), (-.13, .82)):
            zt = 1.38 - .9 * max(0, c.x - .38) - .9 * max(0, -.64 - c.x)
            if x0 < c.x < x1 and c.z < zt:
                edge = min(c.x - x0, x1 - c.x, c.z - 1.0, zt - c.z)
                if edge < .03 + .05 * max(0, noise.noise(c * 14)): return GLASS
                return DARK
        return lin('#1a1b1d') if c.z < 1.03 else PAINT   # joint de vitre
    if c.z > .98 and c.z < 1.4 and abs(c.y) < .78 and ((n.x > .35 and c.x > .3) or (n.x < -.35 and c.x < -.55)): return DARK   # sous le pare-brise et la lunette
    if c.z < .4: return PLASTIC                                                           # bas de caisse, pare-chocs
    if c.x > 2.1 and c.z < .46 and n.x > .5: return DARK                                              # pare-chocs avant arraché
    if c.x > 1.0 and c.x < 2.1 and n.z > .5 and abs(c.y) < .76: return lin('#55575a') if noise.noise(c * 6) > 0 else lin('#2e3032')   # moteur sous le capot soulevé
    if side:
        for wx, _ in WHEELS:
            if math.hypot(c.x - wx, c.z - .34) < .42 and abs(c.y) < .8: return lin('#0a0a0a')
        for sx in (-1.12, -.2, .92):                                                      # joints des portières
            if abs(c.x - sx) < .014 and .42 < c.z < .98: return lin('#2b2e31')
        if abs(c.z - .62) < .01 and -1.1 < c.x < .9: return lin('#7c848c')                 # baguette
        if abs(c.x - .78) < .05 and abs(c.z - .84) < .015 or abs(c.x + .32) < .05 and abs(c.z - .84) < .015: return lin('#1c1d1f')   # poignées
    if n.x > .6 and c.z > .55 and c.z < .8 and abs(c.y) > .45:
        return lin('#121416') if c.y < 0 else lin('#e8e6da')                              # phare gauche cassé, droit intact
    if n.x < -.6 and c.z > .7 and c.z < .86 and abs(c.y) > .5: return lin('#8a1414')       # feux arrière
    if n.x < -.6 and abs(c.z - .55) < .07 and abs(c.y) < .26: return lin('#e6e6e2')        # plaque
    # peinture : poussière vers le bas, rayures claires, éclats jusqu'au métal
    col = list(PAINT); k = 1 - .25 * max(0, .7 - c.z) + noise.noise(c * 7) * .05
    if noise.noise(c * 6 + Vector((5, 0, 0))) > .5: col = lin('#b9bcc0'); k = 1   # éclats jusqu'au métal
    return [col[0] * k, col[1] * k, col[2] * k, 1]
from types import SimpleNamespace
cb = body.data.color_attributes.new('Base', 'FLOAT_COLOR', 'CORNER')
vcols = [body_col(SimpleNamespace(center=v.co, normal=v.normal)) for v in body.data.vertices]   # couleur au sommet : transitions douces
for lp in body.data.loops: cb.data[lp.index].color = vcols[lp.vertex_index]
for o in bpy.context.selected_objects: o.select_set(False)
bpy.context.view_layer.objects.active = body; body.select_set(True)
dm = body.modifiers.new('D', 'DECIMATE'); dm.ratio = .2; bpy.ops.object.modifier_apply(modifier='D')

# ---------- capot soulevé et plié ----------
bm = bmesh.new(); NU, NV = 14, 10
vs = [[bm.verts.new((0, 0, 0)) for _ in range(NV + 1)] for _ in range(NU + 1)]
for i in range(NU + 1):
    for j in range(NV + 1):
        u, w = i / NU, j / NV
        x = 1.0 + u * 1.12; y = (w - .5) * 1.5
        z = .97 + .26 * u - .04 * u * u + .09 * math.exp(-((u - .55) / .1) ** 2) * (1 - .6 * abs(w - .5)) + .03 * (w - .5)   # pli au milieu, tordu
        vs[i][j].co = (x, y, z + noise.noise(Vector((x * 4, y * 4, 0))) * .012)
for i in range(NU):
    for j in range(NV): bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))

for f in bm.faces: f.smooth = True
hood = mkobj(bm, 'WRECK_hood')
paint(hood, lambda p: ([x * (1 + noise.noise(p.center * 7) * .06) for x in PAINT[:3]] + [1] if noise.noise(p.center * 6 + Vector((9, 0, 0))) < .5 else lin('#b9bcc0')))

# ---------- pare-chocs avant pendant ----------
bm = bmesh.new(); g = bmesh.ops.create_cube(bm, size=1)
for v in g['verts']: v.co = Vector((v.co.x * .12, v.co.y * 1.74, v.co.z * .2))
bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.03, segments=2, affect='EDGES')
bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.y - e.verts[1].co.y) > .5], cuts=8)
M = Matrix.Translation((2.3, .1, .3)) @ Matrix.Rotation(.32, 4, 'X') @ Matrix.Rotation(-.18, 4, 'Z')
for v in bm.verts:
    v.co = M @ v.co; v.co.z -= .08 * max(0, -v.co.y) ** 2; v.co.z = max(v.co.z, .02)
bump = mkobj(bm, 'WRECK_bumper'); solid_col(bump, PLASTIC)

# ---------- roues (une crevée), jantes ----------
bm = bmesh.new(); cols = []
def add(geom_verts, col): cols.append((geom_verts, col))
for k, (wx, s) in enumerate(WHEELS):
    flat = k == 3
    g = bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=.33, radius2=.33, depth=.22)
    for v in g['verts']:
        x, y, z = v.co; v.co = Vector((x, z, y))   # axe selon y
        if flat and v.co.z < -.18: v.co.z = -.18 - (v.co.z + .18) * .25; v.co.x *= 1.08   # pneu à plat
        v.co.y *= .97 + .03 * (abs(v.co.x) > .3)
        v.co += Vector((wx, s * (W / 2 - .12), .33 if not flat else .3))
    add(g['verts'], lin('#151515'))
    g = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=.2, radius2=.2, depth=.02)
    for v in g['verts']: x, y, z = v.co; v.co = Vector((x, z, y)) + Vector((wx, s * (W / 2 - .005), .33 if not flat else .3))
    add(g['verts'], lin('#8d9196'))
    g = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=.06, radius2=.06, depth=.03)
    for v in g['verts']: x, y, z = v.co; v.co = Vector((x, z, y)) + Vector((wx, s * (W / 2 + .005), .33 if not flat else .3))
    add(g['verts'], lin('#5c6065'))
# habitacle : sièges, tableau de bord, volant (visible par les vitres brisées)
def cube(c, s, col, rot=0):
    g = bmesh.ops.create_cube(bm, size=1)
    R = Matrix.Rotation(rot, 3, 'Y')
    for v in g['verts']: v.co = R @ Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2])) + Vector(c)
    add(g['verts'], col)
for y in (-.38, .38):
    cube((.15, y, .62), (.5, .5, .14), lin('#2a2b2e')); cube((-.12, y, .9), (.12, .48, .5), lin('#2a2b2e'), -.25)
    cube((-.08, y, 1.15), (.1, .26, .12), lin('#2a2b2e'))
cube((-.75, 0, .62), (.5, 1.4, .14), lin('#2a2b2e')); cube((-.95, 0, .85), (.12, 1.3, .4), lin('#2a2b2e'), -.2)
cube((.82, 0, .92), (.35, 1.55, .12), lin('#1d1e20'))
g = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=.18, radius2=.18, depth=.03)
for v in g['verts']: v.co = Matrix.Translation((.55, -.38, 1.0)) @ (Matrix.Rotation(-1.0, 4, 'Y') @ v.co)
add(g['verts'], lin('#111111'))
# rétroviseur arraché (côté gauche) ; droit en place
cube((.92, .97, 1.03), (.1, .12, .09), PAINT)
bm.verts.index_update(); vcol = {}
for vl, col in cols:
    for v in vl: vcol[v.index] = col
trim = mkobj(bm, 'WRECK_trim')
c = trim.data.color_attributes.new('Base', 'FLOAT_COLOR', 'CORNER')
for pl in trim.data.polygons:
    col = vcol.get(pl.vertices[0], PLASTIC)
    for li in pl.loop_indices: c.data[li].color = col

# ---------- pare-brise et lunette arrière (fissurés, texture dans la page) ----------
def glass_quad(b0, b1, wb, wt, v0, v1, out):
    (xb, zb), (xt, zt) = b0, b1
    d = Vector((xt - xb, 0, zt - zb)); nrm = Vector((-d.z, 0, d.x)).normalized() * out
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); NX, NY = 6, 4
    vv = []
    for j in range(NY + 1):
        row = []
        for i in range(NX + 1):
            t, u = j / NY, i / NX
            w = wb + (wt - wb) * t
            p = Vector((xb + (xt - xb) * t, (u - .5) * 2 * w, zb + (zt - zb) * t)) + nrm
            dd = sum(dp * math.exp(-((p - Vector(cc)).length / r) ** 2) for cc, r, dp in GL_DENTS)
            row.append((bm.verts.new(p - nrm.normalized() * dd), (u, v0 + (v1 - v0) * t)))
        vv.append(row)
    for j in range(NY):
        for i in range(NX):
            q = [vv[j][i], vv[j][i + 1], vv[j + 1][i + 1], vv[j + 1][i]]
            f = bm.faces.new([a for a, _ in q])
            for lp, (_, u) in zip(f.loops, q): lp[uv].uv = u
    return bm
GL_DENTS = [((.75, .25, 1.12), .2, .03), ((-.1, 0, 1.45), .4, .05)]
bmw = glass_quad((1.0, .975), (.38, 1.425), .74, .6, .5, 1, 1)
bmw.normal_update()
win = mkobj(bmw, 'WRECK_glass', 'crack')
bmr = glass_quad((-1.18, .975), (-.6, 1.41), .74, .6, .5, 0, -1)
for f in bmr.faces: f.normal_flip()
rear = mkobj(bmr, 'WRECK_glass2', 'crack')

# légère inclinaison (pneu avant droit crevé)
TILT = Matrix.Rotation(-.018, 4, 'X') @ Matrix.Rotation(.012, 4, 'Y')
colored = [body, hood, bump, trim]
for ob in colored + [win, rear]: ob.data.transform(TILT)

# ---------- occlusion ambiante dans les couleurs ----------
gm = bpy.data.meshes.new('ground'); gm.from_pydata([(-8, -8, 0), (8, -8, 0), (8, 8, 0), (-8, 8, 0)], [], [(0, 1, 2, 3)])
ground = bpy.data.objects.new('ground', gm); sc.collection.objects.link(ground)
sc.world = bpy.data.worlds.new('W'); sc.world.light_settings.distance = .9
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 64; sc.render.bake.target = 'VERTEX_COLORS'
for o in bpy.context.selected_objects: o.select_set(False)
for ob in colored:
    aa = ob.data.color_attributes.new('AO', 'FLOAT_COLOR', 'CORNER'); ob.data.color_attributes.active_color = aa; ob.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.bake(type='AO')
for ob in colored:
    me = ob.data; b, ao = me.color_attributes['Base'], me.color_attributes['AO']; cc = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    for x, y, z in zip(cc.data, b.data, ao.data):
        k = 1 if __import__('os').environ.get('NOAO') else .28 + .72 * z.color[0]; x.color = (y.color[0] * k, y.color[1] * k, y.color[2] * k, 1)
    me.color_attributes.active_color = cc
for ob in colored:
    me = ob.data
    for cc in [cc for cc in me.color_attributes if cc.name != 'Col']: me.color_attributes.remove(cc)
    me.color_attributes.active_color = me.color_attributes['Col']; me.color_attributes.render_color_index = 0
    MAT['wreck'].node_tree.nodes['Color Attribute'].layer_name = 'Col'
for ob in colored + [win, rear]: print(ob.name, sum(len(p.vertices) - 2 for p in ob.data.polygons), 'triangles')

if RENDER:
    ground.hide_render = False
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (5.2, -4.6, 2.4); cam.rotation_euler = (math.radians(72), 0, math.radians(49)); cam.data.lens = 32
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.5; sun.rotation_euler = (math.radians(45), 0, math.radians(-30)); sc.collection.objects.link(sun)
    sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.55, .65, .8, 1)
    sc.render.resolution_x, sc.render.resolution_y = 1200, 700; sc.render.filepath = RENDER
    bpy.ops.render.render(write_still=True)

for o in bpy.context.selected_objects: o.select_set(False)
for ob in colored + [win, rear]: ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_vertex_color='ACTIVE', export_normals=True,
                          export_texcoords=True, export_materials='EXPORT', export_yup=True, export_apply=True)
print('ok', OUT)
