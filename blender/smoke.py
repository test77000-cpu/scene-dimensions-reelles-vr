# Quatre bouffées de fumée volumétrique (Cycles), rendues sur fond transparent : atlas 2 × 2 (smoke.png).
# Gris clair éclairé par le dessus ; la page les teinte (gaz lacrymogène blanc, fumée noire, fumigène rouge, poussière).
# Lancer : bl/bin/python smoke.py -- smoke.png
import bpy, math, sys
import numpy as np
from mathutils import Vector
OUT = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 128; sc.cycles.use_denoising = True; sc.render.film_transparent = True
sc.view_settings.view_transform = 'Standard'
sc.cycles.volume_bounces = 2
sc.world = bpy.data.worlds.new('W'); sc.world.use_nodes = True
bg = sc.world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (.55, .6, .68, 1); bg.inputs['Strength'].default_value = .9
for i in range(4):
    bpy.ops.mesh.primitive_cube_add(size=2.9, location=((i % 2) * 3, 0, -(i // 2) * 3)); ob = bpy.context.object
    m = bpy.data.materials.new('v%d' % i); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL': nt.nodes.remove(n)
    vol = nt.nodes.new('ShaderNodeVolumePrincipled'); vol.inputs['Color'].default_value = (.85, .85, .85, 1)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    # densité = bruit × (1 − distance au centre), bords irréguliers
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.2 + i * .25; nz.inputs['Detail'].default_value = 6; nz.inputs['Roughness'].default_value = .6
    nz.noise_dimensions = '4D'; nz.inputs['W'].default_value = i * 7.3
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    # forme en chou-fleur : on déforme les coordonnées par le bruit avant de mesurer la distance au centre
    sub = nt.nodes.new('ShaderNodeVectorMath'); sub.operation = 'SUBTRACT'; sub.inputs[1].default_value = (.5, .5, .5)
    nt.links.new(nz.outputs['Color'], sub.inputs[0])
    sc_ = nt.nodes.new('ShaderNodeVectorMath'); sc_.operation = 'SCALE'; sc_.inputs['Scale'].default_value = .95; nt.links.new(sub.outputs['Vector'], sc_.inputs[0])
    ad = nt.nodes.new('ShaderNodeVectorMath'); ad.operation = 'ADD'; nt.links.new(tc.outputs['Object'], ad.inputs[0]); nt.links.new(sc_.outputs['Vector'], ad.inputs[1])
    ln = nt.nodes.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; nt.links.new(ad.outputs['Vector'], ln.inputs[0])
    fall = nt.nodes.new('ShaderNodeMath'); fall.operation = 'SUBTRACT'; fall.inputs[0].default_value = 1.0; nt.links.new(ln.outputs['Value'], fall.inputs[1])
    cl = nt.nodes.new('ShaderNodeMath'); cl.operation = 'MAXIMUM'; cl.inputs[1].default_value = 0; nt.links.new(fall.outputs['Value'], cl.inputs[0])
    k = nt.nodes.new('ShaderNodeMath'); k.operation = 'MULTIPLY'; k.inputs[1].default_value = 14; nt.links.new(cl.outputs['Value'], k.inputs[0])
    nt.links.new(k.outputs['Value'], vol.inputs['Density'])
    nt.links.new(vol.outputs['Volume'], nt.nodes['Material Output'].inputs['Volume'])
    ob.data.materials.append(m)
s = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); s.data.energy = 3.2; s.rotation_euler = (math.radians(-25), math.radians(10), 0); sc.collection.objects.link(s)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 6; cam.location = (1.5, -10, -1.5); cam.rotation_euler = (math.radians(90), 0, 0)
sc.render.resolution_x = sc.render.resolution_y = 512
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'; sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print('ok', OUT)
