# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.16: the renders behind the new look: the dials' wells and dips, the voice chain's seats, tiles and rail, the
Clean backgrounds and the logo. Cycles on the CPU, transparent backgrounds so they can be laid into the window.

    blender -b -P tools/blender/render16.py -- <job>      (or Python with the bpy package; pictures go to $SLUICE_RENDER_OUT)

The depth pictures are made by rendering each shape and the same scene with a flat plane, and keeping only the
difference (white where lighter, black where darker), so they suit any panel colour. Earlier jobs in this file made the
mockups shown while the look was chosen."""

import math
import os
import sys
import tempfile

import bpy
import mathutils

# Where the renders go: SLUICE_RENDER_OUT, or a new folder of your own in /tmp (0.15.0-beta.27: it was always
# /tmp/sluice-render/, which anyone on the computer could make first, or point elsewhere with a link).
OUT = os.environ.get("SLUICE_RENDER_OUT") or tempfile.mkdtemp(prefix="sluice-render-") + "/"
print(f"Renders go to {OUT}")
BLUE = (0.12, 0.45, 1.0, 1)
ORANGE = (1.0, 0.42, 0.04, 1)


def reset(size=640, samples=128):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.render.resolution_x = s.render.resolution_y = size
    s.render.film_transparent = True
    s.cycles.film_transparent_glass = True
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Base Contrast"
    w = bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.025, 0.035, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    return s


def mat(name, color, metallic=0.0, rough=0.4, transmission=0.0, coat=0.0, aniso=0.0, emit=None, strength=0.0, ior=1.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = color
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    p.inputs["Transmission Weight"].default_value = transmission
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Anisotropic"].default_value = aniso
    p.inputs["IOR"].default_value = ior
    if emit:
        p.inputs["Emission Color"].default_value = emit
        p.inputs["Emission Strength"].default_value = strength
    return m


def brushed(name, color, rough=(0.18, 0.34)):
    """Metal with fine circular brushing (noise stretched along the circles)."""
    m = mat(name, color, metallic=1.0, rough=0.26, aniso=0.75)
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    coord = n.new("ShaderNodeTexCoord")
    xyz = n.new("ShaderNodeSeparateXYZ")
    l.new(coord.outputs["Object"], xyz.inputs["Vector"])
    # distance from the centre: rings of slightly different roughness, like a lathe leaves
    length = n.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    l.new(coord.outputs["Object"], length.inputs[0])
    noise = n.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "1D"
    noise.inputs["Scale"].default_value = 260.0
    noise.inputs["Detail"].default_value = 4.0
    l.new(length.outputs["Value"], noise.inputs["W"])
    rng = n.new("ShaderNodeMapRange")
    rng.inputs["To Min"].default_value, rng.inputs["To Max"].default_value = rough
    l.new(noise.outputs["Fac"], rng.inputs["Value"])
    l.new(rng.outputs["Result"], p.inputs["Roughness"])
    return m


def cylinder(r, depth, z, material, bevel=0.0, segments=6, verts=192):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=(0, 0, z))
    o = bpy.context.object
    o.data.materials.append(material)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, segments, "ANGLE"
    bpy.ops.object.shade_smooth()
    return o


def area(loc, energy, size, color=(1, 1, 1), target=(0, 0, 0)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    o = bpy.context.object
    o.data.energy, o.data.size, o.data.color = energy, size, color
    o.rotation_euler = (mathutils.Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()


def top_camera(scale=2.3):
    bpy.ops.object.camera_add(location=(0, 0, 10))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = scale
    bpy.context.scene.camera = cam


def render(name):
    bpy.context.scene.render.filepath = OUT + name + ".png"
    bpy.ops.render.render(write_still=True)
    print("rendered", name)


# ------------------------------------------------------------------------------------------------ knob faces
def console_a():
    """Console A, "machined": a dark gunmetal cap turned on a lathe, a knurled edge, a shallow dish in the middle."""
    reset()
    cylinder(1.0, 0.25, 0.0, mat("skirt", (0.02, 0.022, 0.028, 1), metallic=0.8, rough=0.35), bevel=0.04)
    rib = mat("rib", (0.06, 0.065, 0.075, 1), metallic=1.0, rough=0.38)
    for i in range(96):  # the knurl, seen from above as a fine toothed edge
        a = 2 * math.pi * i / 96
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.955 * math.cos(a), 0.955 * math.sin(a), 0.1), rotation=(0, 0, a))
        o = bpy.context.object
        o.scale = (0.06, 0.022, 0.12)
        o.data.materials.append(rib)
    cylinder(0.9, 0.3, 0.06, brushed("cap", (0.22, 0.235, 0.27, 1)), bevel=0.06)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=3.0, location=(0, 0, 3.17), segments=96, ring_count=48)  # the dish
    dish = bpy.context.object
    dish.data.materials.append(brushed("dish", (0.16, 0.17, 0.2, 1), rough=(0.12, 0.22)))
    bool_ = None
    cap_top = bpy.data.objects["Cylinder.001"] if "Cylinder.001" in bpy.data.objects else None
    if cap_top is not None:
        bool_ = cap_top.modifiers.new("dish", "BOOLEAN")
        bool_.operation = "DIFFERENCE"
        bool_.object = dish
        dish.hide_render = True
    area((-3.0, 3.2, 6), 700, 3.0)
    area((3.5, -2.0, 4), 140, 5, (0.55, 0.7, 1.0))
    area((0, -4, 1.0), 120, 3)
    top_camera()
    render("face_console_a")


def console_b():
    """Console B, "studio": matte soft-touch rubber with a satin metal insert, like the knobs on a mixing desk."""
    reset()
    cylinder(1.0, 0.3, 0.0, mat("rubber", (0.025, 0.027, 0.03, 1), rough=0.85, coat=0.15), bevel=0.12, segments=10)
    groove = mat("groove", (0.006, 0.007, 0.009, 1), rough=0.95)
    for i in range(60):  # fine grip grooves pressed into the rubber's edge
        a = 2 * math.pi * i / 60
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.94 * math.cos(a), 0.94 * math.sin(a), 0.1), rotation=(0, 0, a))
        o = bpy.context.object
        o.scale = (0.1, 0.012, 0.1)
        o.data.materials.append(groove)
    cylinder(0.72, 0.06, 0.16, brushed("insert", (0.42, 0.44, 0.48, 1), rough=(0.22, 0.4)), bevel=0.02)
    area((-3.0, 3.0, 6), 520, 3.5)
    area((3.0, -3.0, 3), 110, 5, (0.55, 0.7, 1.0))
    top_camera()
    render("face_console_b")


def clean_a():
    """Clean A, "frosted glass": a thick disc of frosted glass with a polished bevel, a little blue in it."""
    reset()
    cylinder(
        1.0,
        0.28,
        0.0,
        mat("glass", (0.85, 0.92, 1.0, 1), rough=0.38, transmission=1.0, coat=0.8, ior=1.5),
        bevel=0.16,
        segments=12,
    )
    cylinder(0.55, 0.05, 0.13, mat("inner", (0.75, 0.85, 1.0, 1), rough=0.12, transmission=1.0, coat=1.0), bevel=0.02)
    area((-2.5, 3.0, 5), 420, 3.5, (0.8, 0.88, 1.0))
    area((3.0, -2.0, 3), 260, 4, (0.65, 0.45, 1.0))
    top_camera()
    render("face_clean_a")


def clean_b():
    """Clean B, "pearl": a soft, slightly domed pearl-grey cap with a satin sheen, like a phone's controls."""
    reset()
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=(0, 0, 0), segments=128, ring_count=64)
    dome = bpy.context.object
    dome.scale = (1.0, 1.0, 0.22)
    bpy.ops.object.shade_smooth()
    m = mat("pearl", (0.045, 0.05, 0.065, 1), rough=0.38, coat=0.6)
    m.node_tree.nodes["Principled BSDF"].inputs["Sheen Weight"].default_value = 0.6
    m.node_tree.nodes["Principled BSDF"].inputs["Sheen Tint"].default_value = (0.6, 0.7, 1.0, 1)
    dome.data.materials.append(m)
    area((-2.5, 3.0, 5), 160, 5)
    area((3.0, -2.0, 2.5), 90, 5, (0.65, 0.45, 1.0))
    top_camera()
    render("face_clean_b")


# ------------------------------------------------------------------------------------------------ logos
def front_camera(scale=2.6):
    top_camera(scale)
    bpy.context.scene.view_settings.view_transform = "Standard"


def logo_gate():
    """Logo A, "the sluice gate": three fader caps standing in a channel, sound (blue to orange) flowing under them."""
    reset(640, 96)
    tile = mat("tile", (0.03, 0.035, 0.06, 1), rough=0.3, coat=1.0)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.2))
    t = bpy.context.object
    t.scale = (2.2, 2.2, 0.3)
    b = t.modifiers.new("b", "BEVEL")
    b.width, b.segments = 0.5, 16
    t.data.materials.append(tile)
    bpy.ops.object.shade_smooth()
    # the flow: a wave band across the bottom, blue to orange
    curve = bpy.data.curves.new("flow", "CURVE")
    curve.dimensions = "3D"
    sp = curve.splines.new("BEZIER")
    pts = [(-0.85, -0.35), (-0.45, -0.18), (0.0, -0.42), (0.45, -0.2), (0.85, -0.36)]
    sp.bezier_points.add(len(pts) - 1)
    for bp, (x, y) in zip(sp.bezier_points, pts):
        bp.co = (x, y, 0.0)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    curve.bevel_depth, curve.bevel_resolution, curve.resolution_u = 0.1, 8, 32
    flow = bpy.data.objects.new("flow", curve)
    bpy.context.collection.objects.link(flow)
    flow.scale = (1, 1, 0.4)
    m = mat("flow", BLUE, rough=0.2, coat=1.0)
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    coord, sep, ramp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = BLUE, ORANGE
    l.new(coord.outputs["Generated"], sep.inputs["Vector"])
    l.new(sep.outputs["X"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], p.inputs["Base Color"])
    l.new(ramp.outputs["Color"], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = 0.35
    flow.data.materials.append(m)
    cap = mat("cap", (0.92, 0.93, 0.95, 1), metallic=0.0, rough=0.3, coat=1.0)
    for x, h in ((-0.5, 0.55), (0.0, 0.25), (0.5, 0.42)):  # three faders at different heights
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0.1 + h * 0.5, 0.05))
        o = bpy.context.object
        o.scale = (0.26, 0.5 + h, 0.12)
        bb = o.modifiers.new("b", "BEVEL")
        bb.width, bb.segments = 0.06, 6
        o.data.materials.append(mat("slot", (0.012, 0.014, 0.022, 1), rough=0.6))
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0.1 + h, 0.18))
        o = bpy.context.object
        o.scale = (0.34, 0.14, 0.12)
        bb = o.modifiers.new("b", "BEVEL")
        bb.width, bb.segments = 0.04, 6
        o.data.materials.append(cap)
    area((-2, 3, 5), 420, 3)
    area((3, -2, 3), 160, 4, (0.6, 0.75, 1.0))
    front_camera()
    render("logo_gate")


def logo_dial():
    """Logo B, "the dial": Sluice's own dial ring, blue turning to orange, an S-shaped wave through the middle."""
    reset(640, 96)
    tile = mat("tile", (0.025, 0.03, 0.05, 1), rough=0.3, coat=1.0)
    cylinder(1.08, 0.3, -0.2, tile, bevel=0.14, segments=10)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.82, minor_radius=0.075, major_segments=192, minor_segments=16)
    ring = bpy.context.object
    bpy.ops.object.shade_smooth()
    # remove the bottom quarter (the dial's open gap)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for poly in ring.data.polygons:
        ang = math.degrees(math.atan2(poly.center.y, poly.center.x))
        poly.select = -135 < ang < -45
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.object.mode_set(mode="OBJECT")
    m = mat("ring", BLUE, rough=0.2, coat=1.0)
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    coord, sep, ramp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = BLUE, ORANGE
    l.new(coord.outputs["Generated"], sep.inputs["Vector"])
    l.new(sep.outputs["X"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], p.inputs["Base Color"])
    l.new(ramp.outputs["Color"], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = 0.35
    ring.data.materials.append(m)
    curve = bpy.data.curves.new("s", "CURVE")
    curve.dimensions = "3D"
    sp = curve.splines.new("BEZIER")
    pts = [(-0.5, -0.18), (-0.22, 0.22), (0.0, 0.0), (0.22, -0.22), (0.5, 0.18)]
    sp.bezier_points.add(len(pts) - 1)
    for bp, (x, y) in zip(sp.bezier_points, pts):
        bp.co = (x, y, 0.0)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    curve.bevel_depth, curve.bevel_resolution, curve.resolution_u = 0.06, 8, 32
    wave = bpy.data.objects.new("wave", curve)
    bpy.context.collection.objects.link(wave)
    wave.data.materials.append(mat("wave", (0.9, 0.92, 0.95, 1), metallic=1.0, rough=0.18))
    area((-2, 3, 5), 420, 3)
    area((3, -2, 3), 160, 4, (0.6, 0.75, 1.0))
    front_camera()
    render("logo_dial")


def logo_drop():
    """Logo C, "the S": one ribbon of sound bent into an S, Listen blue into Broadcast orange, in the round badge."""
    reset(640, 96)
    cylinder(1.08, 0.3, -0.2, mat("tile", (0.025, 0.03, 0.05, 1), rough=0.3, coat=1.0), bevel=0.14, segments=10)
    curve = bpy.data.curves.new("s", "CURVE")
    curve.dimensions = "3D"
    sp = curve.splines.new("BEZIER")
    pts = [(0.5, 0.58), (-0.1, 0.66), (-0.48, 0.3), (0.0, 0.0), (0.48, -0.3), (0.1, -0.66), (-0.5, -0.58)]
    sp.bezier_points.add(len(pts) - 1)
    for bp, (x, y) in zip(sp.bezier_points, pts):
        bp.co = (x, y, 0.0)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    curve.bevel_depth, curve.bevel_resolution, curve.resolution_u = 0.11, 8, 32
    curve.use_fill_caps = True
    s_obj = bpy.data.objects.new("S", curve)
    bpy.context.collection.objects.link(s_obj)
    s_obj.scale = (1, 1, 0.5)
    m = mat("flow", BLUE, rough=0.2, coat=1.0)
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    coord, sep, ramp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.2, 0.8
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = ORANGE, BLUE
    l.new(coord.outputs["Generated"], sep.inputs["Vector"])
    l.new(sep.outputs["Y"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], p.inputs["Base Color"])
    l.new(ramp.outputs["Color"], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = 0.35
    s_obj.data.materials.append(m)
    area((-2, 3, 5), 420, 3)
    area((3, -2, 3), 160, 4, (0.6, 0.75, 1.0))
    front_camera()
    render("logo_drop")


# ------------------------------------------------------------------------------------------- round 2: depth, not objects
def grey_surface(name="grey", rough=0.45, coat=0.0):
    return mat(name, (0.5, 0.5, 0.5, 1), rough=rough, coat=coat)


def displaced_plane(depth_at, size=3.0, cuts=400, material=None):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=cuts, y_subdivisions=cuts, size=size)
    o = bpy.context.object
    for v in o.data.vertices:
        v.co.z = depth_at(math.hypot(v.co.x, v.co.y), v.co.x, v.co.y)
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material or grey_surface())
    return o


def smooth(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def well_console():
    """Console, "display well": a round recess like an instrument's screen: a shallow dish with a fine lip, and a faint
    grid etched in its floor. Rendered in neutral grey: only its light and shade are laid on the card."""
    reset(640, 128)

    def depth(r, x, y):
        floor = -0.16 + 0.05 * (r / 0.92) ** 2  # a gently curved floor
        wall = smooth(0.9, 1.0, r)  # the wall up to the card
        lip = 0.012 * math.exp(-(((r - 1.02) / 0.025) ** 2))  # a fine raised lip catching the light
        return floor * (1 - wall) + lip

    surface = grey_surface(rough=0.35, coat=0.4)
    n, l = surface.node_tree.nodes, surface.node_tree.links
    p = n["Principled BSDF"]
    # the etched grid: thin lines, only on the floor
    coord = n.new("ShaderNodeTexCoord")
    brick = n.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.squash = 1.0
    brick.inputs["Scale"].default_value = 9.0
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Brick Width"].default_value = 0.5
    brick.inputs["Row Height"].default_value = 0.5
    brick.inputs["Color1"].default_value = brick.inputs["Color2"].default_value = (0.5, 0.5, 0.5, 1)
    brick.inputs["Mortar"].default_value = (0.62, 0.62, 0.62, 1)
    l.new(coord.outputs["Object"], brick.inputs["Vector"])
    length = n.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    l.new(coord.outputs["Object"], length.inputs[0])
    inside = n.new("ShaderNodeMapRange")
    inside.inputs["From Min"].default_value, inside.inputs["From Max"].default_value = 0.85, 0.7
    l.new(length.outputs["Value"], inside.inputs["Value"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.5, 0.5, 0.5, 1)
    l.new(inside.outputs["Result"], mix.inputs["Factor"])
    l.new(brick.outputs["Color"], mix.inputs["B"])
    l.new(mix.outputs["Result"], p.inputs["Base Color"])
    displaced_plane(depth, material=surface)
    area((-2.5, 3.0, 6), 500, 4)
    area((3.0, -3.0, 4), 120, 6)
    top_camera(2.6)
    render("well_console")


def dip_clean():
    """Clean, "frosted dip": the glass card dips softly under the dial, as if pressed; light catches the far edge."""
    reset(640, 128)

    def depth(r, x, y):
        return -0.14 * (1 - smooth(0.55, 1.15, r))

    displaced_plane(depth, material=grey_surface(rough=0.9, coat=0.0))
    area((-2.5, 3.0, 4), 900, 9)  # (big and soft: frosted glass shows light, not the lamp's reflection)
    area((3.0, -3.0, 4), 200, 9)
    top_camera(2.6)
    render("dip_clean")


# ------------------------------------------------------------------------------------------- round 3: a little 3D
def bump(r, center, width, height):
    """A rounded ridge (or groove, with a negative height) around the centre."""
    return height * math.exp(-(((r - center) / width) ** 2))


def well_console_3d():
    """Console with a little 3D: a deeper well with a lit lip, and a raised bezel the level segments sit on."""
    reset(800, 128)

    def depth(r, x, y):
        floor = -0.30 + 0.08 * (r / 0.92) ** 2
        wall = smooth(0.86, 1.0, r)
        inner = floor * (1 - wall)
        lip = bump(r, 1.015, 0.022, 0.03)
        bezel = 0.07 * smooth(1.04, 1.08, r) * (1 - smooth(1.24, 1.30, r))  # a flat raised ring under the segments
        bevel = bump(r, 1.06, 0.02, 0.02) + bump(r, 1.27, 0.02, 0.015)  # its two rounded edges catch the light
        return inner + lip + bezel + bevel

    surface = grey_surface(rough=0.32, coat=0.5)
    displaced_plane(depth, size=3.2, cuts=560, material=surface)
    area((-2.5, 3.0, 4.5), 650, 3)
    area((3.0, -3.0, 4), 110, 6)
    top_camera(3.2)
    render("well_console_3d")


def dip_clean_3d():
    """Clean with a little 3D: a deeper dip, and the level arc lying in a soft glass channel."""
    reset(800, 128)

    def depth(r, x, y):
        dip = -0.26 * (1 - smooth(0.45, 1.25, r))
        channel = bump(r, 0.96, 0.075, -0.06)  # the arc's groove (the live arc is drawn in it)
        rim = bump(r, 1.06, 0.04, 0.02)
        return dip + channel + rim

    displaced_plane(depth, size=3.2, cuts=560, material=grey_surface(rough=0.85, coat=0.0))
    area((-2.5, 3.0, 4), 900, 8)
    area((3.0, -3.0, 4), 200, 8)
    top_camera(3.2)
    render("dip_clean_3d")


# ------------------------------------------------------------------------------------------- logo B with a real S
def logo_dial_s(turn=-90, name="logo_dial_s"):
    """Logo B, as chosen: Sluice's dial ring, blue turning to orange, with a real S lying on its side in the middle."""
    reset(640, 96)
    cylinder(1.08, 0.3, -0.2, mat("tile", (0.025, 0.03, 0.05, 1), rough=0.3, coat=1.0), bevel=0.14, segments=10)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.82, minor_radius=0.075, major_segments=192, minor_segments=16)
    ring = bpy.context.object
    bpy.ops.object.shade_smooth()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for poly in ring.data.polygons:
        ang = math.degrees(math.atan2(poly.center.y, poly.center.x))
        poly.select = -135 < ang < -45
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.object.mode_set(mode="OBJECT")
    m = mat("ring", BLUE, rough=0.2, coat=1.0)
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    coord, sep, ramp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = BLUE, ORANGE
    l.new(coord.outputs["Generated"], sep.inputs["Vector"])
    l.new(sep.outputs["X"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], p.inputs["Base Color"])
    l.new(ramp.outputs["Color"], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = 0.35
    ring.data.materials.append(m)
    # the S: Inter SemiBold (the font Sluice's Clean look uses), extruded, lying on its side
    font = bpy.data.fonts.load(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "sluice", "data", "fonts", "Inter-SemiBold.ttf")
    )
    curve = bpy.data.curves.new("S", "FONT")
    curve.body = "S"
    curve.font = font
    curve.size = 1.55
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    curve.extrude = 0.06
    curve.bevel_depth = 0.02
    curve.bevel_resolution = 4
    s_obj = bpy.data.objects.new("S", curve)
    bpy.context.collection.objects.link(s_obj)
    s_obj.rotation_euler = (0, 0, math.radians(turn))
    s_obj.location = (0, 0, 0.0)
    s_obj.data.materials.append(mat("s", (0.9, 0.92, 0.95, 1), rough=0.28, coat=1.0, emit=(0.9, 0.92, 0.95, 1), strength=0.15))
    area((-2, 3, 5), 420, 3)
    area((3, -2, 3), 160, 4, (0.6, 0.75, 1.0))
    front_camera()
    render(name)


def logo_dial_s_other():
    logo_dial_s(90, "logo_dial_s_other")


def logo_dial_s_thin(weight="Light", name="logo_dial_s_light"):
    """The chosen logo with a skinny S in the first logo's colours: Listen blue into Broadcast orange, like the ring."""
    logo_dial_s(-90, name)  # (builds the scene and renders once; then the S is changed and it renders again)
    s_obj = bpy.data.objects["S"]
    curve = s_obj.data
    curve.font = bpy.data.fonts.load(f"/usr/share/fonts/opentype/inter/Inter-{weight}.otf")
    curve.size = 2.0
    curve.extrude = 0.045
    curve.bevel_depth = 0.008
    m = mat("sflow", BLUE, rough=0.2, coat=1.0)
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    coord, sep, ramp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.15, 0.85
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = BLUE, ORANGE
    l.new(coord.outputs["Generated"], sep.inputs["Vector"])
    l.new(sep.outputs["Y"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], p.inputs["Base Color"])
    l.new(ramp.outputs["Color"], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = 0.45
    s_obj.data.materials.clear()
    s_obj.data.materials.append(m)
    render(name)


def logo_dial_s_extralight():
    logo_dial_s_thin("ExtraLight", "logo_dial_s_extralight")


def logo_dial_s_silver():
    """The skinny S in polished silver, like the wave in the middle of the first dial logo."""
    logo_dial_s_thin("Light", "logo_dial_s_silver")
    s_obj = bpy.data.objects["S"]
    curve = s_obj.data
    curve.extrude = 0.03
    curve.bevel_depth = 0.026  # (a rounded edge all along, so the metal catches the light like the wave's tube did)
    curve.bevel_resolution = 6
    s_obj.data.materials.clear()
    s_obj.data.materials.append(mat("silver", (0.93, 0.94, 0.96, 1), metallic=1.0, rough=0.16))
    world = bpy.context.scene.world.node_tree.nodes["Background"]
    world.inputs[0].default_value = (0.25, 0.27, 0.32, 1)  # (a softly lit room for the metal to show)
    world.inputs[1].default_value = 0.8
    render("logo_dial_s_silver")


def logo_dial_s_chrome():
    """The S as a polished chrome tube, the same metal as the wave in the first dial logo, lying on its side."""
    logo_dial_s_thin("Light", "logo_dial_s_chrome")
    bpy.data.objects.remove(bpy.data.objects["S"])
    curve = bpy.data.curves.new("Stube", "CURVE")
    curve.dimensions = "3D"
    sp = curve.splines.new("BEZIER")
    pts = [
        (0.30, 0.40),
        (0.12, 0.55),
        (-0.15, 0.54),
        (-0.32, 0.37),
        (-0.25, 0.13),
        (0.0, 0.02),
        (0.25, -0.10),
        (0.33, -0.34),
        (0.16, -0.54),
        (-0.14, -0.56),
        (-0.33, -0.42),
    ]
    sp.bezier_points.add(len(pts) - 1)
    for bp, (x, y) in zip(sp.bezier_points, pts):
        bp.co = (x, y, 0.0)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    curve.bevel_depth, curve.bevel_resolution, curve.resolution_u = 0.034, 10, 40
    curve.use_fill_caps = True
    tube = bpy.data.objects.new("Stube", curve)
    bpy.context.collection.objects.link(tube)
    tube.rotation_euler = (0, 0, math.radians(-90))
    tube.scale = (0.84, 0.84, 1.0)
    tube.data.materials.append(mat("chrome", (0.9, 0.92, 0.95, 1), metallic=1.0, rough=0.18))
    render("logo_dial_s_chrome")


# ------------------------------------------------------------------------------------------- Clean's backgrounds
BACKGROUNDS = {
    # (base colour of the cloth, [(x 0-1, y 0-1, size, colour, strength)]) after looks.WALLPAPERS, as light
    "aurora": (
        (0.05, 0.06, 0.08),
        [
            (0.12, 0.20, 5.0, (0.15, 0.62, 0.66), 520),
            (0.85, 0.80, 5.5, (0.45, 0.30, 0.95), 520),
            (0.60, 0.10, 4.0, (0.20, 0.45, 0.85), 360),
        ],
    ),
    "midnight": (
        (0.04, 0.05, 0.08),
        [
            (0.18, 0.25, 5.0, (0.22, 0.35, 0.95), 480),
            (0.80, 0.75, 5.0, (0.18, 0.28, 0.80), 420),
            (0.55, 0.05, 4.0, (0.30, 0.38, 0.95), 360),
        ],
    ),
    "graphite": (
        (0.06, 0.06, 0.065),
        [
            (0.15, 0.20, 5.5, (0.75, 0.72, 0.85), 300),
            (0.85, 0.80, 5.5, (0.70, 0.68, 0.80), 260),
            (0.55, 0.50, 4.5, (0.62, 0.58, 0.70), 200),
        ],
    ),
}


def background(name):
    """A Clean background, rendered: soft coloured light pooling on dark satin folds, deep and quiet, so every glass card
    sits on about the same shade. (16:10, drawn behind the window and frosted under each card.)"""
    s = reset(1440, 64)
    s.render.resolution_y = 900
    if os.environ.get("QUICK"):
        s.render.resolution_x, s.render.resolution_y, s.cycles.samples = 360, 225, 16
    s.render.film_transparent = False
    s.view_settings.view_transform = "Standard"
    s.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    base, lights = BACKGROUNDS[name]
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=5, size=1)
    cloth = bpy.context.object
    cloth.scale = (16, 10, 1)
    bpy.ops.object.shade_smooth()
    m = mat("satin", (*base, 1), rough=0.5, coat=0.0)
    m.node_tree.nodes["Principled BSDF"].inputs["Sheen Weight"].default_value = 0.5
    # the folds: a smooth, slow noise as a bump (shading only: no hard shadows, no edges)
    n, l = m.node_tree.nodes, m.node_tree.links
    coord, noise, bump = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 1.5
    noise.inputs["Roughness"].default_value = 0.4
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 1.0
    l.new(coord.outputs["Object"], noise.inputs["Vector"])
    l.new(noise.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], n["Principled BSDF"].inputs["Normal"])
    cloth.data.materials.append(m)
    for fx, fy, size, colour, strength in lights:
        x, y = (fx - 0.5) * 16, (0.5 - fy) * 10
        area((x, y, 4.5), strength * 0.32, size * 1.6, colour, target=(x * 1.02, y * 1.02, 0))
        bpy.context.object.data.shape = "DISK"
    area((-11, 7, 1.6), 260, 8, (0.8, 0.85, 1.0))  # (a low light across the cloth, so its folds show)
    bpy.ops.object.camera_add(location=(0, 0, 12))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 15.6
    s.camera = cam
    render(f"bg_{name}")


def bg_aurora():
    background("aurora")


def bg_midnight():
    background("midnight")


def bg_graphite():
    background("graphite")


# ------------------------------------------------------------------------------------------- the voice chain
def rounded_box_sdf(x, y, hw, hh, r):
    """Distance from the edge of a rounded rectangle (negative inside)."""
    qx, qy = abs(x) - hw + r, abs(y) - hh + r
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    return outside + min(max(qx, qy), 0.0) - r


def shape_render(name, width, height, depth_of_sdf, hw, hh, r, px=900, rough=0.4, coat=0.3, cuts=None):
    """A grey surface shaped by a rounded rectangle (a recess, a ridge or a raised tile), seen from above."""
    s = reset(px, 96)
    s.render.resolution_x = px
    s.render.resolution_y = max(16, round(px * height / width))
    cuts = cuts or (max(60, round(500 * width / max(width, height))), max(60, round(500 * height / max(width, height))))
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=cuts[0], y_subdivisions=cuts[1], size=1)
    o = bpy.context.object
    for v in o.data.vertices:
        x, y = v.co.x * width, v.co.y * height
        v.co.x, v.co.y = x, y
        v.co.z = depth_of_sdf(rounded_box_sdf(x, y, hw, hh, r))
    bpy.ops.object.shade_smooth()
    o.data.materials.append(grey_surface(rough=rough, coat=coat))
    area((-0.35 * width, 0.9 * height + 2.5, 4), 600, 3.5)
    area((0.4 * width, -2.5, 3), 110, 6)
    bpy.ops.object.camera_add(location=(0, 0, 10))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(width, height)
    s.camera = cam
    render(name)
    for v in o.data.vertices:  # the same light on a flat surface: the difference is the shape alone
        v.co.z = 0.0
    render(name + "_flat")


def chain_parts():
    # the rail: a long rounded groove the voice's light runs in (18 to 1), with a fine lip
    shape_render(
        "chain_rail",
        18.0,
        1.6,
        lambda d: -0.16 * (1 - smooth(-0.22, 0.0, d)) + bump(d, 0.04, 0.03, 0.025),
        8.6,
        0.42,
        0.42,
        px=1800,
        cuts=(1400, 130),
    )
    # Console: a module's seat, a shallow instrument well (the module is about 92 x 86)
    shape_render(
        "chain_seat_console",
        1.16,
        1.08,
        lambda d: -0.07 * (1 - smooth(-0.07, 0.0, d)) + bump(d, 0.012, 0.01, 0.012),
        0.5,
        0.465,
        0.06,
        px=500,
    )
    # Clean: a module as a raised frosted tile with a soft rounded edge
    shape_render(
        "chain_tile_clean",
        1.16,
        1.08,
        lambda d: 0.06 * (1 - smooth(-0.12, 0.0, d)),
        0.5,
        0.465,
        0.11,
        px=500,
        rough=0.8,
        coat=0.0,
    )
    # the IN and OUT meters: a narrow slot the bar sits in
    shape_render(
        "chain_meter_slot",
        0.6,
        3.0,
        lambda d: -0.08 * (1 - smooth(-0.05, 0.0, d)) + bump(d, 0.01, 0.01, 0.01),
        0.12,
        1.05,
        0.12,
        px=300,
    )


def chain_window():
    """The voice trace's window: a slim recessed screen below the modules (18 x 2.4), the live line drawn in it."""
    shape_render(
        "chain_window",
        18.0,
        2.4,
        lambda d: -0.12 * (1 - smooth(-0.18, 0.0, d)) + bump(d, 0.035, 0.03, 0.022),
        8.6,
        0.95,
        0.32,
        px=1800,
        cuts=(1400, 190),
    )


if __name__ == "__main__":
    import os

    os.makedirs(OUT, exist_ok=True)
    jobs = {
        f.__name__: f
        for f in (
            console_a,
            console_b,
            clean_a,
            clean_b,
            logo_gate,
            logo_dial,
            logo_drop,
            well_console,
            dip_clean,
            well_console_3d,
            dip_clean_3d,
            logo_dial_s,
            logo_dial_s_other,
            logo_dial_s_thin,
            logo_dial_s_extralight,
            logo_dial_s_silver,
            logo_dial_s_chrome,
            bg_aurora,
            bg_midnight,
            bg_graphite,
            chain_parts,
            chain_window,
        )
    }
    for name in sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else jobs:
        jobs[name]()
