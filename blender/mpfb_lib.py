"""Outils communs pour fabriquer des personnages avec l'extension MPFB (MakeHuman pour Blender) et les préparer pour le web.

Chaîne : humain MPFB (morphologie, peau, yeux, sourcils, cils, cheveux, vêtements, squelette « game_engine »)
→ pose de repos ramenée à celle des animations de la scène (bras le long du corps, doigts repliés)
→ poids des os regroupés sur le squelette simplifié de la scène (hips, spine, neck, head, upper_arm, forearm, hand, thigh, shin, foot)
→ version allégée (décimation) dépliée dans un atlas commun ; couleur, transparence et occlusion ambiante cuites depuis le modèle détaillé.

Prérequis : MPFB installé comme extension « user_default » et le pack « makehuman_system_assets » (CC0) dans son dossier de données.
"""
import bpy, bmesh, math, random, importlib, addon_utils, os
from mathutils import Vector, Matrix, Quaternion, Euler

addon_utils.enable('bl_ext.user_default.mpfb', default_set=True)
_M = lambda m, k: getattr(importlib.import_module('bl_ext.user_default.mpfb.' + m), k)
HS = _M('services.humanservice', 'HumanService')
AS = _M('services.assetservice', 'AssetService')
TS = _M('services.targetservice', 'TargetService')
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)

def clear_scene():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)

def deselect():
    for o in bpy.context.selected_objects: o.select_set(False)

def activate(o):
    deselect(); bpy.context.view_layer.objects.active = o; o.select_set(True)

def find(name, sub):
    p = AS.find_asset_absolute_path(name, asset_subdir=sub)
    if not p: raise RuntimeError('ressource MakeHuman absente : ' + sub + '/' + name)
    return p

# ---------- humain MPFB ----------
def make_human(macro, skin, hair=None, clothes=(), brows='eyebrow001', lashes='eyelashes01'):
    m = TS.get_default_macro_info_dict()
    m.update(macro)
    h = HS.create_human(macro_detail_dict=m)
    HS.add_builtin_rig(h, 'game_engine', import_weights=True)
    HS.set_character_skin(find(skin + '.mhmat', 'skins'), h, skin_type='MAKESKIN')
    rig = next(md.object for md in h.modifiers if md.type == 'ARMATURE')
    parts = []
    lst = [('eyes', 'low-poly', 'Eyes'), ('eyebrows', brows, 'Eyebrows'), ('eyelashes', lashes, 'Eyelashes')]
    if hair: lst.append(('hair', hair, 'Hair'))
    lst += [('clothes', c, 'Clothes') for c in clothes]
    for sub, f, t in lst:
        parts.append(HS.add_mhclo_asset(find(f + '.mhclo', sub), h, asset_type=t, subdiv_levels=0))
    # cibles de morphologie figées, transformations appliquées
    for o in [h] + parts:
        if o.data.shape_keys:
            activate(o); bpy.ops.object.shape_key_remove(all=True, apply_mix=True)
    return h, rig, parts

def tint(ob, rgb):
    """mémorise une teinte (multiplicateur RVB) pour les couleurs de sommets : variété des vêtements"""
    for m in ob.data.materials:
        if m: m['tint'] = tuple(rgb)

def _update(): bpy.context.view_layer.update()

def aim(rig, bname, d):
    """tourne l'os (en pose) pour qu'il pointe dans la direction d (repère de l'armature)"""
    pb = rig.pose.bones[bname]; _update()
    hd = pb.head.copy(); cur = (pb.tail - pb.head).normalized()
    q = cur.rotation_difference(Vector(d).normalized())
    pb.matrix = Matrix.Translation(hd) @ q.to_matrix().to_4x4() @ Matrix.Translation(-hd) @ pb.matrix
    _update()

def rot_world(rig, bname, axis, ang):
    pb = rig.pose.bones[bname]; _update(); hd = pb.head.copy()
    q = Quaternion(Vector(axis), ang)
    pb.matrix = Matrix.Translation(hd) @ q.to_matrix().to_4x4() @ Matrix.Translation(-hd) @ pb.matrix
    _update()

FINGERS = ['index', 'middle', 'ring', 'pinky']
def curl_fingers(rig, amount=1.):
    """doigts repliés (main qui tient / poing) : rotation autour de l'axe transversal de la main"""
    for s in 'lr':
        for f in FINGERS:
            for k, a in (('01', 55), ('02', 70), ('03', 45)):
                n = '%s_%s_%s' % (f, k, s); pb = rig.pose.bones[n]; _update()
                ax = (rig.pose.bones['hand_' + s].x_axis).normalized()   # axe des articulations des doigts
                rot_world(rig, n, ax, math.radians(a * amount))
        for k, a in (('02', 25), ('03', 25)):
            n = 'thumb_%s_%s' % (k, s); ax = rig.pose.bones[n].x_axis.normalized(); rot_world(rig, n, ax, math.radians(a * amount))

def bake_pose(rig, meshes):
    """applique la pose courante aux maillages (modificateurs appliqués : armature et masques), sans changer le squelette"""
    for o in meshes:
        activate(o)
        for md in list(o.modifiers):
            try: bpy.ops.object.modifier_apply(modifier=md.name)
            except RuntimeError as e: print('modifier', o.name, md.name, e); o.modifiers.remove(md)

def apply_rest(rig, meshes):
    """la pose courante devient la pose de repos (maillages compris)"""
    bake_pose(rig, meshes)
    activate(rig); bpy.ops.object.mode_set(mode='POSE'); bpy.ops.pose.select_all(action='SELECT')
    bpy.ops.pose.armature_apply(selected=False); bpy.ops.object.mode_set(mode='OBJECT')
    for o in meshes:
        md = o.modifiers.new('Armature', 'ARMATURE'); md.object = rig

def normalize_rest(rig, meshes, grip=1.):
    """bras le long du corps (≈ 16° d'écart, coude à peine plié), jambes presque serrées, doigts repliés"""
    for s, sx in (('l', 1), ('r', -1)):
        aim(rig, 'upperarm_' + s, (sx * .27, .04, -.96))
        aim(rig, 'lowerarm_' + s, (sx * .2, -.16, -.96))
        aim(rig, 'hand_' + s, (sx * .12, -.12, -.98))
        aim(rig, 'thigh_' + s, (sx * .02, -.03, -1))
        aim(rig, 'calf_' + s, (sx * .01, .03, -1))
    if grip: curl_fingers(rig, grip)
    apply_rest(rig, meshes)

# ---------- os de la scène ----------
MAP = {'Root': 'hips', 'pelvis': 'hips', 'spine_01': 'spine', 'spine_02': 'spine', 'spine_03': 'spine', 'neck_01': 'neck', 'head': 'head'}
for s, S in (('l', 'L'), ('r', 'R')):
    MAP.update({'clavicle_' + s: 'spine', 'upperarm_' + s: 'upper_arm_' + S, 'lowerarm_' + s: 'forearm_' + S, 'hand_' + s: 'hand_' + S,
                'thigh_' + s: 'thigh_' + S, 'calf_' + s: 'shin_' + S, 'foot_' + s: 'foot_' + S, 'ball_' + s: 'foot_' + S})
    for f in FINGERS + ['thumb']:
        for k in ('01', '02', '03'): MAP['%s_%s_%s' % (f, k, s)] = 'hand_' + S

def scene_bones(rig):
    """os simplifiés (nom, tête, queue, parent) pris sur le squelette MPFB au repos"""
    B = rig.data.bones; P = lambda n: B[n].head_local.copy(); T = lambda n: B[n].tail_local.copy()
    out = [('hips', P('pelvis'), P('spine_01'), None), ('spine', P('spine_01'), P('neck_01'), 'hips'),
           ('neck', P('neck_01'), P('head'), 'spine'), ('head', P('head'), T('head'), 'neck')]
    for s, S in (('l', 'L'), ('r', 'R')):
        out += [('upper_arm_' + S, P('upperarm_' + s), P('lowerarm_' + s), 'spine'), ('forearm_' + S, P('lowerarm_' + s), P('hand_' + s), 'upper_arm_' + S),
                ('hand_' + S, P('hand_' + s), P('middle_01_' + s), 'forearm_' + S),
                ('thigh_' + S, P('thigh_' + s), P('calf_' + s), 'hips'), ('shin_' + S, P('calf_' + s), P('foot_' + s), 'thigh_' + S),
                ('foot_' + S, P('foot_' + s), T('ball_' + s), 'shin_' + S)]
    return out

def remap_weights(o):
    """poids MPFB → os de la scène ; les autres groupes (zones du corps, aides) sont retirés"""
    me = o.data; gi = {g.index: g.name for g in o.vertex_groups}
    acc = [dict() for _ in me.vertices]
    for v in me.vertices:
        for g in v.groups:
            n = MAP.get(gi.get(g.group))
            if n and g.weight > 0: acc[v.index][n] = acc[v.index].get(n, 0) + g.weight
    for g in list(o.vertex_groups): o.vertex_groups.remove(g)
    G = {}
    for i, d in enumerate(acc):
        s = sum(d.values())
        if not s: d = {'spine': 1}; s = 1
        for n, w in d.items():
            if n not in G: G[n] = o.vertex_groups.new(name=n)
            G[n].add([i], w / s, 'REPLACE')

def join(objs, name):
    objs = [o for o in objs if o]
    activate(objs[0])
    for o in objs[1:]: o.select_set(True)
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name
    return o

def clean_parent(o):
    """détache l'objet de son parent en gardant sa place ; transformations appliquées"""
    mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    activate(o); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# ---------- accessoires (couleur par sommet, cuite dans l'atlas) ----------
PROP_MAT = None
def prop_mat():
    global PROP_MAT
    if PROP_MAT:
        try: PROP_MAT.name; return PROP_MAT
        except ReferenceError: pass
    m = bpy.data.materials.new('prop'); m.use_nodes = True; m.use_fake_user = True; nt = m.node_tree
    a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'Col'
    nt.links.new(a.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    PROP_MAT = m; return m

def prop_obj(bm, name, col, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    a = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    for d in a.data: d.color = col
    for p in me.polygons: p.use_smooth = smooth
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(prop_mat())
    return o

def cyl(name, p0, p1, r0, r1, col, seg=10):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=d.length)
    M = Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return prop_obj(bm, name, col)

def box(name, c, s, col, bevel=.01):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=s, verts=bm.verts)
    if bevel: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect='EDGES')
    bmesh.ops.translate(bm, vec=Vector(c), verts=bm.verts)
    return prop_obj(bm, name, col)

def sphere(name, c, s, col, seg=12, rings=8):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1)
    bmesh.ops.scale(bm, vec=s, verts=bm.verts); bmesh.ops.translate(bm, vec=Vector(c), verts=bm.verts)
    return prop_obj(bm, name, col)

def rigid(o, bone):
    g = o.vertex_groups.new(name=bone); g.add(range(len(o.data.vertices)), 1., 'REPLACE')

def shell(src, name, col, groups, zmin, zmax, off=.012, stripes=()):
    """gilet : copie des faces du torse d'un vêtement, décollée vers l'extérieur, bandes réfléchissantes"""
    bm = bmesh.new(); bm.from_mesh(src.data); dl = bm.verts.layers.deform.verify()
    gi = {g.name: g.index for g in src.vertex_groups}; ids = [gi[g] for g in groups if g in gi]
    bm.normal_update()
    keep = set()
    for f in bm.faces:
        ok = all(sum(v[dl].get(i, 0) for i in ids) > .6 and zmin < v.co.z < zmax for v in f.verts)
        if ok: keep.add(f)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context='FACES')
    for v in bm.verts: v.co += v.normal * off
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    a = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    for p in me.polygons:
        z = p.center.z; c = col
        if any(abs(z - zz) < .022 for zz in stripes): c = lin('#c9d3d6')
        for li in p.loop_indices: a.data[li].color = c
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(prop_mat())
    for g in src.vertex_groups: o.vertex_groups.new(name=g.name)
    # poids recopiés (mêmes sommets à l'ordre près : on reprend ceux du sommet source le plus proche)
    from mathutils.kdtree import KDTree
    kd = KDTree(len(src.data.vertices))
    for v in src.data.vertices: kd.insert(v.co, v.index)
    kd.balance()
    for v in me.vertices:
        _, i, _ = kd.find(v.co)
        for g in src.data.vertices[i].groups:
            o.vertex_groups[src.vertex_groups[g.group].name].add([v.index], g.weight, 'REPLACE')
    return o

# ---------- version allégée et atlas ----------
def lowpoly(hi, name, tris):
    """copie décimée ; garde les dépliages et matériaux d'origine (remplacés ensuite par l'atlas)"""
    lo = hi.copy(); lo.data = hi.data.copy(); lo.name = name; lo.data.name = name; sc.collection.objects.link(lo)
    for md in list(lo.modifiers): lo.modifiers.remove(md)
    cur = sum(len(p.vertices) - 2 for p in lo.data.polygons)
    if cur > tris:
        activate(lo); d = lo.modifiers.new('Dec', 'DECIMATE'); d.ratio = tris / cur; d.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier='Dec')
    for p in lo.data.polygons: p.use_smooth = True
    return lo

def _diffuse_image(m):
    if not m or not m.use_nodes: return None
    n = m.node_tree.nodes.get('diffuseTexture')
    if n and n.image: return bpy.path.abspath(n.image.filepath)
    return None

# taille des cases de l'atlas selon le type de texture (en pixels, atlas de 2048)
def _cat(path):
    p = path.lower()
    if '/skins/' in p: return 512
    if '/clothes/' in p: return 256 if any(k in p for k in ('shoes', 'cap', 'hat')) else 512
    if '/hair/' in p: return 256
    return 128   # yeux, sourcils, cils

def build_atlas(los, path, size=2048):
    """range dans un atlas toutes les textures utilisées par les versions allégées et y reporte leurs UV ;
    une case blanche sert aux accessoires colorés par sommet. Renvoie le matériau unique 'body'."""
    from PIL import Image
    used = {}
    for lo in los:
        for m in lo.data.materials:
            ip = _diffuse_image(m)
            if ip and ip not in used: used[ip] = _cat(ip)
    items = sorted(used.items(), key=lambda kv: -kv[1])
    for k in (1, .875, .75, .625, .5):   # cases réduites jusqu'à ce que tout tienne
        rects, x, y, rowh = {}, 0, 0, 0
        def place(key, w):
            nonlocal x, y, rowh
            if x + w > size: x = 0; y += rowh; rowh = 0
            rects[key] = (x, y, w); x += w; rowh = max(rowh, w)
        for ip, w in items: place(ip, int(w * k) if w > 128 else w)
        place('__white', 64)
        if y + rowh <= size: break
    else: raise RuntimeError('atlas trop petit : %d textures' % len(items))
    print('atlas : %d textures, échelle %.3f' % (len(items), k))
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    for ip, (x0, y0, w) in rects.items():
        if ip == '__white': img.paste((255, 255, 255, 255), (x0, y0, x0 + w, y0 + w)); continue
        src = Image.open(ip).convert('RGBA').resize((w, w), Image.LANCZOS)
        img.paste(src, (x0, y0))
    # marges : on bave les couleurs dans les pixels transparents voisins (évite les liserés noirs du filtrage)
    import numpy as np
    a = np.array(img).astype(np.float32); rgb, al = a[..., :3], a[..., 3:] / 255
    acc, wsum = rgb * al, al.copy()
    for _ in range(3):
        k = np.zeros_like(acc); kw = np.zeros_like(wsum)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            k += np.roll(np.roll(acc, dx, 1), dy, 0); kw += np.roll(np.roll(wsum, dx, 1), dy, 0)
        acc, wsum = acc + k * .25, wsum + kw * .25
    fill = acc / np.maximum(wsum, 1e-4)
    rgb = np.where(al > .02, rgb, fill)
    out = np.concatenate([np.clip(rgb, 0, 255), a[..., 3:]], -1).astype(np.uint8)
    Image.fromarray(out, 'RGBA').save(path, quality=90, method=6)
    # UV vers les cases
    for lo in los:
        me = lo.data; uv = me.uv_layers.active
        if uv is None: uv = me.uv_layers.new(name='UVMap')
        for p in me.polygons:
            m = me.materials[p.material_index] if me.materials else None
            ip = _diffuse_image(m) or '__white'
            x0, y0, w = rects[ip]
            for li in p.loop_indices:
                u, v = uv.data[li].uv
                if ip == '__white': u, v = .5, .5
                u = min(max(u, 0), 1); v = min(max(v, 0), 1)
                # image : y vers le bas ; UV Blender : v vers le haut
                uv.data[li].uv = ((x0 + 1 + u * (w - 2)) / size, 1 - (y0 + 1 + (1 - v) * (w - 2)) / size)
    final = bpy.data.images.load(path)
    m = bpy.data.materials.new('body'); m.use_nodes = True; nt = m.node_tree
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = final
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
    mu = nt.nodes.new('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs['Factor'].default_value = 1
    nt.links.new(t.outputs['Color'], mu.inputs[6]); nt.links.new(vc.outputs['Color'], mu.inputs[7])
    bs = nt.nodes['Principled BSDF']
    nt.links.new(mu.outputs[2], bs.inputs['Base Color']); nt.links.new(t.outputs['Alpha'], bs.inputs['Alpha'])
    return m, rects

def vertex_colors(los, samples=32):
    """couleur par sommet = teinte du matériau d'origine (ou couleur de l'accessoire) × occlusion ambiante cuite"""
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples
    if not sc.world: sc.world = bpy.data.worlds.new('W')
    sc.world.light_settings.distance = .35
    allobj = list(bpy.data.objects)
    for lo in los:
        me = lo.data
        base = [None] * len(me.loops)
        old = me.color_attributes.get('Col')
        for p in me.polygons:
            m = me.materials[p.material_index] if me.materials else None
            t = tuple(m['tint']) if (m and 'tint' in m) else (1, 1, 1)
            for li in p.loop_indices:
                if m and m.name.startswith('prop') and old is not None:
                    c = old.data[li].color; base[li] = (c[0], c[1], c[2])
                else: base[li] = t
        if old is not None: me.color_attributes.remove(old)
        ao = me.color_attributes.new('AO', 'FLOAT_COLOR', 'CORNER'); me.color_attributes.active_color = ao
        for o in allobj: o.hide_render = True
        lo.hide_render = False; activate(lo)
        sc.render.bake.target = 'VERTEX_COLORS'
        bpy.ops.object.bake(type='AO')
        col = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
        for li in range(len(me.loops)):
            k = .38 + .62 * ao.data[li].color[0]; b = base[li]
            col.data[li].color = (b[0] * k, b[1] * k, b[2] * k, 1)
        me.color_attributes.remove(me.color_attributes['AO'])
        me.color_attributes.active_color = me.color_attributes['Col']; me.color_attributes.render_color_index = 0
    for o in allobj: o.hide_render = False
