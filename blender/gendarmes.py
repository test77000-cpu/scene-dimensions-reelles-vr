# Gendarmes mobiles en tenue de maintien de l'ordre, modélisés en détail pour la scène VR de la caserne Augereau.
# Lancer : bl/bin/python gendarmes.py -- sortie.glb [rendu.png]
# Variantes : G0 bouclier + bâton le long du corps, G1 bouclier + bâton levé, G2 chef de groupe (radio, visière relevée),
#             G3 tireur LBD 40 en joue, G4 grenadier avec lanceur Cougar.
# Corps : squelette en fil de fer + modificateur Skin ; protections (plastron, épaulières, protège-bras, cuissards,
# genouillères, jambières), casque à visière et couvre-nuque, ceinturon et équipements : maillages construits à la main.
# Couleurs dans les sommets, occlusion ambiante calculée par Cycles ; inscriptions (GENDARMERIE, écusson, matricule)
# en quadrilatères texturés (atlas dessiné dans la page).
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, noise

args = sys.argv[sys.argv.index('--') + 1:]
OUT = args[0]
RENDER = args[1] if len(args) > 1 else None
random.seed(12)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpfb_lib as ML   # corps et visages MakeHuman (extension MPFB)
HEAD = Vector((0, -.045, .005))   # le casque, la visière et l'inscription du casque suivent la tête MakeHuman (plus en avant)

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1.0]

# ---------- matériaux (couleur réelle choisie dans la page ; ici pour le rendu de contrôle) ----------
MATS = {}
def mat(name):
    if name in MATS:
        try: MATS[name].name; return MATS[name]
        except ReferenceError: pass
    m = bpy.data.materials.new(name); m.use_nodes = True; m.use_fake_user = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = .7
    if name == 'body':
        ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'Col'
        nt.links.new(ca.outputs['Color'], b.inputs['Base Color'])
    elif name in ('visor', 'shield'):
        b.inputs['Base Color'].default_value = (.4, .48, .55, 1); b.inputs['Alpha'].default_value = .3; b.inputs['Roughness'].default_value = .05
    else:
        b.inputs['Base Color'].default_value = (.85, .85, .85, 1)
    MATS[name] = m; return m

def link(me, name, matname='body'):
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    me.materials.append(mat(matname)); return ob

# ---------- couleurs ----------
NAVY = lin('#212c45')      # tenue bleu nuit
NAVY2 = lin('#26324d')
ARMOR = lin('#1c1f25')     # coques noires
ARMOR2 = lin('#2a2d35')    # rembourrages
STRAP = lin('#0d0e10')
METAL = lin('#8d9298')
HELM = lin('#1f2c4b')      # casque bleu foncé
BOOT = lin('#0c0c0d')
GLOVE = lin('#121213')

def paint(bm, col, layer, faces=None, fabric=0., seed=0.):
    """couleur par coin ; fabric : grain de tissu calculé au sommet (pas de couture entre faces)"""
    for f in (faces if faces is not None else bm.faces):
        for l in f.loops:
            if fabric:
                q = l.vert.co
                m = 1 + noise.noise(q * 11 + Vector((seed, 0, 0))) * fabric + noise.noise(q * 45) * fabric * .45
                l[layer] = [min(1, x * m) for x in col[:3]] + [1]
            else:
                l[layer] = col

class Part:
    """accumule des maillages colorés dans un seul bmesh (un objet par personnage)"""
    def __init__(self, name):
        self.name = name; self.bm = bmesh.new(); self.col = self.bm.loops.layers.float_color.new('Base')
        self.uv = self.bm.loops.layers.uv.new('UVMap')
    def add_bm(self, src, col, fabric=0., smooth=True, M=None):
        """copie un bmesh source (déjà construit) dans la pièce, avec couleur"""
        me = bpy.data.meshes.new('tmp'); src.to_mesh(me); src.free()
        if M is not None: me.transform(M)
        n0 = len(self.bm.faces)
        self.bm.from_mesh(me); bpy.data.meshes.remove(me)
        self.bm.faces.ensure_lookup_table()
        fs = self.bm.faces[n0:]
        for f in fs: f.smooth = smooth
        if col is not None: paint(self.bm, col, self.col, fs, fabric, random.random() * 50)
        return fs
    def obj(self, matname='body'):
        me = bpy.data.meshes.new(self.name); self.bm.normal_update(); self.bm.to_mesh(me); self.bm.free()
        return link(me, self.name, matname)

# ---------- formes de base (renvoient un bmesh) ----------
def bm_sphere(c, s, seg=12, rings=8, cut=None, keep=None):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1)
    if cut is not None: bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < cut - 1e-4], context='VERTS')
    if keep is not None: bmesh.ops.delete(bm, geom=[v for v in bm.verts if not keep(v.co)], context='VERTS')
    for v in bm.verts: v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2])) + Vector(c)
    return bm

def bm_box(c, s, bevel=.01, seg=2, rot=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2]))
    if bevel > 0: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, profile=.5, affect='EDGES')
    M = Matrix.Translation(Vector(c)) @ (rot.to_4x4() if rot else Matrix())
    for v in bm.verts: v.co = M @ v.co
    return bm

def bm_cyl(p0, p1, r0, r1, seg=12, caps=True):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=seg, radius1=r0, radius2=r1, depth=max(d.length, 1e-4))
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    M = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
    for v in bm.verts: v.co = M @ v.co
    return bm

def bm_tube(pts, r, seg=8, closed=False):
    """tube continu le long d'une polyligne (anneaux orientés par la tangente)"""
    pts = [Vector(p) for p in pts]; n = len(pts); bm = bmesh.new(); rings = []
    ref = Vector((0, 0, 1))
    for i, p in enumerate(pts):
        a = pts[(i - 1) % n] if (closed or i > 0) else p; b = pts[(i + 1) % n] if (closed or i < n - 1) else p
        t = (b - a).normalized()
        if abs(t.dot(ref)) > .95: ref = Vector((1, 0, 0))
        u = t.cross(ref).normalized(); w = t.cross(u)
        rings.append([bm.verts.new(p + (u * math.cos(2 * math.pi * j / seg) + w * math.sin(2 * math.pi * j / seg)) * r) for j in range(seg)])
    for i in range(n if closed else n - 1):
        A, B = rings[i], rings[(i + 1) % n]
        for j in range(seg): bm.faces.new((A[j], A[(j + 1) % seg], B[(j + 1) % seg], B[j]))
    if not closed:
        bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm

def bm_wrap(p0, p1, r0, r1, front, span=200, th=.012, seg=12, rows=4, bulge=0., flare=0.):
    """coque cintrée autour d'un membre (de p0 à p1), centrée sur la direction « front », d'épaisseur th"""
    p0, p1 = Vector(p0), Vector(p1); ax = (p1 - p0); L = ax.length; ax.normalize()
    u = Vector(front); u = (u - ax * u.dot(ax)).normalized(); w = ax.cross(u)
    bm = bmesh.new(); O, I = [], []
    for i in range(rows + 1):
        t = i / rows; r = (r0 + (r1 - r0) * t) * (1 + bulge * math.sin(math.pi * t)) + flare * (abs(t - .5) * 2) ** 3
        c = p0 + ax * (L * t); ro, ri = [], []
        for j in range(seg + 1):
            a = math.radians(-span / 2 + span * j / seg); d = u * math.cos(a) + w * math.sin(a)
            ro.append(bm.verts.new(c + d * r)); ri.append(bm.verts.new(c + d * (r - th)))
        O.append(ro); I.append(ri)
    for i in range(rows):
        for j in range(seg):
            bm.faces.new((O[i][j], O[i][j + 1], O[i + 1][j + 1], O[i + 1][j]))
            bm.faces.new((I[i][j], I[i + 1][j], I[i + 1][j + 1], I[i][j + 1]))
    for j in range(seg):   # tranches haut et bas
        bm.faces.new((O[0][j], I[0][j], I[0][j + 1], O[0][j + 1]))
        bm.faces.new((O[rows][j], O[rows][j + 1], I[rows][j + 1], I[rows][j]))
    for i in range(rows):  # tranches latérales
        bm.faces.new((O[i][0], O[i + 1][0], I[i + 1][0], I[i][0]))
        bm.faces.new((O[i][seg], I[i][seg], I[i + 1][seg], O[i + 1][seg]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm

def bm_loft(rings, seg=28, cap0=True, cap1=True, ex=2.4):
    """tube à sections superelliptiques : rings = [(z, rx, ry, cy)]"""
    bm = bmesh.new(); R = []
    for z, rx, ry, cy in rings:
        row = []
        for j in range(seg):
            a = 2 * math.pi * j / seg; ca, sa = math.cos(a), math.sin(a)
            x = rx * math.copysign(abs(sa) ** (2 / ex), sa); y = cy - ry * math.copysign(abs(ca) ** (2 / ex), ca)
            row.append(bm.verts.new((x, y, z)))
        R.append(row)
    for a_, b_ in zip(R, R[1:]):
        for j in range(seg):
            k = (j + 1) % seg; bm.faces.new((a_[j], a_[k], b_[k], b_[j]))
    if cap0: bm.faces.new(list(reversed(R[0])))
    if cap1: bm.faces.new(R[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm

def se(a, rx, ry, cy, out=0.):
    ex = 2.4; sa, ca = math.sin(a), math.cos(a)
    return Vector(((rx + out) * math.copysign(abs(sa) ** (2 / ex), sa), cy - (ry + out) * math.copysign(abs(ca) ** (2 / ex), ca)))

VEST = [(.975, .212, .158, 0), (1.06, .214, .162, -.004), (1.09, .215, .163, -.006), (1.17, .232, .17, -.01), (1.2, .236, .172, -.012),
        (1.29, .252, .178, -.016), (1.32, .254, .177, -.016), (1.39, .248, .168, -.012), (1.43, .215, .148, -.006)]
def vest_at(z):
    for (z0, *a), (z1, *b) in zip(VEST, VEST[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0); return [x + (y - x) * t for x, y in zip(a, b)]
    return list(VEST[0][1:] if z < VEST[0][0] else VEST[-1][1:])

def bm_shell(z0, z1, a0, a1, out, th, seg=16, rows=6, bulge=0.):
    """coque qui épouse le gilet (superellipse), entre deux hauteurs et deux angles (degrés, 0 = devant)"""
    bm = bmesh.new(); O, I = [], []
    for i in range(rows + 1):
        z = z0 + (z1 - z0) * i / rows; rx, ry, cy = vest_at(z); b = out + bulge * math.sin(math.pi * i / rows)
        O.append([bm.verts.new(se(math.radians(a0 + (a1 - a0) * j / seg), rx, ry, cy, b + th).to_3d() + Vector((0, 0, z))) for j in range(seg + 1)])
        I.append([bm.verts.new(se(math.radians(a0 + (a1 - a0) * j / seg), rx, ry, cy, b).to_3d() + Vector((0, 0, z))) for j in range(seg + 1)])
    for i in range(rows):
        for j in range(seg):
            bm.faces.new((O[i][j], O[i + 1][j], O[i + 1][j + 1], O[i][j + 1])); bm.faces.new((I[i][j], I[i][j + 1], I[i + 1][j + 1], I[i + 1][j]))
    for j in range(seg):
        bm.faces.new((O[0][j], O[0][j + 1], I[0][j + 1], I[0][j])); bm.faces.new((O[rows][j], I[rows][j], I[rows][j + 1], O[rows][j + 1]))
    for i in range(rows):
        bm.faces.new((O[i][0], I[i][0], I[i + 1][0], O[i + 1][0])); bm.faces.new((O[i][seg], O[i + 1][seg], I[i + 1][seg], I[i][seg]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm

def ik(S, W, hint, a=.30, b=.27):
    S, W, hint = Vector(S), Vector(W), Vector(hint)
    d = W - S; L = min(d.length, a + b - 1e-3); dn = d.normalized()
    x = (a * a - b * b + L * L) / (2 * L); h = math.sqrt(max(a * a - x * x, 0))
    perp = (hint - dn * hint.dot(dn)).normalized()
    E = S + dn * x + perp * h
    Wr = S + dn * L if d.length > a + b else W
    return E, Wr

def dist_seg(p, a, b):
    ab = b - a; t = max(0, min(1, (p - a).dot(ab) / ab.length_squared)); return (p - (a + ab * t)).length

# ---------- corps (tenue) ----------
G, SHW, ST, KF = 1.12, 1.06, .075, .035
def body(P, arms):
    """renvoie le bmesh du corps en tenue, les articulations et les mains"""
    V, R, E = [], [], []
    def v(p, r): V.append(Vector(p)); R.append(r); return len(V) - 1
    def e(a, b, lab): E.append((a, b, lab))
    pel = v((0, 0, .95), (.17 * G, .128 * G)); wai = v((0, -.005, 1.1), (.152 * G, .114 * G))
    che = v((0, -.012, 1.3), (.19 * G * SHW, .132 * G)); nek = v((0, .005, 1.47), (.06, .06)); top = v((0, .01, 1.55), (.05, .052))
    e(pel, wai, 'torso'); e(wai, che, 'torso'); e(che, nek, 'neck'); e(nek, top, 'neck')
    J = {}
    for s in (-1, 1):
        k = 'L' if s > 0 else 'R'
        hip = v((s * .09, .005, .9), (.105 * G, .105 * G)); thi = v((s * (.095 + ST * .3), -KF * .5, .7), (.092 * G, .094 * G))
        kne = v((s * (.1 + ST * .6), -KF, .5), (.07, .072)); caf = v((s * (.1 + ST * .8), .012 - KF * .5, .33), (.07, .076))
        ank = v((s * (.1 + ST), .01, .12), (.058, .06)); hee = v((s * (.1 + ST), .05, .055), (.055, .05)); toe = v((s * (.105 + ST), -.15, .05), (.06, .045))
        e(pel, hip, 'pelvis'); e(hip, thi, 'leg'); e(thi, kne, 'leg'); e(kne, caf, 'leg'); e(caf, ank, 'leg'); e(ank, toe, 'foot'); e(ank, hee, 'foot')
        J['hip' + k], J['kne' + k], J['ank' + k], J['toe' + k] = V[hip], V[kne], V[ank], V[toe]
    hands = {}
    for s in (-1, 1):
        k = 'L' if s > 0 else 'R'
        S = Vector((s * .19 * SHW, 0, 1.41)); W, hint, hdir = arms(s)
        El, Wr = ik(S, W, hint)
        H = Wr + (Vector(hdir).normalized() if hdir else (Wr - El).normalized()) * .08
        sh = v(S, (.075, .072)); bi = v((S + El) / 2, (.062, .062)); el = v(El, (.052, .052)); fo = v(El + (Wr - El) * .35, (.054, .054))
        wr = v(Wr, (.04, .04)); ha = v(H, (.052, .03))
        e(che, sh, 'torso'); e(sh, bi, 'arm'); e(bi, el, 'arm'); e(el, fo, 'forearm'); e(fo, wr, 'forearm'); e(wr, ha, 'hand')
        hands[s] = (H, Wr, El, S)
    me = bpy.data.meshes.new('skin'); me.from_pydata([tuple(p) for p in V], [(a, b) for a, b, _ in E], [])
    ob = bpy.data.objects.new('skin', me); sc.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects: o.select_set(False)
    ob.select_set(True)
    sk = ob.modifiers.new('Skin', 'SKIN'); sk.branch_smoothing = .45
    for i, r in enumerate(R): me.skin_vertices[0].data[i].radius = r
    me.skin_vertices[0].data[pel].use_root = True
    sub = ob.modifiers.new('Sub', 'SUBSURF'); sub.levels = 2
    dec = ob.modifiers.new('Dec', 'DECIMATE'); dec.ratio = .38
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new(); bm.from_object(ob, dg); bm.normal_update()
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    for z in (.03, .14, .23):   # limites des rangers (semelle, tige)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1))
    # plis de tissu : léger relief au coude, au genou, à la taille
    for vt in bm.verts:
        p = vt.co; n = noise.noise(p * 14 + Vector((P['seed'], 0, 0)))
        if p.z > .25: vt.co += vt.normal * n * .004
    col = bm.loops.layers.float_color.new('Base'); uvl = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        p = f.calc_center_median()
        lab = min((dist_seg(p, V[a], V[b]), l) for a, b, l in E)[1]
        z = p.z
        if z < .03: c, fab = lin('#1e1e1e'), 0
        elif z < .23 and lab in ('foot', 'leg'): c, fab = BOOT, .05
        elif lab == 'hand': c, fab = GLOVE, .04
        elif lab == 'neck' and z > 1.44: c, fab = P['skin'], 0
        else: c, fab = (NAVY2 if lab in ('arm', 'forearm') else NAVY), .1
        paint(bm, c, col, [f], fab, P['seed'])
        f.smooth = True
    J.update({'pel': V[pel], 'wai': V[wai], 'che': V[che]})
    return bm, J, hands

# ---------- tête et visage ----------
def face(part, P, visor_up):
    hc = Vector((0, -.012, 1.645)); sk = P['skin']
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=1)
    for v in bm.verts:
        x, y, z = v.co
        k = 1 - .2 * max(0, -z) ** 1.5; x *= k * (1 - .1 * max(0, -y) * max(0, -z))
        y = y * (1 - .08 * max(0, z)) - .05 * max(0, -y) * max(0, -z - .4)
        v.co = Vector((x * .079, y * .092, z * .108)) + hc
    tmp = bpy.data.meshes.new('skull'); bm.to_mesh(tmp); skob = bpy.data.objects.new('skull', tmp); sc.collection.objects.link(skob)
    bpy.context.view_layer.update()
    def fy(x, z):
        ok, loc, *_ = skob.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
        return loc.y if ok else -.09
    part.add_bm(bm, sk)
    part.add_bm(bm_sphere((0, fy(0, 1.63) - .006, 1.63), (.011, .017, .023), 8, 5), sk)              # nez
    for s in (-1, 1):
        part.add_bm(bm_sphere((s * .03, fy(s * .03, 1.66) + .002, 1.66), (.0095, .005, .0058), 8, 4), lin('#ecebe6'))
        part.add_bm(bm_sphere((s * .03, fy(s * .03, 1.66) - .0025, 1.66), (.0055, .003, .0055), 6, 4), P['eye'])
        part.add_bm(bm_box((s * .031, fy(s * .031, 1.678) + .001, 1.678), (.027, .006, .005), .002, 1, Matrix.Rotation(s * -.12, 3, 'Y')), P['brow'])
        part.add_bm(bm_sphere((s * .08, -.012, 1.642), (.011, .019, .027), 6, 4), sk)                   # oreilles (sous le casque)
    lip = [sk[0] * .78, sk[1] * .5, sk[2] * .5, 1]
    part.add_bm(bm_sphere((0, fy(0, 1.6) + .001, 1.6), (.018, .005, .0045), 8, 4), lip)
    if P.get('stubble'):
        part.add_bm(bm_sphere((0, -.016, 1.6), (.081, .094, .05), 14, 6, keep=lambda c: c.y < .1 and c.z < .2), [x * .62 for x in sk[:3]] + [1])
    bpy.data.objects.remove(skob); bpy.data.meshes.remove(tmp)

def helmet(part, labels, visor_up):
    """casque de maintien de l'ordre : calotte, ouverture du visage, liseré, rails et pivots de visière, couvre-nuque, jugulaire"""
    c = Vector((0, .004, 1.668)); S = Vector((.132, .143, .132))
    keep = lambda q: not (q.y < -.45 and q.z < .32) and q.z > -.42
    shell = bm_sphere(c, S, 28, 18, keep=keep)
    bmesh.ops.solidify(shell, geom=shell.faces[:], thickness=-.009)
    part.add_bm(shell, HELM)
    # rebord (bourrelet) le long de l'ouverture et du bas
    def sp(adeg, zu, k=1.01):
        a, ph = math.radians(adeg), math.asin(max(-1, min(1, zu)))
        return c + Vector((math.sin(a) * S.x * k * math.cos(ph), -math.cos(a) * S.y * k * math.cos(ph), S.z * k * math.sin(ph)))
    A0 = 64
    rim = [sp(-A0 + 2 * A0 * i / 12, .32) for i in range(13)] + [sp(A0, .32 - .74 * i / 6) for i in range(1, 7)] + \
          [sp(A0 + (360 - 2 * A0) * i / 24, -.42) for i in range(1, 25)] + [sp(-A0, -.42 + .74 * i / 6) for i in range(1, 7)]
    part.add_bm(bm_tube(rim, .007, 6, closed=True), lin('#0f1420'))
    part.add_bm(bm_sphere(c + Vector((0, 0, .005)), S * 1.012, 28, 4, keep=lambda q: abs(q.z) < .12 and q.y > -.2), lin('#b7bcc4'))   # liseré
    # rails de visière et pivots
    for s in (-1, 1):
        part.add_bm(bm_cyl((s * .137, -.005, 1.64), (s * .15, -.005, 1.64), .022, .022, 14), lin('#2a2f38'))
        part.add_bm(bm_cyl((s * .149, -.005, 1.64), (s * .153, -.005, 1.64), .012, .012, 10), METAL)
        part.add_bm(bm_box((s * .132, -.07, 1.64), (.012, .09, .028), .004, 1), lin('#20252e'))
        part.add_bm(bm_cyl((s * .128, -.03, 1.6), (s * .085, -.065, 1.52), .006, .006, 6), STRAP)          # jugulaire
    part.add_bm(bm_box((0, -.082, 1.52), (.07, .03, .022), .008, 2), STRAP)
    # couvre-nuque matelassé
    cn = bm_wrap((0, .02, 1.58), (0, .045, 1.42), .135, .165, (0, 1, 0), 170, .012, 14, 4, bulge=.04)
    part.add_bm(cn, lin('#141a2a'), fabric=.08)
    for z in (1.535, 1.49, 1.455):
        part.add_bm(bm_wrap((0, .02 + (1.58 - z) * .16, z + .006), (0, .02 + (1.58 - z) * .16, z - .006), .138 + (1.58 - z) * .19, .139 + (1.58 - z) * .19, (0, 1, 0), 168, .003, 14, 1), lin('#0c101a'))
    # visière : bandeau supérieur opaque (la visière transparente est un objet à part)
    vt = 0 if not visor_up else 1
    if not visor_up:
        part.add_bm(bm_wrap((0, -.005, 1.735), (0, -.005, 1.71), .137, .141, (0, -1, 0), 196, .007, 20, 1), lin('#111620'))
    else:
        part.add_bm(bm_wrap((0, .005, 1.79), (0, .005, 1.77), .15, .15, (0, -1, 0), 160, .006, 20, 1), lin('#111620'))
    # inscription à l'arrière du casque
    quad_on_sphere(labels, c, S * 1.02, 180, 50, .02, .06, CELL['helm'])

def visor_mesh(name, up):
    """visière transparente (polycarbonate), abaissée ou relevée"""
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap'); n = 20; rows = 4
    rr = []
    for i in range(rows + 1):
        t = i / rows; z = 1.525 + .19 * t; r = .158 - .018 * t + .008 * math.sin(math.pi * t)
        row = []
        for j in range(n + 1):
            a = math.radians(-98 + 196 * j / n)
            row.append(bm.verts.new((math.sin(a) * r, -.005 - math.cos(a) * r * 1.03, z)))
        rr.append(row)
    for i in range(rows):
        for j in range(n):
            f = bm.faces.new((rr[i][j], rr[i][j + 1], rr[i + 1][j + 1], rr[i + 1][j]))
            for l, uv in zip(f.loops, ((j / n, i / rows), ((j + 1) / n, i / rows), ((j + 1) / n, (i + 1) / rows), (j / n, (i + 1) / rows))): l[uvl].uv = uv
    if up:   # relevée : pivote vers le haut autour de l'axe des pivots
        M = Matrix.Translation((0, -.005, 1.64)) @ Matrix.Rotation(math.radians(-70), 4, 'X') @ Matrix.Translation((0, .005, -1.64))
        for v in bm.verts: v.co = M @ v.co
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    return link(me, name, 'visor')

# ---------- inscriptions (atlas 1024 × 512 dessiné dans la page ; y depuis le haut de l'image) ----------
CELL = {'back': (0, 0, 1, .25), 'chest': (0, .25, .5, .375), 'helm': (.5, .25, 1, .375),
        'badge': (0, .5, .25, .75), 'rio': (.25, .5, .5, .5625), 'flag': (.5, .5, .625, .5625)}
class Labels:
    def __init__(self, name): self.name = name; self.bm = bmesh.new(); self.uv = self.bm.loops.layers.uv.new('UVMap')
    def quad(self, pts, cell, nu=1):
        """pts : grille (nu+1) × 2 de points (bas, haut) ; cell : rectangle de l'atlas"""
        u0, y0, u1, y1 = cell; vs = []
        for i, (pb, pt) in enumerate(pts):
            vs.append((self.bm.verts.new(pb), self.bm.verts.new(pt), u0 + (u1 - u0) * i / nu))
        for i in range(nu):
            (b0, t0, ua), (b1, t1, ub) = vs[i], vs[i + 1]
            f = self.bm.faces.new((b0, b1, t1, t0))
            for l, uv in zip(f.loops, ((ua, 1 - y1), (ub, 1 - y1), (ub, 1 - y0), (ua, 1 - y0))): l[self.uv].uv = uv
    def obj(self):
        me = bpy.data.meshes.new(self.name); self.bm.normal_update(); self.bm.to_mesh(me); self.bm.free()
        return link(me, self.name, 'label')

def quad_on_sphere(labels, c, S, az, span, dz, h, cell):
    """bandeau collé sur une sphère (azimut en degrés : 0 = devant, 180 = derrière)"""
    pts = []; n = 8
    for i in range(n + 1):
        a = math.radians(az - span / 2 + span * i / n)
        d = lambda z: c + Vector((math.sin(a) * S.x * math.cos(z), -math.cos(a) * S.y * math.cos(z), S.z * math.sin(z)))
        pts.append((d(math.asin(dz / S.z)), d(math.asin((dz + h) / S.z))))
    labels.quad(pts, cell, n)

def quad_on_loft(labels, z0, z1, a0, a1, cell, n=8, out=.004):
    """bandeau sur la coque du gilet (angles en degrés, 0 = devant, de gauche à droite pour qui le regarde)"""
    pts = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pts.append((se(a, *vest_at(z0), out).to_3d() + Vector((0, 0, z0)), se(a, *vest_at(z1), out).to_3d() + Vector((0, 0, z1))))
    labels.quad(pts, cell, n)

def quad_flat(labels, c, right, up, w, h, cell):
    c, right, up = Vector(c), Vector(right).normalized(), Vector(up).normalized()
    labels.quad([(c - right * w / 2 - up * h / 2, c - right * w / 2 + up * h / 2), (c + right * w / 2 - up * h / 2, c + right * w / 2 + up * h / 2)], cell, 1)

# ---------- protections ----------
def armor(part, labels, J, hands, P):
    # plastron + dossière (gilet de protection matelassé, segments horizontaux)
    rings = [(.975, .212, .158, 0), (.99, .218, .164, 0), (1.06, .214, .162, -.004), (1.075, .207, .156, -.004), (1.09, .215, .163, -.006),
             (1.17, .232, .17, -.01), (1.185, .225, .163, -.01), (1.2, .236, .172, -.012), (1.29, .252, .178, -.016), (1.305, .246, .171, -.016),
             (1.32, .254, .177, -.016), (1.39, .248, .168, -.012), (1.43, .215, .148, -.006), (1.46, .145, .112, .0), (1.475, .085, .085, .005)]
    part.add_bm(bm_loft(rings, 36, True, True), ARMOR2, fabric=.06)
    # plaque rigide frontale et dorsale
    part.add_bm(bm_shell(1.1, 1.385, -48, 48, .006, .014, 16, 6, .008), ARMOR)          # plaque avant
    part.add_bm(bm_shell(1.0, 1.4, 132, 228, .006, .014, 16, 6, .006), ARMOR)          # plaque arrière
    for z in (1.18, 1.3):                                                              # sangles latérales
        part.add_bm(bm_shell(z, z + .03, 48, 132, .004, .005, 8, 1), STRAP); part.add_bm(bm_shell(z, z + .03, -132, -48, .004, .005, 8, 1), STRAP)
    # col montant
    part.add_bm(bm_wrap((0, .0, 1.43), (0, .005, 1.5), .1, .088, (0, 1, 0), 300, .016, 16, 2), ARMOR2, fabric=.05)
    # inscriptions
    quad_on_loft(labels, 1.2, 1.3, 150, 210, CELL['back'], 10, .033)
    quad_on_loft(labels, 1.322, 1.352, -22, 22, CELL['chest'], 6, .0285)
    quad_on_loft(labels, 1.25, 1.268, 14, 30, CELL['rio'], 2, .0285)     # matricule (RIO)
    # ceinturon, boucle, porte-équipements
    part.add_bm(bm_loft([(.93, .212, .158, .0), (.935, .222, .166, .0), (.975, .222, .166, .0), (.98, .212, .158, .0)], 36), STRAP)
    part.add_bm(bm_box((0, -.17, .955), (.07, .012, .04), .005, 1), METAL)
    for x, y, sz, col in [(.17, -.1, (.07, .055, .085), lin('#141518')), (-.17, -.1, (.07, .055, .085), lin('#141518')),
                          (.205, .04, (.06, .09, .1), lin('#16171a')), (-.21, .02, (.055, .07, .09), lin('#16171a')), (0, .175, (.16, .05, .08), lin('#141518'))]:
        part.add_bm(bm_box((x, y, .93), sz, .012, 2), col)
        part.add_bm(bm_box((x, y, .975), (sz[0] * 1.04, sz[1] * 1.04, .018), .006, 1), lin('#0a0b0c'))   # rabat
    # sac du masque à gaz sur la hanche gauche, sangle en travers
    part.add_bm(bm_box((.245, -.02, .84), (.08, .17, .2), .03, 2), lin('#1c2232'), fabric=.08)
    part.add_bm(bm_box((.25, -.02, .935), (.085, .175, .03), .012, 1), lin('#151a27'))
    strap = [Vector((.24, -.02, .95)), Vector((.12, -.19, 1.15)), Vector((-.06, -.205, 1.33)), Vector((-.17, -.15, 1.43))]
    part.add_bm(bm_tube(strap, .011, 6), STRAP)
    # porte-bâton et étui de grenades à droite
    part.add_bm(bm_cyl((-.215, -.05, .99), (-.215, -.05, .9), .022, .022, 10), STRAP)
    # radio de poitrine et micro d'épaule
    part.add_bm(bm_box((.1, -.19, 1.3), (.06, .03, .1), .008, 2), lin('#18191b'))
    part.add_bm(bm_cyl((.12, -.19, 1.35), (.12, -.19, 1.42), .004, .003, 6), lin('#18191b'))
    part.add_bm(bm_box((-.16, -.15, 1.39), (.04, .025, .05), .008, 2), lin('#18191b'))
    for s in (-1, 1):
        k = 'L' if s > 0 else 'R'
        H, Wr, El, S = hands[s]
        # épaulières (deux coques)
        up = (El - S).normalized()
        part.add_bm(bm_sphere(S + Vector((s * .012, 0, .03)), (.095, .1, .07), 14, 8, cut=-.25), ARMOR)
        part.add_bm(bm_wrap(S + up * .03, S + up * .13, .092, .086, Vector((s, -.1, .3)), 190, .012, 12, 2, bulge=.05), ARMOR)
        # protège-bras (haut), coude, avant-bras
        part.add_bm(bm_wrap(S + up * .12, El - up * .02, .082, .07, Vector((s, -.25, 0)), 200, .012, 12, 3, bulge=.04), ARMOR)
        part.add_bm(bm_sphere(El + (El - S).cross(Vector((0, 0, 1))).normalized() * 0 + (El - (S + Wr) / 2).normalized() * .03, (.06, .06, .06), 10, 6), ARMOR2)
        fd = (Wr - El).normalized()
        part.add_bm(bm_wrap(El + fd * .04, Wr - fd * .03, .07, .058, Vector((s, -.4, .6)), 260, .012, 14, 4, bulge=.05), ARMOR)
        for t in (.3, .62):
            part.add_bm(bm_wrap(El + (Wr - El) * t, El + (Wr - El) * (t + .03), .075, .074, Vector((s, -.4, .6)), 250, .004, 14, 1), STRAP)
        # gant renforcé : coque sur les phalanges
        hd = (H - Wr).normalized()
        part.add_bm(bm_wrap(Wr + hd * .03, Wr + hd * .1, .047, .042, Vector((0, 0, 1)).cross(hd).cross(hd) * -1 if abs(hd.z) < .9 else Vector((0, -1, 0)), 150, .008, 8, 2), lin('#1d1e21'))
        # cuissard, genouillère, jambière
        hip, kne, ank = J['hip' + k], J['kne' + k], J['ank' + k]
        td = (kne - hip).normalized()
        part.add_bm(bm_wrap(hip + td * .06, kne - td * .07, .122, .104, Vector((s * .55, -1, 0)), 190, .013, 14, 4, bulge=.04), ARMOR)
        part.add_bm(bm_wrap(hip + td * .02, hip + td * .07, .125, .125, Vector((s * .55, -1, 0)), 190, .004, 14, 1), STRAP)
        part.add_bm(bm_sphere(kne + Vector((s * .008, -.06, .0)), (.07, .055, .085), 14, 9, keep=lambda q: q.y < .25), ARMOR)
        part.add_bm(bm_sphere(kne + Vector((s * .008, -.105, .005)), (.03, .012, .03), 10, 6), lin('#2c3038'))
        sd = (ank - kne).normalized()
        part.add_bm(bm_wrap(kne + sd * .07, ank + Vector((0, 0, .06)), .086, .072, Vector((0, -1, 0)), 220, .013, 14, 5, bulge=.08), ARMOR)
        for t in (.25, .72):
            q = kne + (ank - kne) * t
            part.add_bm(bm_wrap(q, q + sd * .025, .092 - .012 * t, .091 - .012 * t, Vector((0, 1, 0)), 160, .004, 12, 1), STRAP)
        # arête centrale de la jambière
        part.add_bm(bm_cyl(kne + sd * .09 + Vector((0, -.088, 0)), ank + Vector((0, -.075, .1)), .008, .007, 6), ARMOR2)
        # rangers : semelle épaisse, pare-pierres
        toe = J['toe' + k]
        part.add_bm(bm_box((ank.x, -.045, .016), (.092, .27, .032), .012, 2), lin('#1c1c1c'))
        part.add_bm(bm_sphere((toe.x, toe.y + .01, .05), (.055, .05, .035), 10, 6, cut=-.2), BOOT)
        # écusson sur l'épaule gauche
        if s > 0:
            n_out = Vector((1, -.15, .1)).normalized()
            quad_flat(labels, S + up * .2 + n_out * .094, (0, 1, 0), (0, 0, 1), .06, .072, CELL['badge'])
        else:
            quad_flat(labels, S + up * .2 + Vector((-1, -.15, .1)).normalized() * .094, (0, -1, 0), (0, 0, 1), .07, .045, CELL['flag'])

# ---------- armes et bouclier ----------
def baton(part, H, d, L=.6):
    d = Vector(d).normalized()
    part.add_bm(bm_cyl(H - d * .12, H + d * (L - .12), .016, .014, 10), lin('#121212'))
    part.add_bm(bm_cyl(H - d * .14, H - d * .11, .021, .021, 10), lin('#1a1a1a'))
    part.add_bm(bm_cyl(H + d * (L - .13), H + d * (L - .11), .016, .016, 10), lin('#3a3a3a'))

def shield(name, H):
    """bouclier en polycarbonate cintré (transparent, à part) + cadre et poignées opaques (dans le corps)"""
    cx, cy, z0, W, Hh, Rc = H.x - .05, H.y - .085, .56, .56, 1.06, .85
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap'); n, m = 10, 8; rows = []
    def pt(u, v): x = cx + (u - .5) * W; return Vector((x, cy + (x - cx) ** 2 / (2 * Rc), z0 + v * Hh))
    for j in range(m + 1):
        rows.append([bm.verts.new(pt(i / n, j / m)) for i in range(n + 1)])
    for j in range(m):
        for i in range(n):
            f = bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
            for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))): l[uvl].uv = (a / n, b / m)   # texture propre au bouclier
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(me, name, 'shield')
    return ob, pt

def shield_frame(part, pt, H):
    edge = [pt(0, v / 10) for v in range(11)] + [pt(u / 10, 1) for u in range(1, 11)] + [pt(1, 1 - v / 10) for v in range(1, 11)] + [pt(1 - u / 10, 0) for u in range(1, 11)]
    part.add_bm(bm_tube(edge[:-1], .011, 8, closed=True), lin('#101114'))
    # poignée et brassard au dos
    c = pt(.5, .55); part.add_bm(bm_box((c.x, c.y + .03, c.z), (.04, .04, .14), .012, 2), lin('#1a1b1e'))
    c2 = pt(.5, .3); part.add_bm(bm_box((c2.x, c2.y + .03, c2.z), (.16, .03, .05), .012, 2), lin('#1a1b1e'))

def lbd(part, R0, d, up):
    """lanceur LBD 40 : crosse, carcasse, tube de 40 mm, viseur"""
    d = Vector(d).normalized(); up = Vector(up).normalized(); rt = d.cross(up).normalized(); up = rt.cross(d)
    B = lambda a, b, c: R0 + d * a + up * b + rt * c
    part.add_bm(bm_box(B(.05, -.02, 0), (.05, .08, .12), .015, 2, rot=Matrix((rt, d, up)).transposed()), lin('#141414'))     # crosse
    part.add_bm(bm_cyl(B(.08, .0, 0), B(.28, .01, 0), .018, .018, 8), lin('#1b1b1b'))
    part.add_bm(bm_box(B(.32, .0, 0), (.05, .14, .08), .012, 2, rot=Matrix((rt, d, up)).transposed()), lin('#1d1d1f'))       # carcasse
    part.add_bm(bm_box(B(.33, -.08, 0), (.03, .035, .09), .01, 2, rot=Matrix((rt, d, up)).transposed()), lin('#141414'))     # poignée
    part.add_bm(bm_cyl(B(.38, .01, 0), B(.68, .01, 0), .03, .03, 16), lin('#262729'))                                           # tube
    part.add_bm(bm_cyl(B(.66, .01, 0), B(.685, .01, 0), .034, .034, 16), lin('#151515'))
    part.add_bm(bm_box(B(.52, -.045, 0), (.03, .1, .05), .01, 2, rot=Matrix((rt, d, up)).transposed()), lin('#141414'))      # poignée avant
    part.add_bm(bm_cyl(B(.36, .065, 0), B(.46, .065, 0), .017, .017, 10), lin('#101010'))                                        # viseur
    part.add_bm(bm_cyl(B(.459, .065, 0), B(.462, .065, 0), .014, .014, 10), lin('#c44a2a'))

def cougar(part, R0, d, up):
    """lanceur Cougar 56 mm : long tube, crosse, poignée, viseur à œilleton"""
    d = Vector(d).normalized(); up = Vector(up).normalized(); rt = d.cross(up).normalized(); up = rt.cross(d)
    B = lambda a, b, c: R0 + d * a + up * b + rt * c
    rot = Matrix((rt, d, up)).transposed()
    part.add_bm(bm_box(B(.08, -.02, 0), (.05, .18, .11), .02, 2, rot=rot), lin('#161616'))
    part.add_bm(bm_box(B(.26, .0, 0), (.055, .2, .075), .012, 2, rot=rot), lin('#202124'))
    part.add_bm(bm_box(B(.24, -.075, 0), (.032, .035, .09), .01, 2, rot=rot), lin('#141414'))
    part.add_bm(bm_cyl(B(.33, .015, 0), B(.95, .015, 0), .033, .033, 16), lin('#2b2d30'))
    part.add_bm(bm_cyl(B(.45, .015, 0), B(.62, .015, 0), .04, .04, 16), lin('#1a1b1d'))      # manchon
    part.add_bm(bm_cyl(B(.93, .015, 0), B(.96, .015, 0), .038, .038, 16), lin('#141414'))
    part.add_bm(bm_box(B(.38, .065, 0), (.012, .04, .045), .004, 1, rot=rot), lin('#121212'))

# ---------- corps MakeHuman (MPFB) en tenue, posé ----------
G_RACES = [('caucasian', {'caucasian': .9, 'african': .05, 'asian': .05}), ('caucasian', {'caucasian': .8, 'african': .15, 'asian': .05}),
           ('african', {'caucasian': .1, 'african': .85, 'asian': .05}), ('caucasian', {'caucasian': .9, 'african': .05, 'asian': .05}),
           ('asian', {'caucasian': .1, 'african': .05, 'asian': .85})]
GIDX = [0]
CROWN = [None]
def mpfb_body(P, arms):
    race, rmix = G_RACES[GIDX[0] % len(G_RACES)]; GIDX[0] += 1
    skin = '%s_%s_male' % (random.choice(['young', 'young', 'middleage']), race)
    if skin == 'young_caucasian_male' and random.random() < .5: skin = 'young_caucasian_male2'
    brows, lashes = 'eyebrow%03d' % random.randint(1, 12), 'eyelashes0%d' % random.randint(1, 4)
    hgt = .52
    for attempt in range(3):   # même taille pour tous (les protections sont faites pour 1,75 m) : on corrige la hauteur selon l'origine
        h, rig, parts = ML.make_human({'gender': 1, 'muscle': .72, 'weight': .55, 'height': hgt, 'age': .55, 'race': rmix}, skin, None,
                                      ['male_casualsuit01', 'shoes03'], brows, lashes)
        gi = {g.index for g in h.vertex_groups if g.name == 'head'}
        crown = max(v.co.z for v in h.data.vertices if any(g.group in gi and g.weight > .5 for g in v.groups))
        if CROWN[0] is None: CROWN[0] = crown
        print('taille : réglage %.3f, sommet du crâne %.3f (visé %.3f)' % (hgt, crown, CROWN[0]))
        if abs(crown - CROWN[0]) < .008 or attempt == 2: break
        hgt += (CROWN[0] - crown) / 1.24
        for o in [h, rig] + parts: bpy.data.objects.remove(o, do_unlink=True)
    for o in parts:
        if 'casualsuit' in o.name: ML.tint(o, (.26, .3, .5))      # tenue bleu nuit
        elif 'shoes' in o.name: ML.tint(o, (.35, .35, .36))       # rangers
    ML.normalize_rest(rig, [h] + parts)
    for s, k in ((1, 'l'), (-1, 'r')):   # appui large, genoux souples
        ML.aim(rig, 'thigh_' + k, (s * .07, -.05, -1)); ML.aim(rig, 'calf_' + k, (s * .05, .06, -1))
    bp = lambda n, t=False: (rig.pose.bones[n].tail if t else rig.pose.bones[n].head).copy()
    hands = {}
    for s in (1, -1):
        k = 'l' if s > 0 else 'r'
        Sx = bp('upperarm_' + k); a = (bp('lowerarm_' + k) - Sx).length; b = (bp('hand_' + k) - bp('lowerarm_' + k)).length
        W, hint, hdir = arms(s)
        W2 = Sx + (Vector(W) - Vector((s * .19 * SHW, 0, 1.41))) * ((a + b) / .57)
        El, Wr = ik(Sx, W2, hint, a, b)
        ML.aim(rig, 'upperarm_' + k, El - Sx); ML.aim(rig, 'lowerarm_' + k, Wr - El)
        ML.aim(rig, 'hand_' + k, Vector(hdir) if hdir else (Wr - El))
        H = (bp('hand_' + k) + bp('middle_01_' + k)) / 2 + (bp('middle_01_' + k) - bp('hand_' + k)) * .25
        hands[s] = (H, bp('hand_' + k), bp('lowerarm_' + k), Sx)
    J = {}
    for s, k, K in ((1, 'l', 'L'), (-1, 'r', 'R')):
        J['hip' + K], J['kne' + K], J['ank' + K], J['toe' + K] = bp('thigh_' + k), bp('calf_' + k), bp('foot_' + k), bp('ball_' + k, True)
    J.update({'pel': bp('pelvis'), 'wai': bp('spine_02'), 'che': bp('spine_03')})
    # gants noirs : faces des mains
    gm = bpy.data.materials.get('prop_glove')
    if not gm:
        gm = ML.prop_mat().copy(); gm.name = 'prop_glove'
    me = h.data; gi = {g.index for g in h.vertex_groups if g.name.startswith(('hand_', 'thumb', 'index', 'middle', 'ring', 'pinky'))}
    me.materials.append(gm); mi = len(me.materials) - 1
    hand_v = {v.index for v in me.vertices if sum(g.weight for g in v.groups if g.group in gi) > .5}
    ca = me.color_attributes.get('Col') or me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    for poly in me.polygons:
        if sum(1 for i in poly.vertices if i in hand_v) * 2 > len(poly.vertices):
            poly.material_index = mi
            for li in poly.loop_indices: ca.data[li].color = GLOVE
    meshes = [h] + parts
    ML.bake_pose(rig, meshes)
    for o in meshes: ML.clean_parent(o)
    # ajustement du casque à la tête : bord avant juste au-dessus des sourcils, largeur selon la tête
    gi = {g.index for g in h.vertex_groups if g.name == 'head'}
    hv = [v.co for v in h.data.vertices if any(g.group in gi and g.weight > .5 for g in v.groups)]
    brow = max((v.co.z for o in parts if 'eyebrow' in o.name for v in o.data.vertices), default=1.68)
    hw = max(abs(p.x) for p in hv) if hv else .087
    zc = brow + .014 - .32 * .132                       # centre de la calotte (le bord avant est à 0,32 × rayon au-dessus)
    J['helm'] = Matrix.Translation(HEAD + Vector((0, 0, zc - 1.673))) @ Matrix.Translation((0, 0, 1.668)) @ Matrix.Scale(min(1, (hw + .034) / .132), 4, Vector((1, 0, 0))) @ Matrix.Translation((0, 0, -1.668))
    print('casque : sourcils %.3f, demi-largeur de tête %.3f, décalage %.3f, largeur ×%.2f' % (brow, hw, zc - 1.673, min(1, (hw + .034) / .132)))
    for o in meshes:
        for g in list(o.vertex_groups): o.vertex_groups.remove(g)
    bpy.data.objects.remove(rig, do_unlink=True)
    return meshes, J, hands

# ---------- personnage complet ----------
SKINS = ['#f1c9a5', '#e0b08a', '#c68e66', '#b97f58', '#8d5a3b']
def gendarme(idx, kind, off):
    random.seed(800 + idx)
    P = {'seed': random.random() * 100, 'skin': lin(random.choice(SKINS)), 'eye': lin(random.choice(['#3a2a1e', '#4d6b8a', '#2b2b26'])),
         'stubble': random.random() < .5}
    P['brow'] = lin(random.choice(['#2a1d15', '#4a3121', '#1a1a1a']))
    hold = {}
    if kind in ('G0', 'G1'):
        L = lambda s: ((.15, -.36, 1.17), (1, 0, -.5), (-.3, -1, 0))
        Rr = (lambda s: ((-.25, -.12, .94), (-.3, 1, 0), (0, -.4, -1))) if kind == 'G0' else (lambda s: ((-.34, -.04, 1.64), (-.6, .4, -1), (0, -.25, 1)))
        arms = lambda s: L(s) if s > 0 else Rr(s)
    elif kind == 'G2':
        arms = lambda s: ((.1, -.13, 1.56), (1, 0, -1), (-.5, -.5, .4)) if s > 0 else ((-.2, -.2, 1.05), (-1, .5, -.3), (.6, -1, 0))
    elif kind == 'G3':   # LBD 40 en joue (épaule droite)
        R0, d, upv = Vector((-.15, -.06, 1.43)), Vector((.08, -1, .02)), Vector((0, 0, 1))
        hold = {'R0': R0, 'd': d, 'up': upv}
        dn = d.normalized()
        grip = R0 + dn * .33 + Vector((0, 0, -.09)); fore = R0 + dn * .52 + Vector((0, 0, -.07))
        arms = lambda s: ((fore.x, fore.y + .06, fore.z), (.8, .2, -1), (.1, -1, 0)) if s > 0 else ((grip.x, grip.y + .06, grip.z), (-1, .3, -.6), (.15, -1, 0))
    else:                # G4 : Cougar tenu prêt, canon vers le haut
        R0, d, upv = Vector((-.2, -.12, 1.0)), Vector((.18, -.78, .6)), Vector((0, -.6, -.8))
        hold = {'R0': R0, 'd': d, 'up': upv}
        dn = d.normalized()
        grip = R0 + dn * .24 + Vector((0, .03, -.06)); fore = R0 + dn * .55 + Vector((0, .04, -.03))
        arms = lambda s: ((fore.x + .02, fore.y + .05, fore.z), (1, .2, -1), (-.3, -.5, .8)) if s > 0 else ((grip.x, grip.y + .05, grip.z), (-1, .5, -.2), (.3, -.6, .7))
    name = kind; part = Part(name + '_body'); labels = Labels(name + '_label')
    body_meshes, J, hands = mpfb_body(P, arms)
    hp = Part('helm'); hl = Labels('helml')
    helmet(hp, hl, kind == 'G2')
    for bmx in (hp.bm, hl.bm): bmesh.ops.transform(bmx, matrix=J['helm'], verts=bmx.verts)
    part.add_bm(hp.bm, None); hp.bm = None
    me = bpy.data.meshes.new('tmpl'); hl.bm.to_mesh(me); hl.bm.free(); labels.bm.from_mesh(me); bpy.data.meshes.remove(me)
    armor(part, labels, J, hands, P)
    extra = []
    if kind in ('G0', 'G1'):
        H = hands[1][0]
        sh, pt = shield(name + '_shield', H); extra.append(sh); shield_frame(part, pt, H)
        r = hands[-1][0]
        if kind == 'G0': baton(part, r, (0, -.35, -1), .62)
        else: baton(part, r, (.15, .5, 1), .62)
    elif kind == 'G2':
        r = hands[1][0]
        part.add_bm(bm_box(r + Vector((0, -.015, .04)), (.055, .03, .13), .01, 2), lin('#111111'))
        part.add_bm(bm_cyl(r + Vector((.01, -.015, .1)), r + Vector((.01, -.015, .2)), .006, .004, 6), lin('#111111'))
        # brassard « chef » au bras gauche : bande blanche
        H, Wr, El, S = hands[-1]
        part.add_bm(bm_wrap(S + (El - S) * .45, S + (El - S) * .6, .09, .088, Vector((-1, 0, 0)), 330, .005, 16, 1), lin('#e8e8e4'))
        baton(part, hands[-1][0], (0, -.2, -1), .5)
    elif kind == 'G3':
        lbd(part, hold['R0'], hold['d'], hold['up'])
    else:
        cougar(part, hold['R0'], hold['d'], hold['up'])
        for i, z in enumerate((.96, .99)):   # cartouchière de grenades sur la cuisse
            part.add_bm(bm_cyl((-.23, -.08 + i * .07, z - .06), (-.23, -.08 + i * .07, z + .06), .028, .028, 12), lin('#2b3a2b'))
    armor_ob = part.obj(); lab_ob = labels.obj()
    ML.activate(armor_ob)
    dm = armor_ob.modifiers.new('Dec', 'DECIMATE'); dm.ratio = float(os.environ.get('DEC', .55)); bpy.ops.object.modifier_apply(modifier='Dec')
    armor_ob.data.color_attributes['Base'].name = 'Col'
    armor_ob.data.materials.clear(); armor_ob.data.materials.append(ML.prop_mat())
    hi = ML.join([armor_ob] + body_meshes, name + '_hi')
    vis = visor_mesh(name + '_visor', kind == 'G2'); vis.data.transform(J['helm'])
    out = [hi, lab_ob, vis] + extra
    for ob in out: ob.data.transform(Matrix.Translation(Vector(off)))
    return out

KINDS = ['G0', 'G1', 'G2', 'G3', 'G4']
groups = [gendarme(i, k, (i * 2.2, 0, 0)) for i, k in enumerate(KINDS)]

# ---------- versions allégées (proche / loin), atlas MakeHuman, couleurs de sommets (teinte × occlusion) ----------
ATLAS = os.path.join(os.path.dirname(os.path.abspath(OUT)), 'gendarmes_atlas.webp')
los = []
for g in groups:
    hi = g[0]; n = hi.name.split('_')[0]
    lo = ML.lowpoly(hi, n + '_body', int(os.environ.get('TRIS', 9000))); lo2 = ML.lowpoly(hi, n + '_lo', 2800)
    los += [lo, lo2]; g[0] = lo; g.append(lo2); hi.hide_render = True
for g in groups:
    for ob in g[1:]:
        if ob not in los: ob.hide_render = True
gmat, rects = ML.build_atlas(los, ATLAS, int(os.environ.get('ATLAS', 1024)))
ML.vertex_colors(los, 48)
for lo in los: lo.data.materials.clear(); lo.data.materials.append(gmat)
for g in groups:
    for ob in g: ob.hide_render = False
for o in list(bpy.data.objects):
    if o.name.endswith('_hi'): bpy.data.objects.remove(o, do_unlink=True)
ground = ML.box('ground', (5, 0, -.05), (30, 30, .1), ML.lin('#73665a'), 0)
tris = 0
for g in groups:
    for ob in g:
        t = sum(len(p.vertices) - 2 for p in ob.data.polygons); tris += t; print(ob.name, t)
print('triangles', tris)

if RENDER:
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    if os.environ.get('CLOSE'):
        i = float(os.environ['CLOSE']); cam.location = (i * 2.2 + .9, -2.1, 1.5); cam.rotation_euler = (math.radians(88), 0, math.radians(24)); cam.data.lens = 50
    elif os.environ.get('BACK'):
        cam.location = (4.4, 5.5, 1.8); cam.rotation_euler = (math.radians(84), 0, math.radians(180)); cam.data.lens = 30
    else:
        cam.location = (4.4, -6.2, 1.7); cam.rotation_euler = (math.radians(86), 0, 0); cam.data.lens = 32
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(30)); sc.collection.objects.link(sun)
    for g in groups:
        for ob in g:
            if ob.name.endswith('_lo'): ob.hide_render = True
    sc.world.use_nodes = True; bg = sc.world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (.6, .7, .8, 1)
    MATS['label'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.9, .9, .9, 1)
    sc.render.resolution_x, sc.render.resolution_y = int(os.environ.get('W', 1400)), int(os.environ.get('H', 800)); sc.cycles.samples = 48
    sc.render.filepath = RENDER
    bpy.ops.render.render(write_still=True)

# ---------- export : chaque personnage ramené à l'origine (pieds en 0, face vers −y, soit +z dans three.js) ----------
for o in bpy.context.selected_objects: o.select_set(False)
for i, g in enumerate(groups):
    for ob in g:
        ob.data.transform(Matrix.Translation(Vector((-i * 2.2, 0, 0)))); ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_vertex_color='ACTIVE', export_image_format='NONE',
                          export_normals=True, export_texcoords=True, export_materials='EXPORT', export_yup=True, export_apply=True)
print('ok', OUT)
