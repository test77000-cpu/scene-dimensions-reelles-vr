# Ciel de la scène : panorama équirectangulaire rendu par Cycles (ciel physique Nishita + nuages procéduraux).
# Lancer : python sky.py -- sortie.jpg largeur [azimut_soleil_test_en_degrés]
import bpy, sys, math
from mathutils import Vector

a = sys.argv[sys.argv.index('--') + 1:]
OUT, W = a[0], int(a[1])
TEST_AZ = float(a[2]) if len(a) > 2 else None
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

d3 = Vector((-40, 70, 30)).normalized()                    # direction du soleil dans la page (x, y haut, z sud)
sun = Vector((d3.x, -d3.z, d3.y))                          # axes de Blender
if TEST_AZ is not None: sun = Vector((math.cos(math.radians(TEST_AZ)), math.sin(math.radians(TEST_AZ)), .5)).normalized()

world = bpy.data.worlds.new('ciel'); sc.world = world; world.use_nodes = True
nt = world.node_tree; N, L = nt.nodes, nt.links
bg = N['Background']; out = N['World Output']
sky = N.new('ShaderNodeTexSky')
for attr, val in (('sky_type', 'NISHITA'), ('sun_disc', True), ('sun_size', math.radians(1.2)), ('sun_intensity', .25),
                  ('sun_elevation', math.asin(sun.z)), ('sun_rotation', math.atan2(sun.x, sun.y)), ('altitude', 300), ('air_density', 1.2), ('dust_density', 2.2)):
    try: setattr(sky, attr, val)
    except Exception as e: print('sky', attr, e)
# nuages : bruit projeté sur un plafond, estompé vers l'horizon
tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sep.inputs[0])
zc = N.new('ShaderNodeMath'); zc.operation = 'ADD'; zc.inputs[1].default_value = .06; L.new(sep.outputs['Z'], zc.inputs[0])
cmb = N.new('ShaderNodeCombineXYZ')
for i, axis in enumerate('XY'):
    dv = N.new('ShaderNodeMath'); dv.operation = 'DIVIDE'; L.new(sep.outputs[axis], dv.inputs[0]); L.new(zc.outputs[0], dv.inputs[1]); L.new(dv.outputs[0], cmb.inputs[i])
cmb.inputs[2].default_value = 0
nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.6; nz.inputs['Detail'].default_value = 8; nz.inputs['Roughness'].default_value = .58
L.new(cmb.outputs[0], nz.inputs['Vector'])
ramp = N.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = .5; ramp.color_ramp.elements[1].position = .66
L.new(nz.outputs['Fac'], ramp.inputs['Fac'])
hz = N.new('ShaderNodeMapRange'); hz.inputs['From Min'].default_value = .06; hz.inputs['From Max'].default_value = .4; L.new(sep.outputs['Z'], hz.inputs['Value'])
cov = N.new('ShaderNodeMath'); cov.operation = 'MULTIPLY'; L.new(ramp.outputs['Color'], cov.inputs[0]); L.new(hz.outputs['Result'], cov.inputs[1])
# couleur des nuages : blanc lumineux dessus, gris dessous (selon la densité)
cc = N.new('ShaderNodeValToRGB'); cc.color_ramp.elements[0].color = (14, 13.6, 13, 1); cc.color_ramp.elements[1].color = (7.5, 7.9, 8.8, 1)
L.new(nz.outputs['Fac'], cc.inputs['Fac'])
mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
L.new(cov.outputs[0], mix.inputs['Factor']); L.new(sky.outputs['Color'], mix.inputs['A']); L.new(cc.outputs['Color'], mix.inputs['B'])
L.new(mix.outputs['Result'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1

cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'PANO'
try: cam.data.panorama_type = 'EQUIRECTANGULAR'
except Exception: cam.data.cycles.panorama_type = 'EQUIRECTANGULAR'
cam.rotation_euler = (math.radians(90), 0, math.radians(-90))
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 4
sc.render.resolution_x, sc.render.resolution_y = W, W // 2; sc.render.resolution_percentage = 100
sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = -3.0
try: sc.view_settings.look = 'AgX - Punchy'
except Exception as e: print('look', e)
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 88
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print('ok', OUT)
