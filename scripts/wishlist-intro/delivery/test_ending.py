"""Test for ending.py: renders the film's last frame for one aspect, ready to compare with the page (compare.py).

Builds bh's pond (make_materials, build_environment), the present resting on the ice at gift-centre
(0.0, -0.50, H/2) with yaw 0, the film's light rig (bh.build_lights, with its own EndLight removed, since
ending.end_light replaces it), the tag flipped face up, the end camera and the end light, and bh.setup_render().

    blender -b --factory-startup -P delivery/test_ending.py -- --bh-aspect portrait --bh-scale 100 \
        --bh-samples 128 --bh-out renders/delivery_end_portrait --bh-views end,three,flip

Options (all --bh-*, parsed by bear_hockey):
  views  end (the last frame, PNG + scene-linear EXR), three (3/4 view from 1 m at the dogs' height, tag face down,
         end light off), flip / flip34 (the tag mid-flip, seen from the front
         at 0.43 m or from 55 deg to the side at 0.45 m), white (the end frame with a white
         diffuse card on the top face: measures the irradiance), flipcheck (prints the tag's clearance above the
         paper and its turn per frame through the flip; no render)
  rig    1 (default) adds bh.build_lights' rig; 0 renders with the end light only
  twist  degrees of yaw at mid-flip for tag_flip_keys (default 0: the plain half barrel-roll)
  at     "x,y": put the present elsewhere on the ice (default 0,-0.5), e.g. to measure the light there
  glare  end (default): the Glare threshold raised to 8, as recommended for the last shot; film: bh's 1.0
  energy the end light's energy (default ending.END_ENERGY)
  irr    "r,g,b": the irradiance the materials are designed for (default ending.END_IRRADIANCE)
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
for p in (KIT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
import bear_hockey as bh  # noqa: E402
import ending  # noqa: E402

A = bh.A
VIEWS = [v for v in A.get('views', 'end').split(',') if v]
RIG = A.get('rig', '1') == '1'
GLARE = A.get('glare', 'end')
if 'irr' in A:                       # try another design irradiance, "r,g,b" (both aspects)
    _irr = tuple(float(v) for v in A['irr'].split(','))
    ending.END_IRRADIANCE = {True: _irr, False: _irr}
ENERGY = float(A.get('energy', str(ending.END_ENERGY)))
F_FLIP = (200, 218)
F_END = 240
GIFT_AT = Vector(tuple(float(v) for v in A.get('at', '0,-0.5').split(',')) + (ending.H / 2,))


def make_camera():
    cd = bpy.data.cameras.new('Cam')
    cam = bh.link_obj(bpy.data.objects.new('Cam', cd))
    bpy.context.scene.camera = cam
    cd.sensor_width = 36.0
    cd.sensor_fit = 'AUTO'
    cd.clip_start = 0.002
    cd.clip_end = 300
    cd.dof.aperture_blades = 0
    cam.rotation_mode = 'QUATERNION'
    return cam


def look_at(cam, C, T, lens, fstop, focus=None):
    F = (Vector(T) - Vector(C)).normalized()
    R = F.cross(Vector((0, 0, 1))).normalized()
    U = R.cross(F).normalized()
    cam.location = C
    cam.rotation_quaternion = Matrix((R, U, -F)).transposed().to_quaternion()
    cam.data.lens = lens
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = fstop
    cam.data.dof.focus_distance = focus if focus is not None else (Vector(T) - Vector(C)).length


def glare_node():
    ng = bpy.context.scene.compositing_node_group
    return [n for n in ng.nodes if n.bl_idname == 'CompositorNodeGlare'][0]


def render(path_png, exr=False):
    sc = bpy.context.scene
    sc.render.filepath = path_png
    bpy.ops.render.render(write_still=True)
    print('[test] wrote', path_png, flush=True)
    if exr:
        im = sc.render.image_settings
        keep = (im.file_format, im.color_mode, im.color_depth)
        im.file_format = 'OPEN_EXR'
        im.color_mode = 'RGB'
        im.color_depth = '32'
        bpy.data.images['Render Result'].save_render(path_png.replace('.png', '.exr'), scene=sc)
        im.file_format, im.color_mode, im.color_depth = keep
        print('[test] wrote', path_png.replace('.png', '.exr'), flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M = bh.make_materials()
    bh.build_environment(M)
    P = ending.build_present(M, bh.PORTRAIT)
    gift = P['gift']
    for dbg in A.get('dbg', '').split(','):     # diagnostics
        if dbg in ('bandspec0', 'satinspec0'):
            mat = bpy.data.materials['GiftBandSatin' if dbg == 'bandspec0' else 'GiftSatin']
            pr = [n for n in mat.node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled'][0]
            pr.inputs['Specular IOR Level'].default_value = 0.0
            pr.inputs['Roughness'].default_value = 1.0
        elif dbg == 'noglint':
            ending.GLINT_GAIN = 0.0
        elif dbg == 'noworld':
            bpy.context.scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.0
    gift.location = GIFT_AT
    gift.rotation_quaternion = (1, 0, 0, 0)
    ending.tag_flip_keys(P, *F_FLIP, twist=math.radians(float(A.get('twist', '0'))))
    if RIG:
        info = bh.cam_setup()
        info.update(F_end=Vector((0, 1, 0)), U_end=Vector((0, 0, 1)), R_end=Vector((1, 0, 0)))
        bh.build_lights(info)
        bpy.data.objects.remove(bpy.data.objects['EndLight'])
    sc = bpy.context.scene
    sc.frame_set(F_END)
    bpy.context.view_layer.update()
    cam = make_camera()
    light = ending.end_light(gift.matrix_world, bh.PORTRAIT, ENERGY)
    tw = bpy.data.objects.get(light.name + 'Glint')
    if tw is not None:
        print('[test] glint twin: receivers', tw.light_linking.receiver_collection,
              [o.name for o in tw.light_linking.receiver_collection.objects] if tw.light_linking.receiver_collection else None,
              'vis diffuse/glossy', tw.visible_diffuse, tw.visible_glossy, flush=True)
    for o in bpy.context.scene.objects:
        if o.type == 'LIGHT':
            print('[test] light', o.name, o.data.type, round(o.data.energy, 3), 'glossy', o.visible_glossy, flush=True)
    bh.setup_render()
    sc.frame_start, sc.frame_end = 1, 300
    os.makedirs(bh.OUT, exist_ok=True)
    gl = glare_node()
    film_threshold = gl.inputs['Threshold'].default_value

    for view in VIEWS:
        if view in ('end', 'white'):
            sc.frame_set(F_END)
            loc, rot, lens = ending.end_camera(gift.matrix_world, bh.PORTRAIT)
            cam.location, cam.rotation_quaternion, cam.data.lens = loc, rot, lens
            cam.data.dof.use_dof = True
            cam.data.dof.aperture_fstop = ending.END_FSTOP
            cam.data.dof.focus_distance = ending.end_focus_distance(bh.PORTRAIT)
            light.data.energy = ENERGY
            gl.inputs['Threshold'].default_value = 8.0 if GLARE == 'end' else film_threshold
            card = None
            if view == 'white':
                card = bh.box('WhiteCard', (0.2, 0.2, 0.0002), bh.simple_mat('White', {
                    'Base Color': (1, 1, 1, 1), 'Roughness': 1.0, 'Specular IOR Level': 0.0}), gift,
                    (0, 0, ending.H / 2 + 0.012))
            render(os.path.join(bh.OUT, f'{view}.png'), exr=True)
            if card is not None:
                bpy.data.objects.remove(card)
        elif view == 'three':
            sc.frame_set(F_FLIP[0] - 20)                 # tag face down, as in play
            light.data.energy = 0.0
            gl.inputs['Threshold'].default_value = film_threshold
            az = math.radians(40.0)
            C = GIFT_AT + Vector((math.sin(az), -math.cos(az), 0.0)) * 1.0
            C.z = 0.25
            look_at(cam, C, GIFT_AT + Vector((0, 0, 0.012)), 40.0, 2.8)
            render(os.path.join(bh.OUT, 'three.png'))
        elif view == 'flipcheck':                    # numbers: the tag's clearance above the paper, key continuity
            tag = P['tag_mesh']
            me = tag.data
            z_paper = (gift.matrix_world @ Vector((0, 0, ending.H / 2))).z
            prev, worst, steps = None, 1.0, []
            for f in range(F_FLIP[0] - 1, F_FLIP[1] + 2):
                sc.frame_set(f)
                mw = tag.matrix_world
                zmin = min((mw @ v.co).z for v in me.vertices)
                q = P['tag'].rotation_quaternion.copy()
                if prev is not None:
                    steps.append(math.degrees(prev.rotation_difference(q).angle))
                    if prev.dot(q) < 0:
                        print('[flip] quaternion sign flip at', f, flush=True)
                prev = q
                worst = min(worst, zmin - z_paper)
                print('[flip] f%d tag lowest point %.2f mm above the paper, pivot %.1f mm up' % (
                    f, (zmin - z_paper) * 1000, (P['tag'].location.z - P['tag_rest'].z) * 1000), flush=True)
            print('[flip] min clearance %.3f mm, max turn per frame %.1f deg' % (worst * 1000, max(steps)), flush=True)
        elif view in ('flip', 'flip34'):           # mid-flip: from the front (where the present glides from) or 3/4
            f = F_FLIP[0] + int(round(0.36 * (F_FLIP[1] - F_FLIP[0])))
            sc.frame_set(f)
            light.data.energy = 0.5 * ENERGY
            gl.inputs['Threshold'].default_value = film_threshold
            if view == 'flip':
                C = GIFT_AT + Vector((0.10, -0.42, 0.0))
                C.z = 0.13
            else:
                az = math.radians(55.0)
                C = GIFT_AT + Vector((math.sin(az), -math.cos(az), 0.0)) * 0.45
                C.z = 0.20
            look_at(cam, C, GIFT_AT + Vector((0, 0.01, 0.035)), 50.0, 4.0)
            tw = A.get('twist', '0')
            render(os.path.join(bh.OUT, f'{view}_f{f}' + (f'_twist{tw}' if tw != '0' else '') + '.png'))
    print('[test] done', flush=True)


main()
