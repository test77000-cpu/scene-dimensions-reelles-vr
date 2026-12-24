"""Manifestants de la place, fabriqués avec MPFB (MakeHuman pour Blender) — remplace people.py.

blender --background --python mpfb_people.py -- people.glb [rendu.png]   (ou le module Python bpy)

Sortie (mêmes noms de nœuds que l'ancienne version, la page n'a presque rien à changer) :
  P0…P11_body (+ P_sign)  manifestants immobiles posés (pancartes, drapeau, mégaphone, poing levé, mains sur les hanches…)
  BANNER_body / BANNER_cloth  les deux porteurs de la banderole et la toile
  K0…K5, W0…W3, A10…A13 _body  personnages animés, liés au squelette commun RIG (13 animations en pistes NLA)
  people_atlas.webp  atlas commun (couleur × occlusion ambiante, transparence des cheveux et des cils) — chargé à part par la page
"""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpfb_lib import *
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'clips.py')).read())   # STAND, CLIPS, ARM

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['people.glb']
OUT = os.path.abspath(args[0]); RENDER = args[1] if len(args) > 1 else None
ATLAS = os.path.join(os.path.dirname(OUT), 'people_atlas.webp')
ATLAS_SIZE = int(os.environ.get('ATLAS', 2048))
clear_scene()
random.seed(4242)
if not sc.world: sc.world = bpy.data.worlds.new('W')

# ---------- garde-robe (pack système MakeHuman, CC0) ----------
MALE_CLOTHES = ['male_casualsuit01', 'male_casualsuit02', 'male_casualsuit03', 'male_casualsuit04', 'male_casualsuit05', 'male_casualsuit06']
FEMALE_CLOTHES = ['female_casualsuit01', 'female_casualsuit02', 'female_sportsuit01', 'female_elegantsuit01', 'male_casualsuit05']
SHOES = ['shoes01', 'shoes02', 'shoes03', 'shoes04', 'shoes05', 'shoes06']
MALE_HAIR = ['short01', 'short02', 'short03', 'short04']
FEMALE_HAIR = ['bob01', 'bob02', 'long01', 'ponytail01', 'braid01']
CAP = 'jujube_newsboy_cap'
AGES = [('young', .5), ('young', .55), ('middleage', .69), ('middleage', .72), ('old', .87)]
RACES = [('caucasian', {'caucasian': .9, 'african': .05, 'asian': .05}), ('caucasian', {'caucasian': .85, 'african': .1, 'asian': .05}),
         ('caucasian', {'caucasian': .9, 'african': .05, 'asian': .05}), ('african', {'caucasian': .1, 'african': .85, 'asian': .05}),
         ('asian', {'caucasian': .1, 'african': .05, 'asian': .85}), ('caucasian', {'caucasian': .7, 'african': .25, 'asian': .05})]

def spec(female=None, animated=False, dark=False):
    female = (random.random() < .42) if female is None else female
    age_name, age = random.choice(AGES[:4] if animated else AGES)
    race, rmix = random.choice(RACES)
    g = 'female' if female else 'male'
    skin = '%s_%s_%s' % (age_name, race, g)
    if skin == 'young_caucasian_female' and random.random() < .5: skin = 'young_caucasian_female2'
    if skin == 'young_caucasian_male' and random.random() < .5: skin = 'young_caucasian_male2'
    macro = {'gender': (random.uniform(0, .1) if female else random.uniform(.9, 1)) if not animated else 1., 'age': age if not animated else .5,
             'muscle': random.uniform(.4, .65), 'weight': random.uniform(.4, .68) if not animated else random.uniform(.45, .6),
             'height': random.uniform(.35, .65) if not animated else .5, 'race': rmix}
    hair = random.choice(FEMALE_HAIR if female else (MALE_HAIR + (['afro01'] if race == 'african' else [])))
    clothes = [random.choice(FEMALE_CLOTHES if female else MALE_CLOTHES), random.choice(SHOES)]
    if dark: clothes = [random.choice(['male_casualsuit05', 'male_casualsuit01', 'male_casualsuit02']), 'shoes03']
    hat = CAP if (not female and random.random() < .2) else None
    import colorsys
    t = colorsys.hsv_to_rgb(random.random(), random.uniform(0, .35), random.uniform(.78, 1.08))
    return dict(female=female, macro=macro, skin=skin, hair=hair, clothes=clothes, hat=hat, tint=t, dark=dark,
                vest=random.random() < .2 and not dark, brows='eyebrow%03d' % random.randint(1, 12), lashes='eyelashes0%d' % random.randint(1, 4))

def colorsys_rgb():
    import colorsys; return colorsys.hsv_to_rgb(random.random(), random.uniform(.2, .6), random.uniform(.35, .8))

def build(S, grip=1.):
    """humain MPFB habillé, pose de repos normalisée ; renvoie le corps, le squelette MPFB et les pièces"""
    clothes = S['clothes'] + ([S['hat']] if S['hat'] else [])
    h, rig, parts = make_human(S['macro'], S['skin'], S['hair'], clothes, S['brows'], S['lashes'])
    for o in parts:
        if any(c in o.name for c in S['clothes'] if c.startswith(('male_', 'female_'))):
            tint(o, (.26, .26, .28) if S['dark'] else S['tint'])
        elif CAP in o.name: tint(o, colorsys_rgb())
    normalize_rest(rig, [h] + parts, grip)
    return h, rig, parts

def bone_pt(rig, n, tail=False):
    pb = rig.pose.bones[n]; return (pb.tail if tail else pb.head).copy()

def ik(S, W, hint, a, b):
    S, W, hint = Vector(S), Vector(W), Vector(hint)
    d = W - S; L = min(d.length, a + b - 1e-3); dn = d.normalized()
    x = (a * a - b * b + L * L) / (2 * L); h = math.sqrt(max(a * a - x * x, 0))
    perp = (hint - dn * hint.dot(dn)).normalized()
    return S + dn * x + perp * h, S + dn * L

def pose_arms(rig, pose):
    """bras placés comme dans l'ancienne version (cibles des poignets, direction des coudes), adaptés à la taille du personnage"""
    hands = {}
    for s in (1, -1):
        k = 'l' if s > 0 else 'r'
        Sx = bone_pt(rig, 'upperarm_' + k); a = (bone_pt(rig, 'lowerarm_' + k) - Sx).length; b = (bone_pt(rig, 'hand_' + k) - bone_pt(rig, 'lowerarm_' + k)).length
        W, hint, hdir = ARM[pose](s)
        W2 = Sx + (Vector(W) - Vector((s * .19, 0, 1.41))) * ((a + b) / .55)
        E, Wr = ik(Sx, W2, hint, a, b)
        aim(rig, 'upperarm_' + k, E - Sx); aim(rig, 'lowerarm_' + k, Wr - E)
        aim(rig, 'hand_' + k, Vector(hdir) if hdir else (Wr - E))
        hands[s] = ((bone_pt(rig, 'hand_' + k) + bone_pt(rig, 'middle_01_' + k)) / 2 + (bone_pt(rig, 'middle_01_' + k) - bone_pt(rig, 'hand_' + k)) * .25, bone_pt(rig, 'hand_' + k))
    return hands

def vest(h, parts, rig, name):
    top = next((o for o in parts if 'male_' in o.name and 'suit' in o.name), None)
    if not top: return None
    z0 = bone_pt(rig, 'spine_01').z + .02; z1 = bone_pt(rig, 'neck_01').z - .07
    return shell(top, name, lin('#d9ec1f'), ['spine_01', 'spine_02', 'spine_03', 'pelvis', 'clavicle_l', 'clavicle_r'], z0, z1, .014,
                 stripes=(z0 + .1, z0 + .28))

# ---------- pancartes (atlas des slogans dessiné dans la page) ----------
SLOGANS = 4
def quad_mesh(name, quads, uvs, matname):
    me = bpy.data.meshes.new(name); V, F = [], []
    for q in quads: F.append(tuple(range(len(V), len(V) + 4))); V += [tuple(p) for p in q]
    me.from_pydata(V, [], F); uv = me.uv_layers.new(name='UVMap')
    for p, us in zip(me.polygons, uvs):
        for li, u in zip(p.loop_indices, us): uv.data[li].uv = u
    m = bpy.data.materials.get(matname) or bpy.data.materials.new(matname); me.materials.append(m)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o

def protester(idx, pose):
    S = spec()
    h, rig, parts = build(S)
    hands = pose_arms(rig, pose)
    # jambes : appui légèrement décalé, genou souple
    st = random.uniform(0, .05)
    for s, k in ((1, 'l'), (-1, 'r')): aim(rig, 'thigh_' + k, (s * (.02 + st), -.02, -1))
    extra = []
    if S['vest']: extra.append(vest(h, parts, rig, 'P%dv' % idx))
    meshes = [h] + parts + [e for e in extra if e]
    for e in extra:
        if e: md = e.modifiers.new('Armature', 'ARMATURE'); md.object = rig
    bake_pose(rig, meshes)
    for o in meshes: clean_parent(o)
    name = 'P%d' % idx; props, signs = [], []
    cell = idx % SLOGANS
    cu, cv = (cell % 2) * .5, 1 - (cell // 2) * .25
    cell_uv = ((cu, cv - .25), (cu + .5, cv - .25), (cu + .5, cv), (cu, cv))
    back_uv = ((.02, .02), (.98, .02), (.98, .4), (.02, .4))
    def board(cx, cy, z0, w, hh):
        x0, x1, y = cx - w / 2, cx + w / 2, cy
        front = ((x0, y, z0), (x1, y, z0), (x1, y, z0 + hh), (x0, y, z0 + hh))
        back = ((x1, y + .012, z0), (x0, y + .012, z0), (x0, y + .012, z0 + hh), (x1, y + .012, z0 + hh))
        return quad_mesh(name + '_s', [front, back], [cell_uv, back_uv], 'sign')
    H1 = hands[1][0]; H2 = hands[-1][0]
    if random.random() < .22 and pose != 'board':
        props.append(box(name + 'bp', (0, .17, bone_pt(rig, 'spine_02').z + .06), (.27, .13, .36), lin(random.choice(['#2a2a2e', '#3d5a3a', '#7a2a2a', '#2c4c7c'])), .035))
    if pose == 'sign':
        props.append(cyl(name + 'pl', (H1.x, H1.y + .005, H2.z - .25), (H1.x, H1.y + .005, H1.z + .62), .016, .016, lin('#b08a5a'), 8))
        signs.append(board(H1.x, H1.y - .02, H1.z + .44, .72, .5))
    elif pose == 'board':
        signs.append(board((H1.x + H2.x) / 2, min(H1.y, H2.y) - .04, min(H1.z, H2.z) - .3, .62, .44))
    elif pose == 'mega':
        props.append(cyl(name + 'mg', (H1.x - .01, H1.y + .02, H1.z + .03), (H1.x - .02, H1.y - .2, H1.z + .04), .035, .085, lin('#e8e8e4'), 14))
        props.append(cyl(name + 'mr', (H1.x - .02, H1.y - .19, H1.z + .04), (H1.x - .02, H1.y - .21, H1.z + .04), .087, .087, lin('#c0262c'), 14))
    elif pose == 'fist' and random.random() < .5:   # drapeau
        props.append(cyl(name + 'fp', (H1.x, H1.y, H1.z - .3), (H1.x, H1.y, H1.z + .9), .014, .014, lin('#d0d0d0'), 8))
        fc = lin(random.choice(['#c0262c', '#1f4fa0', '#2f8a3a', '#e8c21a']))
        bm = bmesh.new()
        for i in range(9):
            for j in range(5): bm.verts.new((H1.x + .07 * i, H1.y + math.sin(i * .8) * .045, H1.z + .4 + .12 * j))
        bm.verts.ensure_lookup_table()
        for i in range(8):
            for j in range(4): bm.faces.new([bm.verts[i * 5 + j], bm.verts[(i + 1) * 5 + j], bm.verts[(i + 1) * 5 + j + 1], bm.verts[i * 5 + j + 1]])
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.004)
        props.append(prop_obj(bm, name + 'fl', fc, False))
    hi = join(meshes + props, name + '_hi')
    for g in list(hi.vertex_groups): hi.vertex_groups.remove(g)
    sg = join(signs, name + '_sign') if signs else None
    bpy.data.objects.remove(rig, do_unlink=True)
    return hi, sg

def banner_pair():
    his = []; hands_x = []
    for k, sx in enumerate((-1.85, 1.85)):
        S = spec(female=False); S['vest'] = k == 1
        h, rig, parts = build(S)
        hands = pose_arms(rig, 'banner')
        extra = [vest(h, parts, rig, 'BNv%d' % k)] if S['vest'] else []
        for e in extra:
            if e: md = e.modifiers.new('Armature', 'ARMATURE'); md.object = rig
        meshes = [h] + parts + [e for e in extra if e]
        bake_pose(rig, meshes)
        for o in meshes: clean_parent(o)
        H = hands[1][0]; Hl = hands[-1][0]
        pole = cyl('BNp%d' % k, (H.x, H.y + .005, .62), (H.x, H.y + .005, 1.62), .018, .018, lin('#b08a5a'), 8)
        o = join(meshes + [pole], 'BN%d' % k)
        for g in list(o.vertex_groups): o.vertex_groups.remove(g)
        o.location.x = sx; activate(o); bpy.ops.object.transform_apply(location=True)
        hands_x.append(H.x + sx); his.append(o); bpy.data.objects.remove(rig, do_unlink=True)
    x0, x1 = hands_x; y = -.29
    cloth = quad_mesh('BANNER_cloth', [((x0, y, .78), (x1, y, .78), (x1, y, 1.45), (x0, y, 1.45)),
                                       ((x1, y + .01, .78), (x0, y + .01, .78), (x0, y + .01, 1.45), (x1, y + .01, 1.45))],
                      [((0, 0), (1, 0), (1, 1), (0, 1)), ((0, 0), (1, 0), (1, 1), (0, 1))], 'banner')
    return join(his, 'BANNER_hi'), cloth

TOOL_D = Vector((0, -.5, -.87))
def actor(name, S, tool=None, scarf=False):
    h, rig, parts = build(S)
    meshes = [h] + parts
    if S['vest']:
        v = vest(h, parts, rig, name + 'v'); md = v.modifiers.new('Armature', 'ARMATURE'); md.object = rig; meshes.append(v)
    for o in meshes: remap_weights(o)
    hd, ht = bone_pt(rig, 'head'), bone_pt(rig, 'head', True)
    if scarf:   # foulard remonté sur le nez
        f = sphere(name + 'fz', (0, hd.y - .072, hd.z + .025), (.078, .068, .062), lin('#1b1b1d'), 16, 10); rigid(f, 'head'); meshes.append(f)
    if tool:
        Hr = (bone_pt(rig, 'hand_r') + bone_pt(rig, 'middle_01_r')) / 2
        if tool == 'bar':
            t = cyl(name + 'tb', Hr - TOOL_D * .15, Hr + TOOL_D * .85, .017, .017, lin('#6d7075'), 8); rigid(t, 'hand_R'); meshes.append(t)
        else:
            t = cyl(name + 'th', Hr - TOOL_D * .12, Hr + TOOL_D * .78, .02, .02, lin('#9b7a52'), 8); rigid(t, 'hand_R'); meshes.append(t)
            tip, pp = Hr + TOOL_D * .76, Vector((0, .87, -.5))
            t2 = cyl(name + 'tp', tip - pp * .3, tip + pp * .26, .006, .028, lin('#4a4d52'), 8); rigid(t2, 'hand_R'); meshes.append(t2)
    for o in meshes:
        for md in list(o.modifiers): o.modifiers.remove(md)
        clean_parent(o)
    hi = join(meshes, name + '_hi')
    return hi, rig

# ---------- construction ----------
POSES = ['sign', 'down', 'fist', 'board', 'hips', 'mega', 'sign', 'down', 'fist', 'board', 'sign', 'down']
statics = [protester(i, p) for i, p in enumerate(POSES)]
bn_hi, bn_cloth = banner_pair()
ACT = []
for i in range(6): ACT.append(('K%d' % i, spec(False, True), None, False))
for i, tl in enumerate(['bar', 'bar', 'pick', 'pick']): ACT.append(('W%d' % i, spec(False, True, True), tl, True))
for i in range(4): ACT.append(('A%d' % (10 + i), spec(False, True, True), None, True))
actors = []; RIG_SRC = None
for n, S, tl, sf in ACT:
    hi, rig = actor(n, S, tl, sf)
    if RIG_SRC is None: RIG_SRC = rig
    else: bpy.data.objects.remove(rig, do_unlink=True)
    actors.append((n, hi))

# ---------- versions allégées, atlas ----------
pairs = []
for i, (hi, sg) in enumerate(statics): pairs.append(([hi], lowpoly(hi, 'P%d_body' % i, 3000)))
pairs.append(([bn_hi], lowpoly(bn_hi, 'BANNER_body', 6400)))
for n, hi in actors: pairs.append(([hi], lowpoly(hi, n + '_body', 4800)))
los = [lo for _, lo in pairs]
for his, lo in pairs:
    for h in his: h.hide_render = True
mat, rects = build_atlas(los, ATLAS, ATLAS_SIZE)
print('atlas', len(rects), 'textures')
vertex_colors(los)
for lo in los: lo.data.materials.clear(); lo.data.materials.append(mat)

# ---------- squelette commun et animations ----------
RIG_BONES = scene_bones(RIG_SRC)
bpy.data.objects.remove(RIG_SRC, do_unlink=True)
arm = bpy.data.armatures.new('RIG'); rigo = bpy.data.objects.new('RIG', arm); sc.collection.objects.link(rigo)
activate(rigo); bpy.ops.object.mode_set(mode='EDIT'); eb = {}
for n, hd, tl, par in RIG_BONES:
    b = arm.edit_bones.new(n); b.head = hd; b.tail = tl; b.roll = 0
    if par: b.parent = eb[par]
    eb[n] = b
bpy.ops.object.mode_set(mode='OBJECT')
R = math.radians
sc.render.fps = 30
rigo.animation_data_create()
for pb in rigo.pose.bones: pb.rotation_mode = 'QUATERNION'
names = [n for n, *_ in RIG_BONES]
for cname, (length, keys, *once) in CLIPS.items():
    act = bpy.data.actions.new(cname); rigo.animation_data.action = act
    prev = {}
    for t, k in (keys if once else keys + [(length, keys[0][1])]):
        pose = dict(STAND); pose.update(k)
        for n in names:
            D = Euler([R(a) for a in pose.get(n, (0, 0, 0))], 'XYZ').to_quaternion()
            Rb = arm.bones[n].matrix_local.to_quaternion()
            q = Rb.inverted() @ D @ Rb
            if n in prev and prev[n].dot(q) < 0: q.negate()
            prev[n] = q
            pb = rigo.pose.bones[n]; pb.rotation_quaternion = q
            pb.keyframe_insert('rotation_quaternion', frame=1 + round(t * 30))
    tr = rigo.animation_data.nla_tracks.new(); tr.name = cname
    tr.strips.new(cname, 1, act)
    rigo.animation_data.action = None
los_act = [lo for _, lo in pairs if lo.name[0] in 'KWA']
for lo in los_act:
    lo.parent = rigo; md = lo.modifiers.new('Armature', 'ARMATURE'); md.object = rigo
for _, lo in pairs:
    if lo.name[0] not in 'KWA':
        for g in list(lo.vertex_groups): lo.vertex_groups.remove(g)
tris = sum(sum(len(p.vertices) - 2 for p in lo.data.polygons) for _, lo in pairs)
print('triangles', tris)

# ---------- export ----------
for his, lo in pairs:
    for h in his: bpy.data.objects.remove(h, do_unlink=True)
deselect()
for _, lo in pairs: lo.select_set(True)
for _, sg in statics:
    if sg: sg.select_set(True)
bn_cloth.select_set(True); rigo.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_image_format='NONE', export_vertex_color='ACTIVE',
                          export_normals=True, export_texcoords=True, export_materials='EXPORT', export_yup=True, export_apply=False,
                          export_animations=True, export_animation_mode='NLA_TRACKS', export_skins=True, export_anim_slide_to_zero=True, export_force_sampling=True)
print('ok', OUT, ATLAS)

if RENDER:   # rendu de contrôle : tout le monde en ligne
    for i, (_, lo) in enumerate(pairs):
        lo.location.x = (i - len(pairs) / 2) * .9 if lo.parent is None else 0
    for i, lo in enumerate(los_act): pass
    rigo.location.x = 7
    from math import radians
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam)
    cam.location = (0, -14, 1.3); cam.rotation_euler = (radians(88), 0, 0); cam.data.lens = 45; sc.camera = cam
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3; sun.rotation_euler = (radians(50), 0, radians(20)); sc.collection.objects.link(sun)
    sc.cycles.samples = 24; sc.render.resolution_x, sc.render.resolution_y = 2000, 700
    sc.render.filepath = RENDER; bpy.ops.render.render(write_still=True)
