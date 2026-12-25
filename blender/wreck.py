# Voiture en cours de casse (place d'armes), modélisée en détail dans Blender.
# Carrosserie de berline construite par sections (profil lissé de Catmull-Rom le long de la caisse) :
# passages de roue creusés par booléen, toit enfoncé, portières et coffre cabossés, coin avant écrasé.
# Capot plié et soulevé sur un compartiment moteur noirci, pare-chocs avant arraché qui pend, rétroviseur arraché,
# vitres latérales brisées (débris de verre sur les bords), phare gauche cassé, pneu arrière droit crevé.
# Détails : jantes à cinq branches, pneus sculptés, disques de frein, phares, feux, clignotants, calandre,
# plaques d'immatriculation, poignées, essuie-glaces, antenne, échappement, sièges, tableau de bord, volant.
# Textures : un atlas UV (couleur × occlusion ambiante, rugosité et métal) calculé ici à partir de la position,
# de la normale et de la pièce de chaque texel cuites par Cycles : peinture rouge métallisée, joints de portières,
# rayures, éclats jusqu'à l'apprêt, poussière, suie autour du moteur en feu, traces de semelles sur le toit.
# Pare-brise et lunette : maillages à part, texturés dans la page (verre étoilé).
# Lancer : bl/bin/python wreck.py -- sortie.glb [rendu.png]   (écrit wreck_albedo.webp et wreck_rm.webp à côté du .glb)
# Repère : longueur selon x (avant en +x), largeur selon y (gauche en +y), z vers le haut ; glTF : (x, z, -y).
import bpy, bmesh, math, random, sys, os
import numpy as np
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index('--') + 1:]
OUT = a[0]; RENDER = a[1] if len(a) > 1 else None
DIR = os.path.dirname(os.path.abspath(OUT))
TEX = int(os.environ.get('TEX', 2048))
random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def srgb(h):
    h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
def to_lin(c): return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def to_srgb(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)

# pièces (identifiant par face, cuit dans la texture pour choisir le matériau de chaque texel)
PAINT, HOOD, TIRE, RIM, PLAST, CHROME, HEAD, TAIL, FABRIC, DASH, GLASS, PLATE, ENGINE, GRILLE, DISC, CAVITY, MIRROR, BUMPER, HEADBROKE, AMBER = range(20)

def link(me, name):
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob
def activate(ob):
    for o in bpy.context.selected_objects: o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)

# ---------- carrosserie : sections ----------
H, HW = 2.2, .89                        # demi-longueur, demi-largeur
WHEELS = [(-1.35, 1), (-1.35, -1), (1.35, 1), (1.35, -1)]
WR, WZ = .33, .335                      # rayon des roues, hauteur de l'axe
def smooth(t): t = max(0., min(1., t)); return t * t * (3 - 2 * t)
def half_w(x):
    t = max(0., (abs(x) - (H - .5)) / .5)
    return HW - (.16 if x > 0 else .13) * t ** 2.2
def z_sill(x): return .27 + .07 * smooth((abs(x) - 1.75) / .45)
def z_belt(x):
    if x > 1.0: return .965 - .17 * ((x - 1.0) / 1.2) ** 1.6
    if x > -1.25: return .965 + .02 * (1.0 - x) / 2.25
    return .985 - .07 * ((-1.25 - x) / .95) ** 2
def z_roof(x):
    if .38 <= x <= 1.0: t = (x - .38) / .62; return 1.445 - (1.445 - .965) * t ** 1.12
    if -.62 <= x < .38: return 1.45 - .025 * ((x + .12) / .5) ** 2
    if -1.24 <= x < -.62: t = (-.62 - x) / .62; return 1.425 - (1.425 - .99) * t ** 1.05
    return None
def gh(x):
    r = z_roof(x); return max(0., r - z_belt(x)) if r is not None else 0.
WT = .6                                  # demi-largeur du pavillon
def half_profile(x):
    w, zb, zt, g = half_w(x), z_sill(x), z_belt(x), gh(x)
    s = smooth(g / .14)
    base = [(0, zb + .03), (w * .78, zb), (w * .965, zb + .055), (w, zb + (zt - zb) * .42), (w * .992, zt - .1), (w * .962, zt - .012), (w * .9, zt + .012)]
    hood = [(w * .68, .03), (w * .46, .042), (w * .23, .049), (0, .052)]
    cab = [((w * .9 + WT) / 2 + .02, .5), (WT + .015, .92), (WT * .6, .99), (0, 1.)]
    top = []
    for (hy, hz), (cy, f) in zip(hood, cab):
        top.append((hy + (cy - hy) * s, zt + max(hz, g * f) if s > 0 else zt + hz))
    return base + top
def catmull(pts, n=2):
    """densifie une boucle fermée (n points par segment)"""
    out = []; L = len(pts)
    for i in range(L):
        p0, p1, p2, p3 = [Vector(pts[(i + k) % L]) for k in (-1, 0, 1, 2)]
        for k in range(n):
            t = k / n
            out.append(.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return out
def ring(x):
    hp = half_profile(x)
    loop = [(y, z) for y, z in hp] + [(-y, z) for y, z in reversed(hp[1:-1])]
    return catmull(loop, 4)
XS = [-H + 2 * H * i / 99 for i in range(100)]
bm = bmesh.new()
rings = [[bm.verts.new((x, p.x, p.y)) for p in ring(x)] for x in XS]
N = len(rings[0])
for i in range(len(rings) - 1):
    for j in range(N):
        k = (j + 1) % N; bm.faces.new((rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]))
for end, sgn in ((rings[-1], 1), (rings[0], -1)):           # extrémités arrondies puis face avant / arrière
    prev = end
    for dx, sk in ((.022, .955), (.032, .87)):
        c = sum((v.co for v in end), Vector()) / N
        cur = [bm.verts.new((v.co.x + sgn * dx, c.y + (v.co.y - c.y) * sk, c.z + (v.co.z - c.z) * sk)) for v in end]
        for j in range(N):
            k = (j + 1) % N; bm.faces.new((prev[j], prev[k], cur[k], cur[j]))
        prev = cur
    bm.faces.new(prev)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
me = bpy.data.meshes.new('body'); bm.to_mesh(me); bm.free()
body = link(me, 'WRECK_body')

# passages de roue : booléen avec quatre cylindres
bm = bmesh.new()
for wx, s in WHEELS:
    g = bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=.39, radius2=.39, depth=.7)
    for v in g['verts']: x, y, z = v.co; v.co = Vector((x + wx, z + s * .97, y + WZ + .01))
cm = bpy.data.meshes.new('cut'); bm.to_mesh(cm); bm.free(); cutter = link(cm, 'cut')
activate(body)
bo = body.modifiers.new('B', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.object = cutter; bo.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier='B'); bpy.data.objects.remove(cutter)

# ---------- classement des faces, vitres, capot ----------
NZ = lambda q, sc_=9.: noise.noise(q * sc_)
def window_dist(c):
    """distance au bord (m) d'une vitre latérale, ou None ; renvoie aussi (avant ?)"""
    g = gh(c.x)
    if g < .08: return None
    h = (c.z - z_belt(c.x)) / g
    if not (.1 < h < .86): return None
    xa = 1.0 - (c.z - .965) / .48 * .62 - .085                       # montant de pare-brise
    xc = -1.24 + (c.z - .99) / .435 * .62 + .1                        # montant arrière
    for x0, x1, front in ((-.14, xa, True), (max(-.98, xc), -.25, False)):
        if x0 < c.x < x1:
            return min((h - .1) * g, (.86 - h) * g, c.x - x0, x1 - c.x), front
    return None
BROKEN = {(True, 1), (True, -1), (False, -1)}     # vitres brisées : avant gauche, avant droite, arrière droite
bm = bmesh.new(); bm.from_mesh(body.data); bm.faces.ensure_lookup_table()
pid = bm.faces.layers.int.new('pid')
dele, hood_f, wind_f, rear_f = [], [], [], []
for f in bm.faces:
    c, n = f.calc_center_median(), f.normal
    f[pid] = PAINT
    for wx, s in WHEELS:
        if math.hypot(c.x - wx, c.z - WZ) < .4 and abs(c.y) < .96 and abs(c.y) > .5 and (abs(n.y) < .9 or abs(c.y) < .8): f[pid] = CAVITY
    if f[pid] == CAVITY: continue
    g = gh(c.x)
    if n.z < -.55 or c.z < z_sill(c.x) + .01: f[pid] = CAVITY; continue
    if g > .06 and c.z > z_belt(c.x) + .03:
        if n.x > .3 and .42 < c.x < .98 and abs(c.y) < WT - .05 and n.z > .3: wind_f.append(f); continue
        if n.x < -.3 and -1.2 < c.x < -.66 and abs(c.y) < WT - .055 and n.z > .3: rear_f.append(f); continue
        if abs(n.y) > .4:
            wd = window_dist(c)
            if wd:
                d, front = wd
                if (front, 1 if c.y > 0 else -1) in BROKEN and d > .012 + .05 * max(0, NZ(c, 11)): dele.append(f)
                else: f[pid] = GLASS
                continue
            if abs(c.x + .19) < .05: f[pid] = PLAST          # montant central noir
    if 1.04 < c.x < 2.07 and n.z > .5 and abs(c.y) < half_w(c.x) - .05 and c.z > .74: hood_f.append(f); continue
    if abs(n.y) > .5 and c.z < z_sill(c.x) + .07: f[pid] = PLAST     # bas de caisse
    if c.x > H - .02 and c.z < .5: f[pid] = PLAST                    # pare-chocs avant arraché : structure noire
    if c.x < -H + .25 and c.z < .47 and (n.x < -.3 or abs(n.y) > .5): f[pid] = PLAST   # bandeau du pare-chocs arrière
def split_off(faces, name):
    """copie des faces dans un nouvel objet (même identifiant de pièce)"""
    b2 = bm.copy(); b2.faces.ensure_lookup_table(); b2.faces.index_update()
    keep = {f.index for f in faces}
    bmesh.ops.delete(b2, geom=[f for f in b2.faces if f.index not in keep], context='FACES')
    m2 = bpy.data.meshes.new(name); b2.to_mesh(m2); b2.free(); return link(m2, name)
bm.faces.index_update()
print('faces capot', len(hood_f), 'pare-brise', len(wind_f), 'lunette', len(rear_f), 'vitres cassées', len(dele))
hood = split_off(hood_f, 'hood'); glass1 = split_off(wind_f, 'WRECK_glass'); glass2 = split_off(rear_f, 'WRECK_glass2')
bmesh.ops.delete(bm, geom=dele + hood_f + wind_f + rear_f, context='FACES')
bm.to_mesh(body.data); bm.free()

# ---------- bosses ----------
DENTS = [((-.1, 0, 1.45), .44, .09), ((-.15, -.89, .68), .22, .05), ((.45, -.89, .62), .18, .045), ((-.6, .89, .7), .2, .05),
         ((.3, .89, .6), .16, .04), ((-1.6, -.5, .97), .2, .035), ((-1.8, .4, .95), .15, .03), ((2.2, .62, .62), .26, .085),
         ((1.95, .75, .75), .2, .05), ((-2.2, -.4, .7), .18, .03), ((-1.2, -.89, .6), .14, .03)]
def dent_amount(p):
    d = 0
    for c, r, depth in DENTS:
        q = (p - Vector(c)).length
        if q < r * 2.4: d += depth * math.exp(-(q / r) ** 2)
    return d + max(0, noise.noise(p * 3.2)) * .012 + max(0, noise.noise(p * 9 + Vector((3, 0, 0))) - .3) * .01
for ob in (body, glass1, glass2):
    ob.data.update()
    for v in ob.data.vertices: v.co = v.co - v.normal * dent_amount(v.co)

# capot : soulevé à l'avant (pivot au pare-brise), plié au milieu, épaissi
for v in hood.data.vertices:
    p = v.co; u = (p.x - 1.04) / 1.03
    p.z += .07 * math.exp(-((u - .55) / .11) ** 2) * (1 - .5 * abs(p.y)) + .025 * p.y * u + noise.noise(p * 4) * .01
HM = Matrix.Translation((1.04, 0, .965)) @ Matrix.Rotation(math.radians(-13), 4, 'Y') @ Matrix.Translation((-1.04, 0, -.965))
hood.data.transform(HM)
for p in hood.data.polygons: hood.data.attributes['pid'].data[p.index].value = HOOD
activate(hood); so = hood.modifiers.new('S', 'SOLIDIFY'); so.thickness = .018; bpy.ops.object.modifier_apply(modifier='S')

# ---------- pièces : roues, optiques, habitacle, moteur, accessoires ----------
parts = bmesh.new(); ppid = parts.faces.layers.int.new('pid')
def put(b, pidv, M=None):
    m2 = bpy.data.meshes.new('t'); b.to_mesh(m2); b.free()
    if M is not None: m2.transform(M)
    n0 = len(parts.faces); parts.from_mesh(m2); bpy.data.meshes.remove(m2)
    parts.faces.ensure_lookup_table()
    new = parts.faces[n0:]
    if M is not None and M.determinant() < 0: bmesh.ops.reverse_faces(parts, faces=new)   # symétrie : garder les normales vers l'extérieur
    for f in new: f[ppid] = pidv; f.smooth = True
def box(c, s, pidv, bev=.01, rot=None, seg=2, M0=None):
    b = bmesh.new(); bmesh.ops.create_cube(b, size=1)
    for v in b.verts: v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2]))
    if bev: bmesh.ops.bevel(b, geom=b.edges[:], offset=min(bev, min(s) * .45), segments=seg, affect='EDGES')
    M = Matrix.Translation(c) @ (rot.to_4x4() if rot is not None else Matrix())
    put(b, pidv, M0 @ M if M0 is not None else M)
def cyl(p0, p1, r0, r1, pidv, seg=12):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    b = bmesh.new(); bmesh.ops.create_cone(b, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=d.length)
    M = Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    put(b, pidv, M)
def lathe(prof, seg, pidv, M, close_in=False, groove=None):
    """profil (r, y) tourné autour de l'axe y"""
    b = bmesh.new(); rows = []
    for i, (r, y) in enumerate(prof):
        row = []
        for k in range(seg):
            a_ = 2 * math.pi * k / seg; rr = r
            if groove and groove(i, k): rr -= .006
            row.append(b.verts.new((math.cos(a_) * rr, y, math.sin(a_) * rr)))
        rows.append(row)
    for i in range(len(rows) - 1):
        for k in range(seg):
            q = (k + 1) % seg; b.faces.new((rows[i][k], rows[i][q], rows[i + 1][q], rows[i + 1][k]))
    if close_in: b.faces.new(rows[-1][::-1])
    put(b, pidv, M)

# surface de la carrosserie (pour poser poignées, optiques, plaques)
body.data.update()
bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
def surf(p, d):
    hit = bvh.ray_cast(Vector(p) - Vector(d) * 2, Vector(d))
    return hit[0] if hit[0] is not None else Vector(p)

for k, (wx, s) in enumerate(WHEELS):
    flat = (wx < 0 and s < 0)
    cz = WZ - (.035 if flat else 0)
    cy = s * (HW - .115)
    M = Matrix.Translation((wx, cy, cz)) @ Matrix.Scale(s, 4, Vector((0, 1, 0)))     # côté extérieur en +y local
    tire = [(.2, .095), (.26, .108), (.305, .104), (.326, .088), (WR, .06), (WR, .02), (WR, -.02), (WR, -.06), (.326, -.088), (.305, -.104), (.26, -.108), (.2, -.095)]
    lathe(tire, 60, TIRE, M, groove=lambda i, kk: 4 <= i <= 7 and (kk + (i % 2) * 1) % 3 == 0)
    if flat:   # pneu à plat : écrasé au sol
        for v in parts.verts:
            if (v.co - Vector((wx, cy, cz))).length < .36 and v.co.z < cz - .16:
                v.co.z = cz - .16 - (v.co.z - (cz - .16)) * .2; v.co.x = wx + (v.co.x - wx) * 1.06
    rim = [(0.001, .074), (.045, .072), (.07, .06), (.17, .07), (.195, .082), (.205, .092)]
    lathe(rim, 30, RIM, M)
    lathe([(.2, .09), (.2, -.07), (.17, -.08)], 30, RIM, M)                       # fût de jante
    for i in range(5):                                                             # branches
        ang = 2 * math.pi * i / 5 + k
        R = Matrix.Rotation(ang, 3, 'Y')
        c = M @ R.to_4x4() @ Matrix.Translation((.12, .074, 0))
        box((0, 0, 0), (.15, .022, .036), RIM, .008, M0=c)
    cyl(M @ Vector((0, .01, 0)), M @ Vector((0, -.004, 0)), .155, .155, DISC, 24)  # disque de frein
    box(M @ Vector((-.1, .02, .1)), (.07, .04, .1), PLAST, .012)                   # étrier

# phares, feux, calandre, plaques, clignotants
for s in (1, -1):
    p = surf((3, s * .53, .69), (-1, 0, 0))
    box(p + Vector((.0, 0, 0)), (.06, .3, .12), HEADBROKE if s > 0 else HEAD, .025)
    p = surf((-3, s * .6, .82), (1, 0, 0))
    box(p, (.05, .26, .11), TAIL, .02)
    p = surf((1.62, s * 3, .74), (0, -s, 0))
    box(p, (.07, .02, .025), AMBER, .008)
p = surf((3, 0, .6), (-1, 0, 0)); box(p + Vector((.0, 0, 0)), (.05, .6, .13), GRILLE, .02)
p = surf((3, 0, .46), (-1, 0, 0)); box(p + Vector((.02, 0, 0)), (.02, .52, .11), PLATE, .004)
p = surf((-3, 0, .56), (1, 0, 0)); box(p, (.02, .52, .11), PLATE, .004)
cyl((-H + .1, -.5, .23), (-H - .06, -.5, .23), .03, .03, CHROME)                   # échappement
# poignées de portière
for s in (1, -1):
    for x in (.62, -.5):
        p = surf((x, s * 3, .86), (0, -s, 0)); box(p, (.14, .028, .032), CHROME, .01)
# rétroviseurs : droit en place, gauche arraché qui pend à son câble
p = surf((.9, -3, 1.0), (0, 1, 0)); box(p + Vector((0, -.09, .02)), (.14, .17, .1), MIRROR, .03)
box(p + Vector((0, -.03, 0)), (.05, .06, .03), PLAST, .01)
box((.86, .99, .64), (.13, .16, .1), MIRROR, .03, Matrix.Rotation(.9, 3, 'X') @ Matrix.Rotation(.4, 3, 'Z'))
cyl((.9, .92, 1.0), (.87, .98, .69), .005, .005, PLAST, 6)
# essuie-glaces, antenne
for y0 in (.25, -.3):
    box((1.0, y0, .99), (.03, .5, .012), PLAST, .004, Matrix.Rotation(.25, 3, 'Z'))
cyl((-1.0, 0, 1.4), (-1.1, 0, 1.66), .006, .003, PLAST, 6)
# pare-chocs avant arraché qui pend
b = bmesh.new(); bmesh.ops.create_cube(b, size=1)
for v in b.verts: v.co = Vector((v.co.x * .14, v.co.y * 1.7, v.co.z * .26))
bmesh.ops.bevel(b, geom=b.edges[:], offset=.04, segments=3, affect='EDGES')
bmesh.ops.subdivide_edges(b, edges=[e for e in b.edges if abs(e.verts[0].co.y - e.verts[1].co.y) > .4], cuts=10)
M = Matrix.Translation((2.32, .12, .3)) @ Matrix.Rotation(.3, 4, 'X') @ Matrix.Rotation(-.16, 4, 'Z')
for v in b.verts:
    v.co = M @ v.co; v.co.z -= .09 * max(0, -v.co.y) ** 2; v.co.z = max(v.co.z, .03)
    v.co.x -= .04 * math.exp(-((v.co.y - .5) / .25) ** 2)
put(b, BUMPER)
# compartiment moteur sous le capot
box((1.55, 0, .43), (1.0, 1.55, .02), CAVITY, 0)
box((1.05, 0, .75), (.02, 1.55, .42), CAVITY, 0)
for s in (1, -1): box((1.55, s * .78, .66), (1.0, .02, .5), CAVITY, 0)
box((1.5, .05, .64), (.55, .66, .36), ENGINE, .04)
box((1.5, .05, .86), (.5, .5, .06), ENGINE, .02)
cyl((1.3, -.42, .78), (1.3, -.42, .9), .11, .11, ENGINE, 16)
box((1.8, .52, .7), (.22, .26, .2), PLAST, .02)
box((2.0, 0, .6), (.04, 1.2, .38), GRILLE, .01)
# habitacle
for y in (.37, -.37):
    box((.05, y, .48), (.52, .5, .14), FABRIC, .05)
    box((-.2, y, .8), (.13, .48, .56), FABRIC, .05, Matrix.Rotation(-.22, 3, 'Y'))
    box((-.27, y, 1.13), (.09, .26, .15), FABRIC, .04)
box((-.78, 0, .48), (.52, 1.36, .14), FABRIC, .05)
box((-1.0, 0, .78), (.13, 1.36, .5), FABRIC, .05, Matrix.Rotation(-.25, 3, 'Y'))
box((.82, 0, .86), (.36, 1.56, .16), DASH, .05)
box((.86, 0, .62), (.22, 1.5, .34), DASH, .04)
box((.38, 0, .48), (.5, .22, .2), DASH, .03)
cyl((.38, 0, .58), (.42, 0, .72), .008, .008, CHROME, 8)
R = Matrix.Translation((.52, .37, .98)) @ Matrix.Rotation(math.radians(-62), 4, 'Y')
lathe([(.17, .0), (.185, .012), (.2, 0), (.185, -.012), (.17, 0)], 24, PLAST, R @ Matrix.Rotation(math.pi / 2, 4, 'X'))
cyl((.52, .37, .98), (.78, .37, .82), .02, .025, PLAST, 8)
box((-.8, 0, .32), (2.4, 1.6, .02), CAVITY, 0)                                     # plancher
m2 = bpy.data.meshes.new('parts'); parts.to_mesh(m2); parts.free(); pob = link(m2, 'parts')

# assemblage
activate(body); hood.select_set(True); pob.select_set(True); bpy.ops.object.join()
car = body
for p in car.data.polygons: p.use_smooth = True
# ---------- dépliage UV ----------
activate(car); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=.004, area_weight=0.)
bpy.ops.object.mode_set(mode='OBJECT')
tris = sum(len(p.vertices) - 2 for p in car.data.polygons)
print('triangles carrosserie', tris, 'vitres', sum(len(p.vertices) - 2 for g in (glass1, glass2) for p in g.data.polygons))

# pare-brise et lunette : UV pour la texture « verre étoilé » de la page
for g, v0, sgn in ((glass1, .5, 1), (glass2, .5, -1)):
    me = g.data; uv = me.uv_layers.new(name='UVMap')
    zs = [v.co.z for v in me.vertices]; z0, z1 = min(zs), max(zs); ys = [v.co.y for v in me.vertices]; y0, y1 = min(ys), max(ys)
    for lp in me.loops:
        co = me.vertices[lp.vertex_index].co
        uv.data[lp.index].uv = ((co.y - y0) / (y1 - y0) if sgn > 0 else (y1 - co.y) / (y1 - y0), v0 + sgn * .5 * (co.z - z0) / (z1 - z0))
    for p in me.polygons: p.use_smooth = True

# ---------- cuisson : position, normale, pièce, occlusion ----------
gm = bpy.data.meshes.new('ground'); gm.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)]); ground = link(gm, 'ground')
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 1
sc.world = bpy.data.worlds.new('W'); sc.world.light_settings.distance = .8
bk = sc.render.bake; bk.margin = 6; bk.use_clear = True; bk.target = 'IMAGE_TEXTURES'
mat = bpy.data.materials.new('bake'); mat.use_nodes = True; nt = mat.node_tree
for nd in list(nt.nodes): nt.nodes.remove(nd)
out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission'); nt.links.new(em.outputs[0], out.inputs[0])
geo = nt.nodes.new('ShaderNodeNewGeometry'); att = nt.nodes.new('ShaderNodeAttribute'); att.attribute_name = 'pid'
ma = nt.nodes.new('ShaderNodeVectorMath'); ma.operation = 'MULTIPLY_ADD'
ima = nt.nodes.new('ShaderNodeTexImage'); nt.nodes.active = ima
car.data.materials.clear(); car.data.materials.append(mat)
for g in (glass1, glass2): g.hide_render = True
def bake(kind, src, size, flt=True):
    img = bpy.data.images.new(kind, size, size, alpha=True, float_buffer=flt); img.generated_color = (0, 0, 0, 0)
    ima.image = img
    if src == 'pos': ma.inputs[1].default_value = (1 / 6,) * 3; ma.inputs[2].default_value = (.5,) * 3; nt.links.new(geo.outputs['Position'], ma.inputs[0]); nt.links.new(ma.outputs[0], em.inputs[0])
    elif src == 'nrm': ma.inputs[1].default_value = (.5,) * 3; ma.inputs[2].default_value = (.5,) * 3; nt.links.new(geo.outputs['Normal'], ma.inputs[0]); nt.links.new(ma.outputs[0], em.inputs[0])
    elif src == 'pid':
        dv = nt.nodes.new('ShaderNodeMath'); dv.operation = 'DIVIDE'; dv.inputs[1].default_value = 32
        nt.links.new(att.outputs['Fac'], dv.inputs[0]); nt.links.new(dv.outputs[0], em.inputs[0])
    activate(car)
    if kind == 'ao': sc.cycles.samples = 96; bpy.ops.object.bake(type='AO')
    else: sc.cycles.samples = 1; bpy.ops.object.bake(type='EMIT')
    a_ = np.empty(size * size * 4, np.float32); img.pixels.foreach_get(a_)
    return a_.reshape(size, size, 4)
POS = bake('pos', 'pos', TEX); NRM = bake('nrm', 'nrm', TEX); PID = bake('pid', 'pid', TEX)
AO = bake('ao', None, TEX // 2, False)
print('cuisson faite')

# ---------- matériaux texel par texel ----------
mask = POS[..., 3] > .5
P = (POS[..., :3][mask] - .5) * 6; Nn = NRM[..., :3][mask] * 2 - 1; ID = np.rint(PID[..., 0][mask] * 32).astype(int)
from PIL import Image
aoi = Image.fromarray((AO[..., 0] * 255).astype(np.uint8)).resize((TEX, TEX), Image.BILINEAR)
ao = (np.asarray(aoi, np.float32) / 255)[mask]
x, y, z = P[:, 0], P[:, 1], P[:, 2]
def vnoise(Q, seed=0):
    Qi = np.floor(Q).astype(np.int64); f = Q - Qi; u = f * f * (3 - 2 * f)
    def h(dx, dy, dz):
        n = (Qi[:, 0] + dx) * 73856093 ^ (Qi[:, 1] + dy) * 19349663 ^ (Qi[:, 2] + dz) * 83492791 ^ seed * 2654435761
        n = (n ^ (n >> 13)) * 1274126177; return ((n ^ (n >> 16)) & 0xffff).astype(np.float32) / 65535
    r = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (u[:, 0] if dx else 1 - u[:, 0]) * (u[:, 1] if dy else 1 - u[:, 1]) * (u[:, 2] if dz else 1 - u[:, 2])
                r = r + w * h(dx, dy, dz)
    return r * 2 - 1
def fbm(Q, oct_=4, seed=0):
    r, a_, f = 0, .5, 1
    for i in range(oct_): r = r + a_ * vnoise(Q * f, seed + i); a_ *= .5; f *= 2.03
    return r
n1 = fbm(P * 3, 4, 1); n2 = vnoise(P * 28, 7); n3 = fbm(P * 9, 3, 3)
col = np.zeros((len(P), 3), np.float32); rough = np.full(len(P), .7, np.float32); metal = np.zeros(len(P), np.float32)
def setc(sel, hexc, r_, m_, var=.06):
    c = to_lin(srgb(hexc)); col[sel] = c * (1 + n1[sel, None] * var); rough[sel] = r_; metal[sel] = m_
is_paint = np.isin(ID, [PAINT, HOOD, MIRROR, BUMPER])
setc(is_paint, '#8e1b1e', .3, .35, .05)
setc(ID == TIRE, '#161616', .9, 0, .1); setc(ID == RIM, '#a9aeb3', .28, .9, .04); setc(ID == PLAST, '#19191a', .62, 0, .12)
setc(ID == CHROME, '#d6d8da', .12, 1, .02); setc(ID == FABRIC, '#2a2b2f', .95, 0, .15); setc(ID == DASH, '#1d1e20', .7, 0, .08)
setc(ID == GLASS, '#0c1216', .04, 0, .0); setc(ID == ENGINE, '#4c4d4f', .6, .5, .15); setc(ID == GRILLE, '#121212', .6, 0, .1)
setc(ID == DISC, '#6f6a64', .45, .7, .1); setc(ID == CAVITY, '#0b0b0b', .95, 0, .2); setc(ID == AMBER, '#d98a1c', .15, 0, .02)
# phares : réflecteur chromé, glace striée ; phare gauche brisé
sel = ID == HEAD; rr = np.hypot(np.mod(y[sel] - .03, .15) - .075, z[sel] - .69); col[sel] = to_lin(srgb('#d9dfe3')) * (.75 + .25 * np.cos(rr * 140))[:, None]; rough[sel] = .08; metal[sel] = .8
sel = ID == HEADBROKE; col[sel] = to_lin(srgb('#0d0e0f')); rough[sel] = .4
sh = sel & (np.abs(vnoise(P * 60, 9)) > .55); col[sh] = to_lin(srgb('#c8d2d8')); rough[sh] = .05; metal[sh] = .6
sel = ID == TAIL; col[sel] = to_lin(srgb('#9a0f12')) * (.8 + .2 * np.cos(z[sel] * 260))[:, None]; rough[sel] = .12
sel = ID == TAIL; amb = sel & (np.abs(y) < .55); col[amb] = to_lin(srgb('#e8e4dc')) * .9
# plaques (blanches, bande bleue, caractères)
sel = ID == PLATE
if sel.any():
    from PIL import ImageDraw, ImageFont
    pl = Image.new('RGB', (520, 110), '#ecece6'); dr = ImageDraw.Draw(pl)
    dr.rectangle((0, 0, 44, 110), fill='#1f3f9e'); dr.rectangle((476, 0, 520, 110), fill='#1f3f9e')
    try: ft = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 74); fs = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 26)
    except Exception: ft = fs = ImageFont.load_default()
    dr.text((260, 56), 'GV-427-KB', fill='#101010', anchor='mm', font=ft); dr.text((22, 84), 'F', fill='white', anchor='mm', font=fs)
    dr.rectangle((2, 2, 517, 107), outline='#101010', width=3)
    pa = to_lin(np.asarray(pl, np.float32) / 255)
    front = x[sel] > 0
    u = np.where(front, (y[sel] + .26) / .52, (.26 - y[sel]) / .52); zc = np.where(front, .46, .56)
    v = (zc + .055 - z[sel]) / .11
    ui = np.clip((u * 519).astype(int), 0, 519); vi = np.clip((v * 109).astype(int), 0, 109)
    col[sel] = pa[vi, ui]; rough[sel] = .45
# peinture : joints, baguette, trappe à carburant, poussière, rayures, éclats
side = np.abs(Nn[:, 1]) > .55
seam = np.zeros(len(P), np.float32)
belt = np.array([z_belt(t) for t in np.linspace(-H, H, 400)])
zbx = np.interp(x, np.linspace(-H, H, 400), belt)
for sx in (.93, -.19, -.98):
    d = np.abs(x - sx); seam = np.maximum(seam, np.exp(-(d / .0035) ** 2) * (side & (z > .3) & (z < zbx + .5)))
d = np.abs(np.abs(np.hypot(x + 1.62, z - .8)) - .065); seam = np.maximum(seam, np.exp(-(d / .003) ** 2) * (side & (y < 0)))
top = Nn[:, 2] > .5
d = np.abs(x + 1.4); seam = np.maximum(seam, np.exp(-(d / .0035) ** 2) * (top & (np.abs(y) < .75) & (z > .85)))
for c_ in (.62, -.5):   # creux sous les poignées
    seam = np.maximum(seam, .5 * np.exp(-(((x - c_) / .07) ** 2 + ((z - .86) / .03) ** 2)) * side)
pm = is_paint & (ID != BUMPER)
col[pm] *= (1 - .85 * seam[pm])[:, None]
strip = side & (np.abs(z - .6) < .012) & (x > -1.05) & (x < .95) & pm
col[strip] = to_lin(srgb('#1a1a1a')); rough[strip] = .5; metal[strip] = 0
seal = (ID == PAINT) & side & (z > zbx + .015) & (z < zbx + .04); col[seal] = to_lin(srgb('#111111')); rough[seal] = .6; metal[seal] = 0
rng = np.random.default_rng(5)
scr = np.zeros(len(P), bool)
for k in range(48):   # rayures : segments dans le plan du flanc (x, z) ou du dessus (x, y)
    on_top = k >= 38
    x0 = rng.uniform(-2.1, 2.1); z0 = rng.uniform(.4, .95) if not on_top else rng.uniform(-.7, .7)
    ang = rng.normal(0, .25) + (rng.uniform(0, math.pi) if on_top else 0); L = rng.uniform(.15, 1.0 if k < 14 else .45)
    dx, dz = math.cos(ang) * L, math.sin(ang) * L
    sidesel = (top if on_top else side & ((y > 0) if k % 2 else (y < 0)))
    q2 = y if on_top else z
    t = np.clip(((x - x0) * dx + (q2 - z0) * dz) / (L * L), 0, 1)
    dd = np.hypot(x - x0 - t * dx, q2 - z0 - t * dz)
    w = rng.uniform(.003, .006) * (1 + .3 * np.sin(t * 17))
    scr |= sidesel & (dd < w)
# rayure à la clé tout le long du flanc gauche
kk = side & (y > 0) & (np.abs(z - (.78 + .03 * np.sin(x * 4) + .01 * np.sin(x * 23))) < .0035) & (x > -1.9) & (x < 1.7)
scr |= kk
sm_ = pm & scr; col[sm_] = to_lin(srgb('#c9c6c1')) * (.85 + .15 * n2[sm_, None]); rough[sm_] = .55; metal[sm_] = .6
chip = pm & (n2 > .88) & (n3 > .3); col[chip] = to_lin(srgb('#9b9a94')); rough[chip] = .7; metal[chip] = 0
chip2 = pm & (vnoise(P * 70, 4) > .94); col[chip2] = to_lin(srgb('#b8bbbe')); rough[chip2] = .35; metal[chip2] = .9
# traces de semelles poussiéreuses sur le toit, le capot et le coffre
for k in range(14):
    cx_, cy_, ang = [(-.1, .1), (-.25, -.15), (.05, -.05), (-.45, .2), (1.4, .3), (1.6, -.2), (-1.7, .1)][k % 7] + (rng.uniform(0, 6.3),)
    cx_ += rng.normal(0, .12); cy_ += rng.normal(0, .12)
    ca, sa = math.cos(ang), math.sin(ang)
    u = (x - cx_) * ca + (y - cy_) * sa; v = -(x - cx_) * sa + (y - cy_) * ca
    sole = top & (((u / .14) ** 2 + (v / .05) ** 2 < 1) | (((u - .17) / .05) ** 2 + (v / .045) ** 2 < 1))
    tread = sole & (np.mod(u * 60, 1) < .55)
    col[tread] = col[tread] * .5 + to_lin(srgb('#8d8270')) * .5; rough[tread] = .85
# poussière vers le bas, suie autour du moteur en feu
dirt = np.clip((.62 - z) / .4, 0, 1) * (.55 + .45 * n3)
dirt *= ~np.isin(ID, [CAVITY, FABRIC, DASH, GLASS])
col = col * (1 - .6 * dirt[:, None]) + to_lin(srgb('#5b4e3e')) * (.6 * dirt[:, None])
rough = rough + (1 - rough) * dirt * .7
ds = np.hypot(np.hypot(x - 1.55, y * .9), (z - .8) * 1.3)
soot = np.clip(1.25 - ds / .95, 0, 1) ** 1.3 * (.7 + .5 * n1)
soot = np.clip(soot + np.clip(np.where(ID == ENGINE, .7, 0) + np.where(ID == HOOD, .25, 0), 0, 1) * (.6 + .4 * n3), 0, 1)
soot *= ~np.isin(ID, [FABRIC, DASH])
col = col * (1 - .9 * soot[:, None]) + to_lin(srgb('#0c0a09')) * .9 * soot[:, None]
burnt = soot > .75; col[burnt & is_paint] = col[burnt & is_paint] * .6 + to_lin(srgb('#3a3a38')) * .4
rough = rough + (.95 - rough) * soot; metal = metal * (1 - soot)
# occlusion
col *= (.25 + .75 * ao[:, None] ** 1.3)
A = np.zeros((TEX, TEX, 3), np.float32); A[mask] = to_srgb(col)
RM = np.zeros((TEX, TEX, 3), np.float32); RM[..., 1] = .9; RM[mask, 1] = np.clip(rough, .03, 1); RM[mask, 2] = np.clip(metal, 0, 1)
A_img = Image.fromarray((np.flipud(A) * 255 + .5).astype(np.uint8)); A_img.save(os.path.join(DIR, 'wreck_albedo.webp'), quality=88, method=6)
R_img = Image.fromarray((np.flipud(RM) * 255 + .5).astype(np.uint8)).resize((TEX // 2, TEX // 2), Image.BILINEAR); R_img.save(os.path.join(DIR, 'wreck_rm.webp'), quality=85, method=6)
print('textures', os.path.getsize(os.path.join(DIR, 'wreck_albedo.webp')), os.path.getsize(os.path.join(DIR, 'wreck_rm.webp')))

if RENDER:
    for g in (glass1, glass2): g.hide_render = False
    pmat = bpy.data.materials.new('prev'); pmat.use_nodes = True; nt2 = pmat.node_tree; bs = nt2.nodes['Principled BSDF']
    ia = nt2.nodes.new('ShaderNodeTexImage'); ia.image = bpy.data.images.load(os.path.join(DIR, 'wreck_albedo.webp'))
    ir = nt2.nodes.new('ShaderNodeTexImage'); ir.image = bpy.data.images.load(os.path.join(DIR, 'wreck_rm.webp')); ir.image.colorspace_settings.name = 'Non-Color'
    sp = nt2.nodes.new('ShaderNodeSeparateColor'); nt2.links.new(ir.outputs[0], sp.inputs[0])
    nt2.links.new(ia.outputs[0], bs.inputs['Base Color']); nt2.links.new(sp.outputs[1], bs.inputs['Roughness']); nt2.links.new(sp.outputs[2], bs.inputs['Metallic'])
    car.data.materials.clear(); car.data.materials.append(pmat)
    gmt = bpy.data.materials.new('g'); gmt.use_nodes = True; gb = gmt.node_tree.nodes['Principled BSDF']; gb.inputs['Base Color'].default_value = (.03, .05, .06, 1); gb.inputs['Roughness'].default_value = .05
    for g in (glass1, glass2): g.data.materials.append(gmt)
    gr = bpy.data.materials.new('gr'); gr.use_nodes = True; gr.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.42, .36, .28, 1); ground.data.materials.append(gr)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    v = os.environ.get('VIEW', 'a')
    if v == 'a': cam.location = (5.4, -4.4, 2.2); cam.rotation_euler = (math.radians(72), 0, math.radians(51))
    elif v == 'b': cam.location = (-5.2, 4.6, 2.4); cam.rotation_euler = (math.radians(70), 0, math.radians(229))
    else: cam.location = (3.4, 2.6, 2.6); cam.rotation_euler = (math.radians(58), 0, math.radians(128))
    cam.data.lens = 34
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.5; sun.rotation_euler = (math.radians(45), 0, math.radians(-30)); sc.collection.objects.link(sun)
    sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.55, .65, .8, 1)
    sc.cycles.samples = 64; sc.render.resolution_x, sc.render.resolution_y = 1200, 700; sc.render.filepath = RENDER
    bpy.ops.render.render(write_still=True)

# matériaux d'export : une image suffit pour que l'exporteur garde les UV (les vrais matériaux sont faits dans la page)
img_a = bpy.data.images.load(os.path.join(DIR, 'wreck_albedo.webp'))
for ob, nm in ((car, 'wreck'), (glass1, 'crack'), (glass2, 'crack')):
    m = bpy.data.materials.get(nm + '_x')
    if not m:
        m = bpy.data.materials.new(nm + '_x'); m.use_nodes = True; ti = m.node_tree.nodes.new('ShaderNodeTexImage'); ti.image = img_a
        m.node_tree.links.new(ti.outputs[0], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    ob.data.materials.clear(); ob.data.materials.append(m)
for o in bpy.context.selected_objects: o.select_set(False)
for ob in (car, glass1, glass2):
    for at in [at for at in ob.data.attributes if at.name == 'pid']: ob.data.attributes.remove(at)
    ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_normals=True, export_texcoords=True,
                          export_materials='EXPORT', export_image_format='NONE', export_yup=True, export_apply=True, export_vertex_color='NONE')
print('ok', OUT)
