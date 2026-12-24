# Manifestants et gendarmes mobiles pour la scène VR de la caserne Augereau.
# Lancer : bl/bin/python people.py -- sortie.glb [rendu.png]
# Chaque personnage est construit avec un modificateur Skin (squelette en fil de fer + rayons),
# lissé par subdivision, coloré par zones (peau, haut, pantalon, chaussures), puis l'occlusion
# ambiante est calculée par Cycles et multipliée dans les couleurs de sommets.
import bpy, bmesh, math, random, sys
from mathutils import noise
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index('--') + 1:]
OUT = args[0]
RENDER = args[1] if len(args) > 1 else None
random.seed(5)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1.0]

MATS = {}
def mat(name):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = .85
    if name == 'body':
        ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'Col'
        nt.links.new(ca.outputs['Color'], b.inputs['Base Color'])
    elif name == 'visor':
        b.inputs['Base Color'].default_value = (.05, .07, .09, 1); b.inputs['Alpha'].default_value = .5; b.inputs['Roughness'].default_value = .1
    elif name == 'shield':
        b.inputs['Base Color'].default_value = (.5, .6, .68, 1); b.inputs['Alpha'].default_value = .4; b.inputs['Roughness'].default_value = .1
    else:
        b.inputs['Base Color'].default_value = (.92, .9, .84, 1)
    MATS[name] = m; return m

def link(me, name, matname='body'):
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    me.materials.append(mat(matname)); return ob

def set_color(ob, col):
    me = ob.data
    a = me.color_attributes.get('Base') or me.color_attributes.new('Base', 'FLOAT_COLOR', 'CORNER')
    for d in a.data: d.color = col

def finish(bm, name, col, smooth=True, matname='body'):
    for f in bm.faces: f.smooth = smooth
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(me, name, matname)
    if col is not None: set_color(ob, col)
    return ob

def sphere(name, loc, scale, col, seg=10, rings=7, cut=None):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1)
    if cut is not None:
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < cut - 1e-4], context='VERTS')
    for v in bm.verts: v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2])) + Vector(loc)
    return finish(bm, name, col)

def box(name, center, size, col, bevel=.01, rot=None, matname='body'):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if bevel > 0: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, profile=.5, affect='EDGES')
    M = Matrix.Translation(Vector(center)) @ (rot.to_4x4() if rot else Matrix())
    for v in bm.verts: v.co = M @ v.co
    return finish(bm, name, col, smooth=bevel > 0, matname=matname)

def cyl(name, p0, p1, r0, r1, col, seg=10, matname='body'):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r0, radius2=r1, depth=d.length)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    M = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
    for v in bm.verts: v.co = M @ v.co
    return finish(bm, name, col, matname=matname)

def quad_mesh(name, corners, uvs, matname):
    """liste de quads [(a,b,c,d)] avec leurs UV [(ua,ub,uc,ud)]"""
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    for cs, us in zip(corners, uvs):
        f = bm.faces.new([bm.verts.new(Vector(c)) for c in cs])
        for lp, u in zip(f.loops, us): lp[uvl].uv = u
    return finish(bm, name, None, smooth=False, matname=matname)

def ik(S, W, hint, a=.29, b=.26):
    S, W, hint = Vector(S), Vector(W), Vector(hint)
    d = W - S; L = min(d.length, a + b - 1e-3); dn = d.normalized()
    x = (a * a - b * b + L * L) / (2 * L); h = math.sqrt(max(a * a - x * x, 0))
    perp = (hint - dn * hint.dot(dn)).normalized()
    E = S + dn * x + perp * h
    Wr = S + dn * L if d.length > a + b else W
    return E, Wr

def dist_seg(p, a, b):
    ab = b - a; t = max(0, min(1, (p - a).dot(ab) / ab.length_squared)); return (p - (a + ab * t)).length

LAST_J = {}
def human(name, P, off=(0, 0, 0)):
    """corps (sans la tête) ; P : paramètres. Renvoie l'objet et les positions des mains."""
    g, shw, hipw = P.get('g', 1), P.get('shw', 1), P.get('hipw', 1)
    P.setdefault('seed', random.random() * 100)
    V, R, E = [], [], []
    def v(p, r): V.append(Vector(p)); R.append(r); return len(V) - 1
    def e(a, b, lab): E.append((a, b, lab))
    pel = v((0, 0, .95), (.17 * g * hipw, .125 * g))
    wai = v((0, -.005, 1.1), (.152 * g, .112 * g))
    che = v((0, -.012, 1.3), (.19 * g * shw, .13 * g))
    nek = v((0, .005, 1.47), (.058, .058)); top = v((0, .01, 1.55), (.05, .052))
    e(pel, wai, 'torso'); e(wai, che, 'torso'); e(che, nek, 'neck'); e(nek, top, 'neck')
    st, kf = P.get('stance', .03), P.get('knee', .0)
    for s in (-1, 1):
        hip = v((s * .09, .005, .9), (.1 * g, .1 * g))
        thi = v((s * (.095 + st * .3), -kf * .5, .7), (.085 * g, .088 * g))
        kne = v((s * (.1 + st * .6), -kf, .5), (.066, .068))
        caf = v((s * (.1 + st * .8), .012 - kf * .5, .33), (.066, .072))
        ank = v((s * (.1 + st), .01, .1), (.046, .048))
        hee = v((s * (.1 + st), .045, .05), (.048, .04))
        toe = v((s * (.105 + st), -.14, .045), (.055, .038))
        e(pel, hip, 'pelvis'); e(hip, thi, 'leg'); e(thi, kne, 'leg'); e(kne, caf, 'leg'); e(caf, ank, 'leg'); e(ank, toe, 'foot'); e(ank, hee, 'foot')
    for s in (-1, 1):
        k = 'L' if s > 0 else 'R'
        LAST_J['hip' + k] = Vector((s * .09, 0, .9)); LAST_J['kne' + k] = Vector((s * (.1 + st * .6), -kf, .5)); LAST_J['ank' + k] = Vector((s * (.1 + st), .01, .1)); LAST_J['toe' + k] = Vector((s * (.105 + st), -.13, .045))
    LAST_J['pel'], LAST_J['wai'], LAST_J['che'] = V[pel].copy(), V[wai].copy(), V[che].copy()
    hands = {}
    for s in (-1, 1):
        S = Vector((s * .19 * shw, 0, 1.41))
        W, hint, hdir = P['arm'](s)
        El, Wr = ik(S, W, hint)
        H = Wr + (Vector(hdir).normalized() if hdir else (Wr - El).normalized()) * .075
        sh = v(S, (.07, .068)); bi = v((S + El) / 2, (.057, .057)); el = v(El, (.048, .048)); fo = v(El + (Wr - El) * .35, (.05, .05))
        wr = v(Wr, (.037, .037)); ha = v(H, (.048, .026))
        e(che, sh, 'torso'); e(sh, bi, 'arm'); e(bi, el, 'arm'); e(el, fo, 'forearm'); e(fo, wr, 'forearm'); e(wr, ha, 'hand')
        hands[s] = (H + Vector(off), Wr + Vector(off))
        LAST_J['sh' + ('L' if s > 0 else 'R')], LAST_J['el' + ('L' if s > 0 else 'R')], LAST_J['wr' + ('L' if s > 0 else 'R')], LAST_J['ha' + ('L' if s > 0 else 'R')] = S, El, Wr, H
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in V], [(a, b) for a, b, _ in E], [])
    ob = link(me, name)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects: o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.modifier_add(type='SKIN')
    ob.modifiers['Skin'].branch_smoothing = .4; ob.modifiers['Skin'].use_smooth_shade = True
    for i, r in enumerate(R): me.skin_vertices[0].data[i].radius = r
    me.skin_vertices[0].data[pel].use_root = True
    sub = ob.modifiers.new('Sub', 'SUBSURF'); sub.levels = 1; sub.render_levels = 1
    bpy.ops.object.modifier_apply(modifier='Skin'); bpy.ops.object.modifier_apply(modifier='Sub')
    dec = ob.modifiers.new('Dec', 'DECIMATE'); dec.ratio = .42; bpy.ops.object.modifier_apply(modifier='Dec')
    bm = bmesh.new(); bm.from_mesh(me)   # coupes nettes aux limites des vêtements
    for z in [.035, .12, .955, .985, 1.4, 1.43] + ([.72] if P.get('coat') else []) + ([1.055, 1.105, 1.215, 1.265] if P.get('vest') else []):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1))
    bm.to_mesh(me); bm.free()
    # couleurs par zone
    C = P['colors']
    a = me.color_attributes.new('Base', 'FLOAT_COLOR', 'CORNER')
    for poly in me.polygons:
        p = poly.center
        ds = sorted((dist_seg(p, V[ed[0]], V[ed[1]]), ed[2]) for ed in E)
        lab = ds[0][1]
        if lab == 'hand':   # main près de la hanche : ne pas colorer la hanche en peau
            other = next(d for d in ds if d[1] not in ('hand', 'forearm'))
            if other[0] < ds[0][0] + .025: lab = other[1]
        z = p.z
        if z < .035: c = 'sole'
        elif z < .12: c = 'shoes'
        elif lab == 'foot': c = 'shoes' if z < .16 else 'pants'
        elif lab in ('pelvis', 'leg'): c = 'coat' if P.get('coat') and z > .72 else 'pants'
        elif lab == 'torso': c = ('coat' if P.get('coat') else 'pants') if z < .98 else 'top'
        elif lab == 'neck': c = 'top' if z < 1.43 else ('scarf' if P.get('scarf') else 'skin')
        elif lab == 'arm': c = 'sleeve'
        elif lab == 'forearm': c = 'sleeve' if P.get('long', True) else 'skin'
        else: c = 'hands'
        col = list(C.get(c) or C['shoes'])
        if c == 'sole': col = list(lin('#d8d6d0') if C['shoes'][0] < .1 else lin('#1a1a1a'))
        if c in ('pants', 'top', 'sleeve', 'coat'):
            n = 0; fab = True
            if c == 'pants' and lab == 'leg' and abs(z - .5) < .08: n += .1                    # genoux usés
            if c == 'pants' and .955 < z < .985 and not P.get('coat'): col = list(lin('#2a1d14')); fab = False   # ceinture
            if c == 'top' and 1.4 < z < 1.43: n -= .18                                            # col
            if c in ('top', 'sleeve', 'coat') and lab == 'torso' and abs(p.x) < .012 and p.y < 0 and (P.get('coat') or P.get('zip')): n -= .3   # fermeture
            col = [min(1, x * (1 + n)) for x in col[:3]] + [1]
        else: fab = False
        if c == 'top' and P.get('vest'):
            col = lin('#c8d4d6') if any(abs(z - zz) < .025 for zz in (1.08, 1.24)) else lin('#d9ec1f'); fab = False
        for li in poly.loop_indices:
            if fab:   # grain du tissu calculé au sommet : pas de couture de couleur entre faces voisines
                q = me.vertices[me.loops[li].vertex_index].co
                m = 1 + noise.noise(q * 9 + Vector((P['seed'], 0, 0))) * .09 + noise.noise(q * 40) * .04
                a.data[li].color = [min(1, x * m) for x in col[:3]] + [1]
            else: a.data[li].color = col
    for poly in me.polygons: poly.use_smooth = True
    for vt in me.vertices: vt.co += Vector(off)
    return ob, hands

def skull(name, o, col):
    """tête en œuf : mâchoire plus étroite, menton, pommettes"""
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=11, radius=1)
    for v in bm.verts:
        x, y, z = v.co
        k = 1 - .2 * max(0, -z) ** 1.5                       # mâchoire plus fine
        x *= k * (1 - .1 * max(0, -y) * max(0, -z))          # joues qui se resserrent vers le menton
        y = y * (1 - .08 * max(0, z)) - .05 * max(0, -y) * max(0, -z - .4)   # menton avancé
        v.co = Vector((x * .079, y * .092, z * .108)) + o
    return finish(bm, name, col)

def head(name, P, off, gear=None):
    o = Vector(off); parts = []
    C = P['colors']; male = not P.get('long_hair')
    hc = o + Vector((0, -.012, 1.645))
    sk = skull(name + 'h', hc, C['skin']); parts.append(sk)
    def fy(x, z):   # surface avant du visage
        ok, loc, *_ = sk.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
        return loc.y if ok else o.y - .09
    parts.append(sphere(name + 'n', Vector((o.x, fy(o.x, 1.63) - .006, 1.63)), (.010, .016, .022), C['skin'], 8, 5))
    for s in (-1, 1): parts.append(sphere(name + 'e', o + Vector((s * .08, -.002, 1.642)), (.011, .019, .027), C['skin'], 6, 4))
    eye = lin(random.choice(['#3a2a1e', '#4d6b8a', '#2b2b26', '#5f6e3a']))
    skin_d = [x * .72 for x in C['skin'][:3]] + [1]
    for s in (-1, 1):
        parts.append(sphere(name + 'ew', Vector((o.x + s * .03, fy(o.x + s * .03, 1.66) + .002, 1.66)), (.0095, .005, .0058), lin('#ecebe6'), 8, 4))
        parts.append(sphere(name + 'ei', Vector((o.x + s * .03, fy(o.x + s * .03, 1.66) - .0025, 1.66)), (.0055, .003, .0055), eye, 6, 4))
        parts.append(box(name + 'eb', Vector((o.x + s * .031, fy(o.x + s * .031, 1.678) + .001, 1.678)), (.026, .006, .005), C.get('hair') or skin_d, .002,
                         rot=Matrix.Rotation(s * -.12, 3, 'Y')))
    lip = [C['skin'][0] * .78, C['skin'][1] * .5, C['skin'][2] * .5, 1]
    parts.append(sphere(name + 'm', Vector((o.x, fy(o.x, 1.6) + .001, 1.6)), (.017, .005, .0045), lip, 8, 4))
    hat = P.get('hat')
    if gear == 'helmet':
        parts.append(sphere(name + 'hm', o + Vector((0, 0, 1.675)), (.124, .134, .124), lin('#1f2d4d'), 16, 10, cut=-.25))
        parts.append(sphere(name + 'hr', o + Vector((0, 0, 1.675)), (.127, .137, .02), lin('#c9ced6'), 16, 3))   # liseré
        parts.append(box(name + 'ng', o + Vector((0, .1, 1.575)), (.2, .04, .12), lin('#1a2238'), .015))
        return parts
    if male and P.get('beard'):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=9, radius=1)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > -.05 or v.co.y > .35 or (v.co.z > -.62 and v.co.y < -.8 and abs(v.co.x) < .38)], context='VERTS')
        for v in bm.verts: v.co = Vector((v.co.x * .084, v.co.y * .098, v.co.z * .112)) + hc + Vector((0, -.004, 0))
        parts.append(finish(bm, name + 'bd', C['hair']))
    if P.get('hair'):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1)
        cutz = -.1 if male else -.35
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < cutz - (.0 if v.co.y > -.3 else -.45)], context='VERTS')
        sd = random.random() * 50
        for v in bm.verts:
            d = (1 + .07 * noise.noise(v.co * 3 + Vector((sd, 0, 0))) + (.04 if not male else 0)) * (.9 if hat and v.co.z > -.2 else 1)   # sous le bonnet/la casquette
            v.co = Vector((v.co.x * .088 * d, v.co.y * .099 * d + .012, v.co.z * .104 * d)) + hc + Vector((0, 0, .014))
        parts.append(finish(bm, name + 'hr', C['hair']))
        if P.get('long_hair'):
            if random.random() < .5:
                parts.append(sphere(name + 'lh', o + Vector((0, .06, 1.53)), (.09, .055, .17), C['hair'], 12, 7))
            else:
                parts.append(sphere(name + 'pt', o + Vector((0, .1, 1.62)), (.03, .035, .03), C['hair'], 8, 5))
                parts.append(cyl(name + 'pn', o + Vector((0, .115, 1.61)), o + Vector((0, .125, 1.44)), .03, .012, C['hair'], 8))
    if hat == 'cap':
        parts.append(sphere(name + 'cp', o + Vector((0, .004, 1.69)), (.092, .101, .076), C['hat'], 14, 8, cut=0))
        bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=14, radius=1)
        for v in bm.verts: v.co = Vector((v.co.x * .085, min(v.co.y, .2) * .075 - .1, 1.693 - .01 * v.co.y * v.co.y)) + o
        f = finish(bm, name + 'br', C['hat']); parts.append(f)
        bmf = bmesh.new(); bmf.from_mesh(f.data); bmesh.ops.reverse_faces(bmf, faces=bmf.faces[:])
        for v in bmf.verts: v.co.z -= .0015
        me2 = bpy.data.meshes.new(name + 'br2'); bmf.to_mesh(me2); bmf.free(); f2 = link(me2, name + 'br2'); set_color(f2, C['hat']); parts.append(f2)
    elif hat == 'beanie':
        parts.append(sphere(name + 'bn', o + Vector((0, .006, 1.675)), (.094, .102, .107), C['hat'], 14, 8, cut=-.12))
        parts.append(sphere(name + 'bf', o + Vector((0, .006, 1.632)), (.097, .105, .022), [x * .8 for x in C['hat'][:3]] + [1], 14, 3))
    return parts

def visor(name, off):
    o = Vector(off); n = 10; cs, us = [], []
    for i in range(n):
        a0, a1 = math.radians(-75 + 150 * i / n), math.radians(-75 + 150 * (i + 1) / n)
        p = lambda a, z: o + Vector((math.sin(a) * .135, -math.cos(a) * .14, z))
        cs.append((p(a0, 1.54), p(a1, 1.54), p(a1, 1.7), p(a0, 1.7))); us.append(((0, 0), (1, 0), (1, 1), (0, 1)))
    return quad_mesh(name, cs, us, 'visor')

def join(objs, name):
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); ob = bpy.context.view_layer.objects.active; ob.name = name; ob.data.name = name
    return ob

# ---------- palettes ----------
SKIN = ['#f1c9a5', '#e0b08a', '#c68e66', '#8d5a3b', '#f5d6bd', '#b97f58']
HAIR = ['#2a1d15', '#4a3121', '#7a5534', '#b89a6a', '#1a1a1a', '#8a8a86', '#a5552b']
TOPS = ['#a12a2a', '#2c4c7c', '#3d5a3a', '#e0e0dc', '#2a2a2e', '#c77d2a', '#6b3f72', '#4f6f86', '#8c2f3a', '#d6c25a', '#5b5b5b', '#1f5f5a']
PANTS = ['#2d3a52', '#3a3a3e', '#22252b', '#4e4434', '#6a6f78', '#1f2c45']
SHOES = ['#151515', '#e8e8e8', '#5a3a22', '#2a2a2a']
COATS = ['#3b3f45', '#6b5a43', '#20304a', '#7a2a2a', '#2f4636']
HATS = ['#b8322a', '#1d1d1d', '#2c4c7c', '#d9a221', '#e0e0dc']

def palette(female):
    top = random.choice(TOPS)
    return {'skin': lin(random.choice(SKIN)), 'hair': lin(random.choice(HAIR)), 'top': lin(top), 'sleeve': lin(top),
            'pants': lin(random.choice(PANTS)), 'shoes': lin(random.choice(SHOES)), 'coat': lin(random.choice(COATS)),
            'hat': lin(random.choice(HATS)), 'scarf': lin(random.choice(TOPS)), 'hands': None}

ARM = {
    'down':  lambda s: ((s * .23, -.03, .9), (s * .2, .4, 0), None),
    'hips':  lambda s: ((s * .17, .03, 1.0), (s * 1, .3, 0), (s * -.3, .3, -1)),
    'board': lambda s: ((s * .19, -.31, 1.36), (s, 0, -1), (s * -.4, -.3, .6)),
    'fist':  lambda s: ((.27, -.06, 1.95), (1, .2, -.2), (0, 0, 1)) if s > 0 else ((-.23, -.03, .9), (-.2, .4, 0), None),
    'sign':  lambda s: ((.07, -.27, 1.5), (1, 0, -.6), (-1, 0, 0)) if s > 0 else ((.02, -.26, 1.2), (-1, 0, -.6), (1, 0, 0)),
    'mega':  lambda s: ((.07, -.22, 1.55), (1, 0, -.7), (-.4, -1, 0)) if s > 0 else ((-.23, -.03, .9), (-.2, .4, 0), None),
    'banner': lambda s: ((.05, -.27, 1.42), (1, 0, -.6), (-1, 0, 0)) if s > 0 else ((.03, -.26, 1.08), (-1, 0, -.6), (1, 0, 0)),
    'shield': lambda s: ((.15, -.34, 1.18), (1, 0, -.5), (-.3, -1, 0)) if s > 0 else ((-.25, -.1, .95), (-.3, 1, 0), None),
    'apose': lambda s: ((s * .33, -.02, .93), (s * .2, .4, 0), None),
    'radio': lambda s: ((.1, -.13, 1.55), (1, 0, -1), (-.5, -.5, .4)) if s > 0 else ((-.23, -.03, .9), (-.2, .4, 0), None),
}
SLOGANS = 4

def protester(idx, pose, off=(0, 0, 0)):
    female = random.random() < .45
    C = palette(female); C['hands'] = C['skin']
    P = {'arm': ARM[pose], 'colors': C, 'g': random.uniform(.92, 1.15) * (.95 if female else 1),
         'shw': .9 if female else random.uniform(1, 1.08), 'hipw': 1.08 if female else 1,
         'stance': random.uniform(.0, .06), 'knee': random.uniform(0, .04),
         'long': random.random() < .75, 'coat': random.random() < .3, 'scarf': random.random() < .3,
         'vest': random.random() < .22, 'hair': random.random() < .9, 'long_hair': female and random.random() < .75,
         'hat': random.choice([None, None, 'cap', 'beanie']), 'beard': random.random() < .3, 'zip': random.random() < .4}
    if P['coat']: C['sleeve'] = C['coat']; C['top'] = C['coat'] if not P['vest'] else C['top']
    if random.random() < .25: C['hands'] = lin('#2a2a2a')   # gants
    name = 'P%d' % idx
    body, hands = human(name + '_b', P, off)
    parts = [body] + head(name, P, off)
    o = Vector(off); signs = []
    if random.random() < .25 and pose not in ('board',):
        parts.append(box(name + 'bp', o + Vector((0, .16 * P['g'], 1.22)), (.27, .13, .36), lin(random.choice(['#2a2a2e', '#3d5a3a', '#7a2a2a', '#2c4c7c'])), .035))
    cell = idx % SLOGANS
    cu, cv = (cell % 2) * .5, 1 - (cell // 2) * .25        # case de l'atlas (haut de l'image = v 1)
    cell_uv = ((cu, cv - .25), (cu + .5, cv - .25), (cu + .5, cv), (cu, cv))
    back_uv = ((.02, .02), (.98, .02), (.98, .4), (.02, .4))
    def board(cx, cy, z0, w, h):
        x0, x1, y = cx - w / 2, cx + w / 2, cy
        front = ((x0, y, z0), (x1, y, z0), (x1, y, z0 + h), (x0, y, z0 + h))
        back = ((x1, y + .012, z0), (x0, y + .012, z0), (x0, y + .012, z0 + h), (x1, y + .012, z0 + h))
        return quad_mesh(name + '_s', [front, back], [cell_uv, back_uv], 'sign')
    if pose == 'sign':
        hx, hy = hands[1][0].x, hands[1][0].y
        parts.append(cyl(name + 'pl', (hx, hy + .02, hands[-1][0].z - .25), (hx, hy + .02, 2.08 + o.z), .016, .016, lin('#b08a5a'), 6))
        signs.append(board(hx, hy - .005, 1.92, .72, .5))
    elif pose == 'board':
        signs.append(board(o.x, hands[1][0].y - .04, 1.1, .62, .44))
    elif pose == 'mega':
        h = hands[1][0]
        parts.append(cyl(name + 'mg', (h.x - .02, h.y + .03, h.z + .02), (h.x - .03, h.y - .2, h.z + .03), .035, .085, lin('#e8e8e4'), 12))
        parts.append(cyl(name + 'mr', (h.x - .03, h.y - .19, h.z + .03), (h.x - .03, h.y - .21, h.z + .03), .087, .087, lin('#c0262c'), 12))
    elif pose == 'fist' and random.random() < .5:   # drapeau
        h = hands[1][0]
        parts.append(cyl(name + 'fp', (h.x, h.y, h.z - .3), (h.x, h.y, h.z + .9), .014, .014, lin('#d0d0d0'), 6))
        fc = random.choice(['#c0262c', '#1f4fa0', '#2f8a3a', '#e8c21a'])
        bm = bmesh.new()
        for i in range(7):
            for j in range(4):
                bm.verts.new((h.x + .09 * i, h.y + math.sin(i * .9) * .04, h.z + .4 + .15 * j))
        bm.verts.ensure_lookup_table()
        for i in range(6):
            for j in range(3):
                bm.faces.new([bm.verts[i * 4 + j], bm.verts[(i + 1) * 4 + j], bm.verts[(i + 1) * 4 + j + 1], bm.verts[i * 4 + j + 1]])
        fl = finish(bm, name + 'fl', lin(fc)); parts.append(fl)
        bmf = bmesh.new(); bmf.from_mesh(fl.data); bmesh.ops.reverse_faces(bmf, faces=bmf.faces[:])   # verso
        me2 = bpy.data.meshes.new(name + 'fl2'); bmf.to_mesh(me2); bmf.free(); f2 = link(me2, name + 'fl2'); set_color(f2, lin(fc)); parts.append(f2)
    hs = random.uniform(.93, 1.0) if female else random.uniform(.98, 1.08)
    out = [join(parts, name + '_body')] + [join(signs, name + '_sign')] if signs else [join(parts, name + '_body')]
    S = Matrix.Translation(o) @ Matrix.Scale(hs, 4) @ Matrix.Translation(-o)
    for ob in out: ob.data.transform(S)
    return out

def gendarme(idx, pose, off=(0, 0, 0)):
    C = {'skin': lin(random.choice(SKIN[:3] + SKIN[5:])), 'top': lin('#1e2a40'), 'sleeve': lin('#1e2a40'), 'pants': lin('#1e2a40'),
         'shoes': lin('#121212'), 'hands': lin('#151515'), 'coat': lin('#1e2a40')}
    P = {'arm': ARM[pose], 'colors': C, 'g': 1.12, 'shw': 1.06, 'stance': .07, 'knee': .03, 'long': True}
    name = 'G%d' % idx; o = Vector(off)
    body, hands = human(name + '_b', P, off)
    armor = lin('#1b1f26')
    parts = [body] + head(name, P, off, 'helmet')
    parts.append(box(name + 'ch', o + Vector((0, -.01, 1.25)), (.37, .27, .36), armor, .05))
    parts.append(box(name + 'bk', o + Vector((0, .03, 1.03)), (.33, .24, .07), lin('#101216'), .02))      # ceinturon
    for s in (-1, 1):
        parts.append(box(name + 'po', o + Vector((s * .15, -.09, 1.02)), (.08, .05, .09), lin('#101216'), .012))
        parts.append(sphere(name + 'sp', o + Vector((s * .2 * 1.06, 0, 1.42)), (.085, .085, .07), armor, 8, 6, cut=-.3))
        parts.append(box(name + 'sg', o + Vector((s * (.1 + .07 * .6 + .005), -.06, .3)), (.1, .06, .36), armor, .02))
        parts.append(sphere(name + 'kp', o + Vector((s * (.1 + .07 * .6), -.07, .5)), (.065, .045, .07), armor, 8, 5))
        h, w = hands[s]
    # protège-avant-bras
    for s in (-1, 1):
        h, w = hands[s]
        parts.append(cyl(name + 'fa', w + (h - w) * -1.2, w + (h - w) * -4.2, .05, .052, armor, 10))
    shield = []
    if pose == 'shield':
        h = hands[1][0]
        cx, cy, z0, W, H = h.x - .06, h.y - .07, .62, .56, 1.0
        shield.append(quad_mesh(name + '_shield', [((cx - W / 2, cy, z0), (cx + W / 2, cy, z0), (cx + W / 2, cy, z0 + H), (cx - W / 2, cy, z0 + H))], [((0, 0), (1, 0), (1, 1), (0, 1))], 'shield'))
        r = hands[-1][0]
        parts.append(cyl(name + 'tf', (r.x, r.y - .02, r.z + .12), (r.x, r.y - .02, r.z - .45), .017, .017, lin('#111111'), 8))
    else:
        r = hands[1][0]
        parts.append(box(name + 'rd', r + Vector((0, -.03, .05)), (.05, .03, .13), lin('#111111'), .008))
    out = [join(parts, name + '_body'), visor(name + '_visor', off)] + shield
    S = Matrix.Translation(o) @ Matrix.Scale(1.02, 4) @ Matrix.Translation(-o)
    for ob in out: ob.data.transform(S)
    return out

def banner(off):
    o = Vector(off); parts = []; random.seed(77)
    for k, sx in enumerate((-1.85, 1.85)):
        C = palette(False); C['hands'] = C['skin']
        P = {'arm': ARM['banner'], 'colors': C, 'g': 1.02, 'shw': 1, 'stance': .04, 'knee': .02, 'long': True,
             'hair': True, 'hat': 'beanie' if k else None, 'coat': k == 0, 'vest': k == 1}
        if P['coat']: C['sleeve'] = C['coat']; C['top'] = C['coat']
        b, hands = human('BN%d' % k, P, o + Vector((sx, 0, 0)))
        parts += [b] + head('BN%d' % k, P, o + Vector((sx, 0, 0)))
        h = hands[1][0]
        parts.append(cyl('BNp%d' % k, (h.x, h.y + .02, .62), (h.x, h.y + .02, 1.62), .018, .018, lin('#b08a5a'), 6))
        if k == 0: x0 = h.x
        else: x1 = h.x
    y = o.y - .29
    cloth = quad_mesh('BANNER_cloth', [((x0, y, 0.78), (x1, y, 0.78), (x1, y, 1.45), (x0, y, 1.45)),
                                       ((x1, y + .01, 0.78), (x0, y + .01, 0.78), (x0, y + .01, 1.45), (x1, y + .01, 1.45))],
                      [((0, 0), (1, 0), (1, 1), (0, 1)), ((0, 0), (1, 0), (1, 1), (0, 1))], 'banner')
    return [join(parts, 'BANNER_body'), cloth]

# ---------- construction ----------
POSES = ['sign', 'down', 'fist', 'board', 'hips', 'mega', 'sign', 'down', 'fist', 'board', 'sign', 'down']
groups = []
for i, pz in enumerate(POSES): groups.append(protester(i, pz, (i * 2.5, 0, 0)))
for i, pz in enumerate(['shield', 'shield', 'radio']): groups.append(gendarme(i, pz, (i * 2.5, 8, 0)))
groups.append(banner((0, 16, 0)))

# ---------- manifestants animés : un squelette commun, plusieurs corps, cinq animations ----------
def bones_of(J):
    B = [('hips', J['pel'], J['wai'], None), ('spine', J['wai'], J['che'], 'hips'),
         ('neck', Vector((0, 0, 1.43)), Vector((0, 0, 1.56)), 'spine'), ('head', Vector((0, 0, 1.56)), Vector((0, 0, 1.8)), 'neck')]
    for k in 'LR':
        B += [('upper_arm_' + k, J['sh' + k], J['el' + k], 'spine'), ('forearm_' + k, J['el' + k], J['wr' + k], 'upper_arm_' + k),
              ('hand_' + k, J['wr' + k], J['ha' + k], 'forearm_' + k),
              ('thigh_' + k, J['hip' + k], J['kne' + k], 'hips'), ('shin_' + k, J['kne' + k], J['ank' + k], 'thigh_' + k),
              ('foot_' + k, J['ank' + k], J['toe' + k], 'shin_' + k)]
    return B

def rigid(ob, bone):
    vg = ob.vertex_groups.new(name=bone); vg.add(range(len(ob.data.vertices)), 1.0, 'REPLACE')

def skin_weights(ob, B, off):
    o = Vector(off); groups = {n: ob.vertex_groups.new(name=n) for n, *_ in B}
    for vt in ob.data.vertices:
        p = vt.co - o
        d = sorted(((dist_seg(p, h, t), n) for n, h, t, _ in B))[:2]
        w = [1 / (x + 1e-4) ** 4 for x, _ in d]; sw = sum(w)
        for (x, n), wi in zip(d, w): groups[n].add([vt.index], wi / sw, 'REPLACE')

TOOL_D = Vector((0, -.5, -.87))
def actor(idx, tool, off, dark=False):
    random.seed(300 + idx)
    female = tool is None and not dark and random.random() < .4
    C = palette(female); C['hands'] = C['skin']
    P = {'arm': ARM['apose'], 'colors': C, 'g': random.uniform(.95, 1.12), 'shw': 1, 'hipw': 1, 'stance': .03, 'knee': 0,
         'long': random.random() < .7, 'coat': random.random() < .25, 'scarf': tool is not None or dark or random.random() < .3,
         'vest': random.random() < .2, 'hair': True, 'long_hair': female, 'hat': random.choice([None, 'cap', 'beanie'] if tool is None and not dark else ['beanie', 'cap']), 'beard': random.random() < .3, 'zip': random.random() < .4}
    if P['coat']: C['sleeve'] = C['coat']; C['top'] = C['coat'] if not P['vest'] else C['top']
    if tool or dark: C['scarf'] = lin('#1d1d1d'); C['top'] = C['sleeve'] = lin(random.choice(['#1d1d1d', '#2a2a2e', '#3a3a3e']))   # tenue sombre, foulard
    name = ('A%d' if dark else 'W%d' if tool else 'K%d') % idx
    body, hands = human(name + '_b', P, off)
    J = {k: v.copy() for k, v in LAST_J.items()}; B = bones_of(J)
    skin_weights(body, B, off)
    parts = [body]
    for hp in head(name, P, off): rigid(hp, 'head'); parts.append(hp)
    o = Vector(off)
    if P.get('scarf') and (tool or dark):   # foulard remonté sur le visage
        f = sphere(name + 'fz', o + Vector((0, -.03, 1.6)), (.085, .085, .06), C['scarf'], 10, 6); rigid(f, 'head'); parts.append(f)
    if tool:
        H = J['haR'] + o
        if tool == 'bar':
            t = cyl(name + 'tb', H - TOOL_D * .15, H + TOOL_D * .85, .017, .017, lin('#6d7075'), 8); rigid(t, 'hand_R'); parts.append(t)
        else:
            t = cyl(name + 'th', H - TOOL_D * .12, H + TOOL_D * .78, .02, .02, lin('#9b7a52'), 8); rigid(t, 'hand_R'); parts.append(t)
            tip, pp = H + TOOL_D * .76, Vector((0, .87, -.5))
            t2 = cyl(name + 'tp', tip - pp * .3, tip + pp * .26, .006, .028, lin('#4a4d52'), 8); rigid(t2, 'hand_R'); parts.append(t2)
    ob = join(parts, name + '_body')
    return [ob], B

ACTORS = []
for i in range(6): ACTORS.append(actor(i, None, (i * 2.5, 24, 0)))
for i, tl in enumerate(['bar', 'bar', 'pick', 'pick']): ACTORS.append(actor(i, tl, ((6 + i) * 2.5, 24, 0)))
for i in range(4): ACTORS.append(actor(10 + i, None, ((10 + i) * 2.5, 24, 0), dark=True))   # agresseurs venus par le porche
RIG_BONES = ACTORS[0][1]
for g, _ in ACTORS: groups.append(g)

# ---------- occlusion ambiante (Cycles) dans les couleurs de sommets ----------
gm = bpy.data.meshes.new('ground'); gm.from_pydata([(-50, -50, 0), (80, -50, 0), (80, 80, 0), (-50, 80, 0)], [], [(0, 1, 2, 3)])
ground = link(gm, 'ground')
sc.world = bpy.data.worlds.new('W'); sc.world.light_settings.distance = .7
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 48
sc.render.bake.target = 'VERTEX_COLORS'
bodies = [ob for g in groups for ob in g if ob.data.color_attributes.get('Base')]
for o in bpy.context.selected_objects: o.select_set(False)
for ob in bodies:
    a = ob.data.color_attributes.new('AO', 'FLOAT_COLOR', 'CORNER'); ob.data.color_attributes.active_color = a; ob.select_set(True)
bpy.context.view_layer.objects.active = bodies[0]
bpy.ops.object.bake(type='AO')
for ob in bodies:
    me = ob.data; base, ao = me.color_attributes['Base'], me.color_attributes['AO']
    col = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    for c, b, a in zip(col.data, base.data, ao.data):
        k = .32 + .68 * a.color[0]
        c.color = (b.color[0] * k, b.color[1] * k, b.color[2] * k, 1)
    me.color_attributes.remove(me.color_attributes['Base']); me.color_attributes.remove(me.color_attributes['AO'])
    me.color_attributes.active_color = me.color_attributes['Col']; me.color_attributes.render_color_index = 0

tris = 0
for g in groups:
    for ob in g:
        t = sum(len(p.vertices) - 2 for p in ob.data.polygons); tris += t; print(ob.name, t)
print('triangles', tris)

# ---------- rendu de présentation (facultatif) ----------
if RENDER:
    for g, _ in ACTORS:
        for ob in g: ob.hide_render = True
    lay = bpy.data.objects.new('ground_r', ground.data)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam)
    import os
    if os.environ.get('FACE'): cam.location = (2.5 + float(os.environ['FACE']), -.75, 1.64); cam.rotation_euler = (math.radians(90), 0, 0); cam.data.lens = 60
    elif os.environ.get('CLOSE'): cam.location = (3.2, -5.2, 1.6); cam.rotation_euler = (math.radians(86), 0, math.radians(8)); cam.data.lens = 30
    else: cam.location = (13.5, -12, 4.2); cam.rotation_euler = (math.radians(76), 0, math.radians(18)); cam.data.lens = 28
    sc.camera = cam
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(30)); sc.collection.objects.link(sun)
    sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.6, .7, .8, 1); sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 1
    gmat = bpy.data.materials.new('g'); gmat.use_nodes = True; gmat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.45, .4, .33, 1); ground.data.materials.clear(); ground.data.materials.append(gmat)
    sc.render.resolution_x, sc.render.resolution_y = 1400, 800; sc.cycles.samples = 64
    try: sc.cycles.use_denoising = True
    except Exception: pass
    sc.render.filepath = RENDER
    bpy.ops.render.render(write_still=True)

# ---------- export ----------
for g in groups:
    for ob in g:
        # ramène chaque personnage à l'origine (pieds en 0, face vers −y, soit +z dans three.js)
        pass
for o in bpy.context.selected_objects: o.select_set(False)
offs = {}
for i in range(len(POSES)): offs['P%d' % i] = Vector((i * 2.5, 0, 0))
for i in range(3): offs['G%d' % i] = Vector((i * 2.5, 8, 0))
offs['BANNER'] = Vector((0, 16, 0))
for i in range(6): offs['K%d' % i] = Vector((i * 2.5, 24, 0))
for i in range(4): offs['W%d' % i] = Vector(((6 + i) * 2.5, 24, 0))
for i in range(4): offs['A%d' % (10 + i)] = Vector(((10 + i) * 2.5, 24, 0))
for g in groups:
    for ob in g:
        ob.data.transform(Matrix.Translation(-offs[ob.name.split('_')[0]])); ob.select_set(True)

# ---------- squelette et animations (exportées en pistes NLA) ----------
arm = bpy.data.armatures.new('RIG'); rig = bpy.data.objects.new('RIG', arm); sc.collection.objects.link(rig)
for o in bpy.context.selected_objects: o.select_set(False)
bpy.context.view_layer.objects.active = rig; rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
eb = {}
for n, h, t, par in RIG_BONES:
    b = arm.edit_bones.new(n); b.head = h; b.tail = t; b.roll = 0
    if par: b.parent = eb[par]
    eb[n] = b
bpy.ops.object.mode_set(mode='OBJECT')
from mathutils import Euler, Quaternion
R = math.radians
STAND = {'upper_arm_L': (0, 12, 0), 'upper_arm_R': (0, -12, 0), 'forearm_L': (-10, 0, 0), 'forearm_R': (-10, 0, 0)}
CLIPS = {
  # deux poings levés qui pompent vers le ciel (bras vers l'avant et le haut, pas sur les côtés : pas de battement d'ailes)
  'cheer': (1.1, [(0, {'upper_arm_L': (-160, -10, 0), 'upper_arm_R': (-160, 10, 0), 'forearm_L': (-8, 0, 0), 'forearm_R': (-8, 0, 0), 'head': (-10, 0, 0)}),
                  (.55, {'upper_arm_L': (-138, -12, 0), 'upper_arm_R': (-138, 12, 0), 'forearm_L': (-42, 0, 0), 'forearm_R': (-42, 0, 0), 'head': (-5, 0, 0), 'spine': (3, 0, 0)})]),
  'fist': (.9, [(0, {'upper_arm_R': (-165, 8, 0), 'forearm_R': (-5, 0, 0), 'head': (-8, 0, 0)}),
                (.45, {'upper_arm_R': (-115, 10, 0), 'forearm_R': (-65, 0, 0), 'head': (-4, 0, 0), 'spine': (4, 0, 0)})]),
  'throw': (2.6, [(0, {}),
                  (.55, {'spine': (35, 0, 0), 'upper_arm_R': (-45, -10, 0), 'forearm_R': (-15, 0, 0), 'upper_arm_L': (-20, 12, 0), 'thigh_L': (-12, 0, 0), 'shin_L': (18, 0, 0), 'thigh_R': (-12, 0, 0), 'shin_R': (18, 0, 0)}),
                  (1.1, {'spine': (-8, 0, -30), 'head': (0, 0, 25), 'upper_arm_R': (30, 90, 0), 'forearm_R': (0, 90, 0), 'upper_arm_L': (-70, 0, 0), 'forearm_L': (-20, 0, 0), 'thigh_L': (-15, 0, 0), 'shin_L': (15, 0, 0)}),
                  (1.42, {'spine': (18, 0, 28), 'head': (0, 0, -10), 'upper_arm_R': (-85, -15, 0), 'forearm_R': (-10, 0, 0), 'upper_arm_L': (-10, 30, 0), 'thigh_L': (-25, 0, 0), 'shin_L': (20, 0, 0), 'thigh_R': (10, 0, 0)}),
                  (1.8, {'spine': (28, 0, 20), 'upper_arm_R': (-45, -35, 0), 'forearm_R': (-20, 0, 0), 'upper_arm_L': (0, 15, 0), 'thigh_L': (-15, 0, 0), 'shin_L': (15, 0, 0)})]),
  'smash': (1.3, [(0, {'spine': (10, 0, 0), 'upper_arm_L': (-50, 0, -22), 'upper_arm_R': (-50, 0, 22), 'forearm_L': (-25, 0, 0), 'forearm_R': (-25, 0, 0)}),
                  (.6, {'spine': (-12, 0, 0), 'head': (-10, 0, 0), 'upper_arm_L': (-160, -12, 0), 'upper_arm_R': (-160, 12, 0), 'forearm_L': (-35, 0, 0), 'forearm_R': (-35, 0, 0)}),
                  (.82, {'spine': (32, 0, 0), 'head': (10, 0, 0), 'upper_arm_L': (-60, 0, -22), 'upper_arm_R': (-60, 0, 22), 'forearm_L': (-10, 0, 0), 'forearm_R': (-10, 0, 0),
                         'thigh_L': (-12, 0, 0), 'shin_L': (16, 0, 0), 'thigh_R': (-12, 0, 0), 'shin_R': (16, 0, 0)})]),
  'kick': (1.4, [(0, {'upper_arm_L': (0, -10, 0), 'upper_arm_R': (0, 10, 0)}),
                 (.45, {'thigh_R': (25, 0, 0), 'shin_R': (70, 0, 0), 'spine': (-5, 0, 0), 'upper_arm_L': (-20, -35, 0), 'upper_arm_R': (20, 35, 0), 'thigh_L': (-5, 0, 0), 'shin_L': (10, 0, 0)}),
                 (.72, {'thigh_R': (-80, 0, 0), 'shin_R': (8, 0, 0), 'foot_R': (-15, 0, 0), 'spine': (-18, 0, 0), 'upper_arm_L': (-30, -45, 0), 'upper_arm_R': (10, 45, 0), 'shin_L': (8, 0, 0)}),
                 (1.0, {'thigh_R': (-30, 0, 0), 'shin_R': (60, 0, 0), 'spine': (-5, 0, 0)})]),
  # ---- scène de l'agression (porche) ----
  'walk': (1.0, [(0, {'thigh_L': (-24, 0, 0), 'shin_L': (6, 0, 0), 'thigh_R': (18, 0, 0), 'shin_R': (16, 0, 0), 'upper_arm_L': (18, 12, 0), 'upper_arm_R': (-18, -12, 0), 'forearm_L': (-12, 0, 0), 'forearm_R': (-22, 0, 0), 'spine': (3, 0, 4)}),
                 (.25, {'thigh_L': (-2, 0, 0), 'shin_L': (6, 0, 0), 'thigh_R': (-14, 0, 0), 'shin_R': (48, 0, 0), 'spine': (3, 0, 0)}),
                 (.5, {'thigh_R': (-24, 0, 0), 'shin_R': (6, 0, 0), 'thigh_L': (18, 0, 0), 'shin_L': (16, 0, 0), 'upper_arm_R': (18, -12, 0), 'upper_arm_L': (-18, 12, 0), 'forearm_R': (-12, 0, 0), 'forearm_L': (-22, 0, 0), 'spine': (3, 0, -4)}),
                 (.75, {'thigh_R': (-2, 0, 0), 'shin_R': (6, 0, 0), 'thigh_L': (-14, 0, 0), 'shin_L': (48, 0, 0), 'spine': (3, 0, 0)})]),
  'run': (.68, [(0, {'thigh_L': (-45, 0, 0), 'shin_L': (25, 0, 0), 'thigh_R': (25, 0, 0), 'shin_R': (35, 0, 0), 'upper_arm_L': (40, 12, 0), 'upper_arm_R': (-50, -12, 0), 'forearm_L': (-70, 0, 0), 'forearm_R': (-85, 0, 0), 'spine': (14, 0, 8)}),
                (.17, {'thigh_L': (-8, 0, 0), 'shin_L': (15, 0, 0), 'thigh_R': (-30, 0, 0), 'shin_R': (100, 0, 0), 'upper_arm_L': (0, 12, 0), 'upper_arm_R': (0, -12, 0), 'forearm_L': (-80, 0, 0), 'forearm_R': (-80, 0, 0), 'spine': (14, 0, 0)}),
                (.34, {'thigh_R': (-45, 0, 0), 'shin_R': (25, 0, 0), 'thigh_L': (25, 0, 0), 'shin_L': (35, 0, 0), 'upper_arm_R': (40, -12, 0), 'upper_arm_L': (-50, 12, 0), 'forearm_R': (-70, 0, 0), 'forearm_L': (-85, 0, 0), 'spine': (14, 0, -8)}),
                (.51, {'thigh_R': (-8, 0, 0), 'shin_R': (15, 0, 0), 'thigh_L': (-30, 0, 0), 'shin_L': (100, 0, 0), 'upper_arm_L': (0, 12, 0), 'upper_arm_R': (0, -12, 0), 'forearm_L': (-80, 0, 0), 'forearm_R': (-80, 0, 0), 'spine': (14, 0, 0)})]),
  'idle': (3.2, [(0, {'upper_arm_R': (-30, -8, 0), 'forearm_R': (-95, 0, 0), 'upper_arm_L': (-12, 10, 0), 'forearm_L': (-55, 0, 0), 'head': (28, 0, 0), 'spine': (4, 0, 0)}),   # regarde son téléphone
                 (1.6, {'upper_arm_R': (-33, -8, 0), 'forearm_R': (-98, 0, 0), 'upper_arm_L': (-12, 10, 0), 'forearm_L': (-58, 0, 0), 'head': (24, 0, 8), 'spine': (5, 0, 0)})]),
  'guard': (.8, [(0, {'upper_arm_L': (-95, 15, 0), 'upper_arm_R': (-95, -15, 0), 'forearm_L': (-110, 0, 0), 'forearm_R': (-110, 0, 0), 'spine': (-8, 0, 0), 'head': (15, 0, 0), 'thigh_L': (-10, 0, 0), 'shin_L': (15, 0, 0)}),
                 (.4, {'upper_arm_L': (-100, 15, 0), 'upper_arm_R': (-100, -15, 0), 'forearm_L': (-115, 0, 0), 'forearm_R': (-115, 0, 0), 'spine': (-12, 0, 4), 'head': (20, 0, 0), 'thigh_L': (-10, 0, 0), 'shin_L': (15, 0, 0)})]),
  'punch': (.9, [(0, {'upper_arm_R': (-60, -10, 0), 'forearm_R': (-110, 0, 0), 'upper_arm_L': (-70, 10, 0), 'forearm_L': (-110, 0, 0), 'spine': (8, 0, 0), 'thigh_L': (-15, 0, 0), 'shin_L': (12, 0, 0)}),
                 (.22, {'upper_arm_R': (-88, -5, 0), 'forearm_R': (-8, 0, 0), 'upper_arm_L': (-60, 10, 0), 'forearm_L': (-115, 0, 0), 'spine': (14, 0, -22), 'thigh_L': (-18, 0, 0), 'shin_L': (12, 0, 0)}),
                 (.42, {'upper_arm_R': (-60, -10, 0), 'forearm_R': (-110, 0, 0), 'upper_arm_L': (-70, 10, 0), 'forearm_L': (-110, 0, 0), 'spine': (8, 0, 0), 'thigh_L': (-15, 0, 0), 'shin_L': (12, 0, 0)}),
                 (.64, {'upper_arm_L': (-88, 5, 0), 'forearm_L': (-8, 0, 0), 'upper_arm_R': (-60, -10, 0), 'forearm_R': (-115, 0, 0), 'spine': (14, 0, 22), 'thigh_L': (-18, 0, 0), 'shin_L': (12, 0, 0)})]),
  'kickg': (1.1, [(0, {'upper_arm_L': (-25, 20, 0), 'upper_arm_R': (-25, -20, 0), 'forearm_L': (-60, 0, 0), 'forearm_R': (-60, 0, 0), 'spine': (10, 0, 0)}),   # coup de pied vers le sol
                  (.4, {'thigh_R': (30, 0, 0), 'shin_R': (70, 0, 0), 'spine': (4, 0, 0), 'upper_arm_L': (-35, 30, 0), 'upper_arm_R': (10, -25, 0), 'forearm_L': (-50, 0, 0), 'thigh_L': (-6, 0, 0), 'shin_L': (12, 0, 0)}),
                  (.62, {'thigh_R': (-42, 0, 0), 'shin_R': (12, 0, 0), 'foot_R': (-20, 0, 0), 'spine': (-6, 0, 0), 'upper_arm_L': (-15, 35, 0), 'upper_arm_R': (-30, -30, 0), 'thigh_L': (-6, 0, 0), 'shin_L': (14, 0, 0)}),
                  (.85, {'thigh_R': (-10, 0, 0), 'shin_R': (30, 0, 0), 'spine': (6, 0, 0)})]),
  # chute en arrière (le basculement du corps entier est fait dans la page) puis immobile au sol
  'fall': (1.0, [(0, {'upper_arm_L': (-95, 15, 0), 'upper_arm_R': (-95, -15, 0), 'forearm_L': (-110, 0, 0), 'forearm_R': (-110, 0, 0), 'spine': (-8, 0, 0), 'head': (15, 0, 0)}),
                 (.3, {'spine': (-15, 0, 6), 'head': (-25, 0, 0), 'upper_arm_L': (-60, -40, 0), 'upper_arm_R': (-70, 40, 0), 'forearm_L': (-30, 0, 0), 'forearm_R': (-30, 0, 0), 'thigh_L': (-30, 0, 0), 'shin_L': (40, 0, 0), 'thigh_R': (-15, 0, 0), 'shin_R': (25, 0, 0)}),
                 (.7, {'spine': (8, 0, 0), 'head': (20, 0, 0), 'upper_arm_L': (-110, -35, 0), 'upper_arm_R': (-100, 35, 0), 'forearm_L': (-20, 0, 0), 'forearm_R': (-20, 0, 0), 'thigh_L': (-35, 0, 0), 'shin_L': (45, 0, 0), 'thigh_R': (-20, 0, 0), 'shin_R': (20, 0, 0)}),
                 (1.0, {'upper_arm_L': (-160, -40, 0), 'upper_arm_R': (-150, 45, 0), 'forearm_L': (-25, 0, 0), 'forearm_R': (-15, 0, 0), 'thigh_L': (-30, 0, 0), 'shin_L': (55, 0, 0), 'thigh_R': (-4, 0, 0), 'shin_R': (6, 0, 0), 'head': (0, 0, 35)})], 'once'),
  'lie': (4.0, [(0, {'upper_arm_L': (-160, -40, 0), 'upper_arm_R': (-150, 45, 0), 'forearm_L': (-25, 0, 0), 'forearm_R': (-15, 0, 0), 'thigh_L': (-30, 0, 0), 'shin_L': (55, 0, 0), 'thigh_R': (-4, 0, 0), 'shin_R': (6, 0, 0), 'head': (0, 0, 35)}),
                (2.0, {'upper_arm_L': (-160, -40, 0), 'upper_arm_R': (-150, 45, 0), 'forearm_L': (-25, 0, 0), 'forearm_R': (-15, 0, 0), 'thigh_L': (-30, 0, 0), 'shin_L': (55, 0, 0), 'thigh_R': (-4, 0, 0), 'shin_R': (6, 0, 0), 'head': (0, 0, 33), 'spine': (-2, 0, 0)})]),
}
sc.render.fps = 30
rig.animation_data_create()
for pb in rig.pose.bones: pb.rotation_mode = 'QUATERNION'
names = [n for n, *_ in RIG_BONES]
for cname, (length, keys, *once) in CLIPS.items():
    act = bpy.data.actions.new(cname); rig.animation_data.action = act
    prev = {}
    for t, k in (keys if once else keys + [(length, keys[0][1])]):
        pose = dict(STAND); pose.update(k)
        for n in names:
            D = Euler([R(a) for a in pose.get(n, (0, 0, 0))], 'XYZ').to_quaternion()
            Rb = arm.bones[n].matrix_local.to_quaternion()
            q = Rb.inverted() @ D @ Rb
            if n in prev and prev[n].dot(q) < 0: q.negate()
            prev[n] = q
            pb = rig.pose.bones[n]; pb.rotation_quaternion = q
            pb.keyframe_insert('rotation_quaternion', frame=1 + round(t * 30))
    tr = rig.animation_data.nla_tracks.new(); tr.name = cname
    tr.strips.new(cname, 1, act)
    rig.animation_data.action = None
for g, _ in ACTORS:
    for ob in g:
        ob.parent = rig
        m = ob.modifiers.new('Armature', 'ARMATURE'); m.object = rig
for o in bpy.context.selected_objects: o.select_set(False)
for g in groups:
    for ob in g: ob.select_set(True)
rig.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_vertex_color='ACTIVE',
                          export_normals=True, export_texcoords=True, export_materials='EXPORT', export_yup=True, export_apply=False,
                          export_animations=True, export_animation_mode='NLA_TRACKS', export_skins=True, export_anim_slide_to_zero=True, export_force_sampling=True)
print('ok', OUT)
