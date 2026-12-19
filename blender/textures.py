# Textures de façades, toits et sols, modélisées en 3D puis photographiées en vue orthogonale avec Cycles.
# Le relief (encadrements, appuis, volets à lames, tuiles, gravier) donne ombres douces et occlusion ;
# l'éclairage principal (soleil, ombres portées) reste celui de l'éclairage précalculé de la page.
# Chaque image est normalisée : le mur nu (ou la moyenne du sol) garde exactement la couleur d'origine.
# Lancer : bl/bin/python textures.py -- dossier_sortie [nom ...]
import bpy, bmesh, math, random, sys, os
import numpy as np
from mathutils import Vector, Matrix, noise

a = sys.argv[sys.argv.index('--') + 1:]
OUT = a[0]; ONLY = set(a[1:])
os.makedirs(OUT, exist_ok=True)

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return np.array([x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c])

MATS = {}
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); MATS.clear()
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 64; sc.cycles.use_denoising = False
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    sc.world = bpy.data.worlds.new('W'); sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (1, 1, 1, 1); bg.inputs['Strength'].default_value = 1
    sc.cycles.max_bounces = 3
    return sc

def mat(name, col, rough=.9, bump=0, bscale=40, var=0, vscale=3, emit=None, grad=None):
    """matériau diffus ; bump : relief fin (bruit) ; var : variation de teinte à grande échelle ; grad : dégradé vertical (vitres)"""
    key = (name, tuple(np.round(col, 4)), bump, var)
    if key in MATS: return MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough
    c = (*col, 1)
    if var or grad:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        if grad:
            sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs[0])
            mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = grad[0]; mr.inputs['From Max'].default_value = grad[1]
            nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
            mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs['A'].default_value = (*grad[2], 1); mx.inputs['B'].default_value = (*grad[3], 1)
            nt.links.new(mr.outputs['Result'], mx.inputs['Factor']); nt.links.new(mx.outputs['Result'], b.inputs['Base Color'])
        else:
            nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = vscale; nz.inputs['Detail'].default_value = 4
            nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
            mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 1 - var; mr.inputs['To Max'].default_value = 1 + var
            nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
            mm = nt.nodes.new('ShaderNodeMix'); mm.data_type = 'RGBA'; mm.blend_type = 'MULTIPLY'; mm.inputs['Factor'].default_value = 1
            mm.inputs['A'].default_value = c
            cr = nt.nodes.new('ShaderNodeCombineColor'); [nt.links.new(mr.outputs['Result'], cr.inputs[i]) for i in range(3)]
            nt.links.new(cr.outputs['Color'], mm.inputs['B']); nt.links.new(mm.outputs['Result'], b.inputs['Base Color'])
    else:
        b.inputs['Base Color'].default_value = c
    if bump:
        tc2 = nt.nodes.new('ShaderNodeTexCoord'); nz2 = nt.nodes.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = bscale; nz2.inputs['Detail'].default_value = 8
        nt.links.new(tc2.outputs['Object'], nz2.inputs['Vector'])
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; nt.links.new(nz2.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    MATS[key] = m
    return m

def boxo(c, s, m, rot=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2]))
    if rot is not None:
        for v in bm.verts: v.co = rot @ v.co
    j = random.uniform(-.004, .004)   # décalage minime : deux pièces jointives ne partagent jamais la même face avant
    for v in bm.verts: v.co += Vector(c) + Vector((0, j, 0))
    me = bpy.data.meshes.new('b'); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('b', me); bpy.context.scene.collection.objects.link(ob); me.materials.append(m); return ob

def camera(sc, cx, cz, w, h, res_w, top=False):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = w; cam.data.sensor_fit = 'HORIZONTAL'
    if top: cam.location = (cx, cz, 10); cam.rotation_euler = (0, 0, 0)
    else: cam.location = (cx, -10, cz); cam.rotation_euler = (math.radians(90), 0, 0)
    cam.data.clip_end = 50
    sc.render.resolution_x = res_w; sc.render.resolution_y = round(res_w * h / w); sc.render.resolution_percentage = 100

def sun(sc, elev, az, k):
    s = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); s.data.energy = k; s.data.angle = math.radians(3)
    s.rotation_euler = (math.radians(90 - elev), 0, math.radians(az)); sc.collection.objects.link(s)

def render(sc):
    p = os.path.join(OUT, '_tmp.exr')
    sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '32'; sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(p); W, H = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1, :, :3].copy()   # ligne 0 = haut
    bpy.data.images.remove(im); os.remove(p)
    return px

def seamless(img, bw, axis):
    """fondu des bords pour que l'image se répète sans couture (axe 1 : gauche/droite, 0 : haut/bas)"""
    n = img.shape[axis]; out = img.copy()
    for i in range(bw):
        t = .5 * (1 - i / bw)   # au bord : moitié de l'autre côté
        if axis == 1:
            l, r = img[:, i].copy(), img[:, n - 1 - i].copy(); out[:, i] = l * (1 - t) + r * t; out[:, n - 1 - i] = r * (1 - t) + l * t
        else:
            l, r = img[i].copy(), img[n - 1 - i].copy(); out[i] = l * (1 - t) + r * t; out[n - 1 - i] = r * (1 - t) + l * t
    return out

def save(px, name, q=86):
    H, W, _ = px.shape
    s = np.where(px <= .0031308, px * 12.92, 1.055 * np.power(np.clip(px, 0, None), 1 / 2.4) - .055)
    rgba = np.concatenate([np.clip(s, 0, 1), np.ones((H, W, 1), np.float32)], 2)[::-1].ravel()
    im = bpy.data.images.new(name, W, H, alpha=False, float_buffer=False); im.pixels.foreach_set(rgba.astype(np.float32))
    im.file_format = 'JPEG'; im.save(filepath=os.path.join(OUT, name + '.jpg'), quality=q)
    print('écrit', name, W, H)

# ---------------------------------------------------------------- façades
BW, BH = 3.6, 3.3
def facade(name, wall, shutter, res=640):
    sc = reset(); random.seed(hash(name) % 1000)
    WALL = lin(wall); STONE = np.minimum(WALL * 1.12 + .03, 1); FR = lin('#f1eee6')
    mw = mat('wall', WALL, bump=.12, bscale=60, var=.035, vscale=1.5)
    ms = mat('stone', STONE, bump=.08, bscale=25, var=.03, vscale=4)
    mreveal = mat('reveal', WALL * .9, bump=.1, bscale=60)
    mfr = mat('frame', FR, rough=.5)
    mgl = mat('glass', np.array([.05, .07, .09]), rough=.2, grad=(.7, 2.63, (.02, .03, .04), (.22, .3, .36)))
    x0, x1, z0, z1 = 1.8 - .505, 1.8 + .505, .70, 2.63
    # mur percé
    bm = bmesh.new(); xs = [-1, x0, x1, BW + 1]; zs = [-1, z0, z1, BH + 1]
    V = [[bm.verts.new((x, 0, z)) for z in zs] for x in xs]
    for i in range(3):
        for j in range(3):
            if i == 1 and j == 1: continue
            bm.faces.new((V[i][j], V[i + 1][j], V[i + 1][j + 1], V[i][j + 1]))
    me = bpy.data.meshes.new('w'); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new('w', me); sc.collection.objects.link(ob); me.materials.append(mw)
    for f in me.polygons: f.use_smooth = False
    D = .2
    boxo((x0 - .01, D / 2, (z0 + z1) / 2), (.02, D, z1 - z0), mreveal); boxo((x1 + .01, D / 2, (z0 + z1) / 2), (.02, D, z1 - z0), mreveal)
    boxo((1.8, D / 2, z1 + .01), (x1 - x0, D, .02), mreveal); boxo((1.8, D / 2, z0 - .01), (x1 - x0, D, .02), mreveal)
    # encadrement en pierre, clé, appui, bandeau d'étage
    e = .13
    boxo((x0 - e / 2, -.012, (z0 + z1) / 2 + e / 2), (e, .03, z1 - z0 + e), ms); boxo((x1 + e / 2, -.012, (z0 + z1) / 2 + e / 2), (e, .03, z1 - z0 + e), ms)
    boxo((1.8, -.012, z1 + e / 2), (x1 - x0 + 2 * e, .03, e), ms)
    boxo((1.8, -.03, z1 + .09), (.16, .06, .2), ms)
    boxo((1.8, -.05, z0 - .04), (x1 - x0 + .34, .11, .08), ms); boxo((1.8, -.02, z0 - .1), (x1 - x0 + .2, .05, .05), ms)
    boxo((BW / 2, -.02, .07), (BW + 2, .05, .14), mat('band', STONE * .93, bump=.08, bscale=25))
    boxo((BW / 2, -.01, .155), (BW + 2, .03, .03), mat('band2', STONE * .97))
    # fenêtre : vitre, dormant, deux vantaux à petits carreaux, rideaux
    boxo((1.8, .16, (z0 + z1) / 2), (x1 - x0, .01, z1 - z0), mgl)
    mc = mat('curtain', lin('#e9e4d8') * .8, bump=.3, bscale=8)
    for s in (-1, 1): boxo((1.8 + s * .36, .17, (z0 + z1) / 2 + .1), (.28, .01, z1 - z0 - .3), mc)
    t = .055
    for (cx, cz, sx, sz) in [(x0 + t / 2, (z0 + z1) / 2, t, z1 - z0), (x1 - t / 2, (z0 + z1) / 2, t, z1 - z0), (1.8, z1 - t / 2, x1 - x0, t), (1.8, z0 + t / 2, x1 - x0, t), (1.8, (z0 + z1) / 2, .07, z1 - z0)]:
        boxo((cx, .13, cz), (sx, .05, sz), mfr)
    for k in range(1, 4):
        boxo((1.8, .135, z0 + k * (z1 - z0) / 4), (x1 - x0, .03, .028), mfr)
    for s in (-1, 1): boxo((1.8 + s * .25, .135, (z0 + z1) / 2), (.022, .03, z1 - z0), mfr)
    boxo((1.8 + .06, .1, (z0 + z1) / 2), (.02, .02, .14), mat('handle', lin('#b08d57'), rough=.4))
    # volets à lames, ouverts contre le mur
    if shutter:
        SH = lin(shutter); msh = mat('shut', SH, rough=.7, var=.04, vscale=6); msl = mat('slat', SH * .92, rough=.7)
        for s in (-1, 1):
            cx = (x0 - e - .26) if s < 0 else (x1 + e + .26); w = .48
            for (fx, fz, fsx, fsz) in [(cx - w / 2 + .03, (z0 + z1) / 2, .06, z1 - z0), (cx + w / 2 - .03, (z0 + z1) / 2, .06, z1 - z0), (cx, z1 - .03, w, .06), (cx, z0 + .03, w, .06), (cx, (z0 + z1) / 2, w, .06)]:
                boxo((fx, -.06, fz), (fsx, .035, fsz), msh)
            z = z0 + .08
            while z < z1 - .08:
                boxo((cx, -.055, z), (w - .1, .012, .055), msl, rot=Matrix.Rotation(math.radians(35), 3, 'X'))
                z += .05
            boxo((cx - s * .2, -.09, z0 + .5), (.03, .03, .03), mat('hinge', lin('#2a2a2a'), rough=.5))
    camera(sc, BW / 2, BH / 2, BW, BH, res)
    sun(sc, 55, -25, 1.6)
    px = render(sc)
    H, W, _ = px.shape
    ref = np.median(px[int(H * .5):int(H * .6), 4:int(W * .06)].reshape(-1, 3), 0)   # mur nu, à gauche
    px = px * (WALL / ref)
    px = seamless(px, 10, 1)
    save(px, name)

# ---------------------------------------------------------------- toits (3 m le long du toit × 1,5 m de hauteur)
def roof(name, kind, color, res=512):
    sc = reset(); random.seed(7)
    C = lin(color); RW, RH = 3.0, 1.5
    # la vue est perpendiculaire au pan : x le long du toit, z vers le faîtage
    under = boxo((RW / 2, .3, RH / 2), (RW + 2, .02, RH + 2), mat('under', C * .35))
    cache = {}
    def tmat(k):
        if k not in cache: cache[k] = mat('t%.3f' % k, np.clip(C * k, 0, 1), rough=.6, bump=.06, bscale=30, var=.06, vscale=9)
        return cache[k]
    if kind == 'tile':   # tuiles canal : rangs de 0,375 m, 15 colonnes de 0,2 m
        cols, rows, cw, rh = 15, 4, RW / 15, RH / 4
        for r in range(-1, rows + 2):
            for c in range(-1, cols + 1):
                cm, rm = c % cols, r % rows
                k = .85 + .3 * ((cm * 73 + rm * 151) % 97) / 97
                for up in (False, True):   # tuile de courant (creux) puis de couvert (bombée), décalée d'une demi-colonne
                    x = (c + (.5 if up else 0)) * cw
                    bm = bmesh.new(); seg = 8
                    for i in range(seg + 1):
                        a_ = math.pi * i / seg
                        for j in (0, 1):
                            z = r * rh + j * (rh + .07) - .02
                            rr = cw * (.52 if up else .5) * (1 - .12 * j)
                            y = -math.sin(a_) * rr * (.95 if up else -.6) - (.07 if up else 0) - j * .07
                            bm.verts.new((x + math.cos(a_) * rr, y + .2, z))
                    bm.verts.ensure_lookup_table()
                    for i in range(seg):
                        q = [bm.verts[i * 2], bm.verts[(i + 1) * 2], bm.verts[(i + 1) * 2 + 1], bm.verts[i * 2 + 1]]
                        bm.faces.new(q)
                    pass
                    me = bpy.data.meshes.new('t'); bm.to_mesh(me); bm.free()
                    for f in me.polygons: f.use_smooth = True
                    ob = bpy.data.objects.new('t', me); sc.collection.objects.link(ob); me.materials.append(tmat(k * (1.0 if up else .7)))
    else:                # ardoises : 10 × 0,3 m, rangs de 0,25 m décalés, posées en recouvrement
        cols, rows, cw, rh = 10, 6, RW / 10, RH / 6
        for r in range(-1, rows + 2):
            for c in range(-1, cols + 2):
                cm, rm = c % cols, r % rows
                k = .82 + .36 * ((cm * 37 + rm * 91) % 89) / 89
                x = (c + (.5 if r % 2 else 0)) * cw
                tilt = Matrix.Rotation(math.radians(-6), 3, 'X')
                boxo((x, .05 - .0 * r, r * rh + rh * .7), (cw - .012, .012, rh * 1.6), tmat(k), rot=tilt)
    camera(sc, RW / 2, RH / 2, RW, RH, res)
    sun(sc, 50, -30, 1.4)
    px = render(sc)
    px = px * (C.mean() / max(px.reshape(-1, 3).mean(0).mean(), 1e-4))   # même luminosité moyenne que l'ancienne teinte
    px = seamless(seamless(px, 6, 1), 6, 0)
    save(px, name)

# ---------------------------------------------------------------- sols (vue de dessus, tuile carrée)
def pebbles(sc, size, n, rmin, rmax, cols, flat=.45, seed=1):
    random.seed(seed); ms = [mat('p%d' % i, lin(c), rough=.8, bump=.3, bscale=80) for i, c in enumerate(cols)]
    base = bmesh.new(); bmesh.ops.create_icosphere(base, subdivisions=1, radius=1)
    proto = bpy.data.meshes.new('peb'); base.to_mesh(proto); base.free()
    for i in range(n):
        r = rmin + (rmax - rmin) * random.random() ** 2.5; x, y = random.random() * size, random.random() * size
        for dx in (-size, 0, size):
            for dy in (-size, 0, size):
                xx, yy = x + dx, y + dy
                if -rmax < xx < size + rmax and -rmax < yy < size + rmax:
                    ob = bpy.data.objects.new('p', proto); sc.collection.objects.link(ob)
                    ob.location = (xx, yy, 0); ob.scale = (r * random.uniform(.8, 1.3), r * random.uniform(.8, 1.3), r * flat)
                    ob.rotation_euler = (0, 0, random.random() * 6.3); ob.active_material = ms[i % len(ms)]; ob.material_slots[0].link = 'OBJECT'; ob.material_slots[0].material = ms[i % len(ms)]
def ground(name, kind, color, size, res=1024):
    sc = reset(); C = lin(color)
    def plane(m, z=0):
        bpy.ops.mesh.primitive_plane_add(size=size * 3, location=(size / 2, size / 2, z)); bpy.context.object.data.materials.append(m)
    if kind == 'gravel':      # place d'armes : sable stabilisé et gravillons
        plane(mat('sand', C * .95, bump=.6, bscale=120, var=.08, vscale=2))
        pebbles(sc, size, 2600, .004, .02, ['#b9a27c', '#a38e6c', '#cbb590', '#8f8576', '#d8c9a8', '#9b8a6a', '#7d746a'], seed=3)
    elif kind == 'asphalt':   # enrobé : granulats clairs, quelques fissures
        plane(mat('asph', C * .9, bump=.5, bscale=200, var=.12, vscale=1.2))
        pebbles(sc, size, 3000, .002, .007, ['#7a7d80', '#5d6064', '#8d8f90', '#46494d'], flat=.3, seed=5)
    elif kind == 'yard':      # cour : enrobé clair usé
        plane(mat('yard', C * .95, bump=.5, bscale=180, var=.1, vscale=1.5))
        pebbles(sc, size, 2200, .002, .008, ['#9a958c', '#7e7a72', '#aaa59b', '#6b6862'], flat=.3, seed=6)
    elif kind == 'slabs':     # trottoir : dalles de 0,75 m
        plane(mat('joint', C * .55))
        n = 4; s = size / n
        for i in range(n):
            for j in range(n):
                k = .92 + .16 * ((i * 7 + j * 13) % 11) / 11
                boxo(((i + .5) * s, (j + .5) * s, .01), (s - .012, s - .012, .02), mat('s%.3f' % k, C * k, bump=.25, bscale=90, var=.05, vscale=3))
    camera(sc, size / 2, size / 2, size, size, res, top=True)
    sun(sc, 60, 30, 1.2)
    px = render(sc)
    H, W, _ = px.shape; rng = np.random.default_rng(4)
    def blur(a, k):   # flou circulaire (la texture se répète)
        for ax in (0, 1):
            a = sum(np.roll(a, d, ax) for d in range(-k, k + 1)) / (2 * k + 1)
        return a
    g1 = blur(rng.normal(0, 1, (H, W)), 1); g2 = blur(rng.normal(0, 1, (H, W)), 6); g2 /= g2.std()
    sig = {'asphalt': (.16, .06), 'yard': (.1, .07), 'slabs': (.05, .05), 'gravel': (.05, .05)}[kind]
    px *= (1 + sig[0] * g1 / g1.std() + sig[1] * g2)[..., None]
    if kind == 'asphalt':   # granulats clairs serrés et fissures continues
        m = rng.random((H, W)) < .035; px[m] *= rng.uniform(1.3, 1.9, m.sum())[:, None]
        for c in range(4):
            x, y, a_ = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0, 6.3)
            for st in range(int(rng.uniform(300, 900))):
                a_ += rng.normal(0, .12); x = (x + math.cos(a_) * .5) % W; y = (y + math.sin(a_) * .5) % H
                for dx, k in ((0, .55), (1, .8), (-1, .8)):
                    px[int(y), int(x + dx) % W] *= k ** .2
    if kind in ('slabs', 'yard'):   # taches
        for c in range(6):
            cx, cy, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(20, 70)
            yy, xx = np.ogrid[:H, :W]; d = np.hypot((xx - cx + W / 2) % W - W / 2, (yy - cy + H / 2) % H - H / 2)
            px *= (1 - .12 * np.clip(1 - d / r, 0, 1) ** 1.5)[..., None]
    px = px * (C.mean() / px.reshape(-1, 3).mean(0).mean()) * (C / C.mean()) ** .5 / (px.reshape(-1, 3).mean(0) / px.reshape(-1, 3).mean()) ** .5
    px = seamless(seamless(px, 24, 1), 24, 0)
    save(px, name)

JOBS = {
  'fa-A': lambda: facade('fa-A', '#e8e0cc', '#8d9aa3'), 'fa-Ap': lambda: facade('fa-Ap', '#efe8d6', None),
  'fa-B': lambda: facade('fa-B', '#e3cc9c', '#6b7a5a'), 'fa-C': lambda: facade('fa-C', '#ead6ae', '#7b5a3c'),
  'fa-D': lambda: facade('fa-D', '#dcc5a0', '#8a4a35'), 'fa-E': lambda: facade('fa-E', '#d8d1c3', None),
  'fa-n0': lambda: facade('fa-n0', '#d9cbb2', '#6b7a8a', 384), 'fa-n1': lambda: facade('fa-n1', '#cdb497', None, 384),
  'fa-n2': lambda: facade('fa-n2', '#e3dccd', '#8a5a3c', 384), 'fa-n3': lambda: facade('fa-n3', '#bfb3a3', None, 384),
  'rf-slate': lambda: roof('rf-slate', 'slate', '#5f6670'), 'rf-slate2': lambda: roof('rf-slate2', 'slate', '#4a4f57'),
  'rf-brown': lambda: roof('rf-brown', 'tile', '#8a4a35'), 'rf-orange': lambda: roof('rf-orange', 'tile', '#c47442'), 'rf-red': lambda: roof('rf-red', 'tile', '#9b4a37'),
  'gr-sand': lambda: ground('gr-sand', 'gravel', '#b9a27c', 3), 'gr-asphalt': lambda: ground('gr-asphalt', 'asphalt', '#55585c', 4),
  'gr-yard': lambda: ground('gr-yard', 'yard', '#8b8780', 4), 'gr-walk': lambda: ground('gr-walk', 'slabs', '#b7b1a6', 3),
}
for k, f in JOBS.items():
    if not ONLY or k in ONLY: f()
print('ok')
