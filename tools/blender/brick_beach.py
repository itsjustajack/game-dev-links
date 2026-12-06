"""Brick Beach & Character Builder for Blender (3.6+ / 4.x).

HOW TO USE
  1. Blender > Scripting tab > Open this file > Run Script.
  2. In the 3D view press N > "Bricks" tab.
     - Build Jungle Island: brick tropical island with jungle + seagulls.
     - Build Beach: makes the brick ocean, sand, clouds, sun, palm tree,
       umbrella, sandcastle, 3 characters, camera and light.
     - Character Builder: pick colors + hat, then "Build Character"
       (placed at the 3D cursor) or "Random Character".
  Command line:  blender --python brick_beach.py -- --beach   (or -- --island)
"""

bl_info = {
    "name": "Brick Beach & Character Builder",
    "blender": (3, 6, 0),
    "category": "Add Mesh",
    "location": "View3D > Sidebar (N) > Bricks",
}

import bpy, bmesh, math, random, sys
from mathutils import Matrix, Vector

# Brick units: 1 = one stud width
PLATE = 0.4
BRICK = 1.2
STUD_R = 0.3
STUD_H = 0.18
GAP = 0.02

COL = {
    "white": (0.9, 0.9, 0.9, 1), "black": (0.02, 0.02, 0.02, 1),
    "sand": (0.75, 0.55, 0.28, 1), "sand_dark": (0.6, 0.42, 0.2, 1),
    "water": (0.01, 0.12, 0.6, 1), "water_light": (0.04, 0.3, 0.85, 1),
    "sun": (1.0, 0.6, 0.02, 1), "trunk": (0.25, 0.12, 0.04, 1),
    "leaf": (0.04, 0.35, 0.06, 1), "red": (0.7, 0.02, 0.02, 1),
    "yellow": (1.0, 0.75, 0.02, 1), "teal": (0.0, 0.5, 0.5, 1),
    "orange": (0.9, 0.3, 0.02, 1), "blue": (0.02, 0.1, 0.5, 1),
    "green": (0.05, 0.4, 0.08, 1), "pink": (0.9, 0.3, 0.5, 1),
    "brown": (0.2, 0.08, 0.02, 1), "purple": (0.25, 0.05, 0.5, 1),
}
SKINS = [(1.0, 0.75, 0.05, 1), (0.85, 0.55, 0.38, 1), (0.45, 0.25, 0.12, 1), (0.95, 0.7, 0.55, 1)]


def get_mat(rgba, emit=0.0):
    name = "Brick_%02x%02x%02x%s" % (int(rgba[0] * 255), int(rgba[1] * 255), int(rgba[2] * 255), "_glow" if emit else "")
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = rgba
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = 0.25
        if emit:
            for key in ("Emission Color", "Emission"):
                if key in bsdf.inputs:
                    bsdf.inputs[key].default_value = rgba
                    break
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emit
    return m


class Builder:
    """Collects many bricks into one mesh (fast, even with thousands)."""

    def __init__(self, off=(0, 0, 0)):
        self.bm = bmesh.new()
        self.mats = []
        self.off = off

    def box(self, x, y, z, sx, sy, sz, mat, studs=True):
        x, y, z = x + self.off[0], y + self.off[1], z + self.off[2]
        if mat not in self.mats:
            self.mats.append(mat)
        mi = self.mats.index(mat)
        M = Matrix.Translation((x + sx / 2, y + sy / 2, z + sz / 2)) @ Matrix.Diagonal((sx - GAP, sy - GAP, sz, 1))
        verts = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)["verts"]
        if studs:
            for i in range(int(round(sx))):
                for j in range(int(round(sy))):
                    T = Matrix.Translation((x + i + 0.5, y + j + 0.5, z + sz + STUD_H / 2))
                    verts += bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=12,
                                                   radius1=STUD_R, radius2=STUD_R, depth=STUD_H, matrix=T)["verts"]
        for v in verts:
            for f in v.link_faces:
                f.material_index = mi

    def finish(self, name, coll, loc=(0, 0, 0), rot=(0, 0, 0)):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        ob.location, ob.rotation_euler = loc, rot
        coll.objects.link(ob)
        bev = ob.modifiers.new("Bevel", "BEVEL")
        bev.width, bev.segments = 0.03, 2
        bev.limit_method, bev.angle_limit = "ANGLE", math.radians(40)
        return ob


def collection(name, clear=False):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    if clear:
        for o in list(c.objects):
            bpy.data.objects.remove(o, do_unlink=True)
    return c


# ---------------------------------------------------------------- character
HATS = [("NONE", "Hair only", ""), ("CAP", "Cap", ""), ("TOP", "Top hat", ""),
        ("CROWN", "Crown", ""), ("BUCKET", "Sun hat", "")]


def build_character(name, loc, skin, shirt, pants, hair, hat="CAP", hat_col=COL["red"], coll=None):
    coll = coll or collection("Brick Characters")
    S, SH, P, H, HC, K = (get_mat(c) for c in (skin, shirt, pants, hair, hat_col, COL["black"]))
    b = Builder(off=(-2, -1, 0))  # centered, faces -Y (front)
    b.box(0, 0, 0, 2, 2, PLATE, K, False)                 # shoes
    b.box(2, 0, 0, 2, 2, PLATE, K, False)
    b.box(0, 0, 0.4, 2, 2, 2 * BRICK, P, False)           # legs
    b.box(2, 0, 0.4, 2, 2, 2 * BRICK, P, False)
    b.box(0, 0, 2.8, 4, 2, PLATE, P, False)               # hips
    b.box(0, 0, 3.2, 4, 2, 2 * BRICK, SH, False)          # torso
    for ax in (-1, 4):                                    # arms + hands
        b.box(ax, 0.5, 3.6, 1, 1, 2.0, SH, False)
        b.box(ax, 0.5, 3.2, 1, 1, PLATE, S, False)
    b.box(1, 0.5, 5.6, 2, 1, PLATE, S, False)             # neck
    b.box(0.5, 0, 6.0, 3, 2, 2 * BRICK, S, False)         # head
    b.box(1.1, -0.08, 7.4, 0.4, 0.12, 0.45, K, False)     # eyes
    b.box(2.5, -0.08, 7.4, 0.4, 0.12, 0.45, K, False)
    b.box(1.3, -0.08, 6.6, 1.4, 0.12, 0.18, K, False)     # smile
    b.box(0.5, 1.8, 6.6, 3, 0.5, 1.8, H, False)           # back hair
    top = 8.4
    if hat == "NONE":
        b.box(0.5, 0, top, 3, 2, PLATE, H, True)
    else:
        b.box(0.5, 0, top, 3, 2, PLATE, H, False)
        top += PLATE
        if hat == "CAP":
            b.box(0.5, -1, top - PLATE, 3, 1, PLATE, HC, False)  # brim
            b.box(0.5, 0, top, 3, 2, BRICK * 0.7, HC, True)
        elif hat == "TOP":
            b.box(-0.5, -1, top, 5, 4, PLATE, HC, False)
            b.box(0.5, 0, top + PLATE, 3, 2, 2 * BRICK, HC, True)
        elif hat == "BUCKET":
            b.box(-1.5, -2, top, 7, 6, PLATE, HC, False)
            b.box(0.5, 0, top + PLATE, 3, 2, BRICK, HC, True)
        elif hat == "CROWN":
            gold = get_mat(COL["yellow"])
            b.box(0.5, 0, top, 3, 2, PLATE, gold, False)
            for cx in (0.5, 2.5):
                for cy in (0, 1):
                    b.box(cx, cy, top + PLATE, 1, 1, BRICK, gold, True)
    return b.finish(name, coll, loc)


# ---------------------------------------------------------------- beach
def cloud(b, cx, cy, cz, r, mat):
    for layer in range(3):
        rx, ry = r * 1.6 - layer * 1.5, r * 0.8 - layer
        for x in range(-int(rx), int(rx) + 1):
            for y in range(-int(ry), int(ry) + 1):
                if (x / rx) ** 2 + (y / max(ry, 0.5)) ** 2 <= 1 and random.random() > 0.12:
                    b.box(cx + x, cy + y, cz + layer * BRICK, 1, 1, BRICK, mat)


def build_beach(seed=7):
    random.seed(seed)
    coll = collection("Brick Beach", clear=True)
    collection("Brick Characters", clear=True)
    M = {k: get_mat(v) for k, v in COL.items()}

    sand, water = Builder(), Builder()
    tops = {}
    for x in range(-26, 26):
        shore = int(round(2 + 2 * math.sin(x * 0.25)))
        for y in range(-16, 44):
            if y < shore:
                h = min(2 + (shore - y) // 3, 6) + (1 if random.random() < 0.12 else 0)
                sand.box(x, y, 0, 1, 1, h * PLATE, M["sand"] if random.random() > 0.2 else M["sand_dark"])
                tops[(x, y)] = h * PLATE
            else:
                wave = math.sin(x * 0.35 + y * 0.9) + 0.6 * math.sin(x * 0.13 - y * 0.5)
                h = 1 if y - shore < 3 else 1 + max(0, int(round(wave + 1)))
                water.box(x, y, 0, 1, 1, h * PLATE, M["water_light"] if wave > 0.8 else M["water"])
                if y == shore or (wave > 1.3 and random.random() < 0.5):
                    water.box(x, y, h * PLATE, 1, 1, PLATE * 0.5, M["white"])
    sand.finish("Sand", coll)
    water.finish("Ocean", coll)

    clouds = Builder()
    for cx, cy, cz, r in [(-30, 70, 18, 5), (-12, 60, 14, 4), (6, 75, 20, 6), (24, 62, 15, 4),
                          (40, 80, 19, 5), (-22, 90, 24, 5), (14, 95, 27, 4)]:
        cloud(clouds, cx, cy, cz, r, M["white"])
    clouds.finish("Clouds", coll)

    sun = Builder(off=(-3, -3, 0))
    glow = get_mat(COL["sun"], emit=6.0)
    sun.box(1, 1, 0, 4, 4, BRICK, glow)
    for x, y, w, d in [(2, 0, 2, 1), (2, 5, 2, 1), (0, 2, 1, 2), (5, 2, 1, 2)]:
        sun.box(x, y, 0, w, d, BRICK, glow)
    sun.finish("Sun", coll, loc=(16, 85, 26), rot=(math.pi / 2, 0, 0))

    def ground(x, y):
        return tops.get((x, y), 0.8)

    # palm tree
    palm, px, py = Builder(), -12, -6
    z, tx = ground(px, py), px
    for i in range(12):
        tx = px + i // 4
        palm.box(tx, py, z, 1, 1, BRICK, M["trunk"], False)
        z += BRICK
    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)]:
        for k in range(1, 5):
            palm.box(tx + dx * k, py + dy * k, z - (k // 2) * PLATE, 1, 1, PLATE, M["leaf"])
    palm.box(tx, py, z, 1, 1, PLATE, M["leaf"])
    palm.box(tx + 1, py, z - BRICK, 1, 1, 1, M["brown"], False)
    palm.box(tx - 1, py, z - BRICK, 1, 1, 1, M["brown"], False)
    palm.finish("Palm Tree", coll)

    # beach umbrella + towel
    um, ux, uy = Builder(), 8, -8
    z = ground(ux, uy)
    um.box(ux + 0.3, uy + 0.3, z, 0.4, 0.4, 11, M["white"], False)
    for layer, r in enumerate((5, 4, 2)):
        for x in range(-r, r + 1):
            for y in range(-r, r + 1):
                if x * x + y * y <= r * r + 1:
                    sector = int((math.atan2(y, x) + math.pi) / (math.pi / 4)) % 2
                    um.box(ux + x, uy + y, z + 11 + layer * PLATE, 1, 1, PLATE, M["red"] if sector else M["white"], layer == 2 or x * x + y * y > (r - 1) ** 2)
    for i in range(6):
        um.box(ux - 4, uy - 2 + i, ground(ux - 4, uy) + 0.01, 3, 1, PLATE * 0.5, M["teal"] if i % 2 else M["yellow"], False)
    um.finish("Umbrella", coll)

    # sandcastle
    sc, sx, sy = Builder(), -3, -10
    z = ground(sx, sy)
    sc.box(sx, sy, z, 5, 5, BRICK * 2, M["sand"], False)
    for cx, cy in [(sx, sy), (sx + 4, sy), (sx, sy + 4), (sx + 4, sy + 4)]:
        sc.box(cx, cy, z + BRICK * 2, 1, 1, BRICK * 2, M["sand_dark"])
    sc.box(sx + 2, sy - 0.1, z, 1, 0.3, BRICK, M["brown"], False)
    sc.box(sx + 2.3, sy + 2, z + BRICK * 2, 0.3, 0.3, BRICK * 2.5, M["white"], False)
    sc.box(sx + 2.6, sy + 2, z + BRICK * 3.8, 1.5, 0.2, 0.7, M["red"], False)
    sc.finish("Sandcastle", coll)

    # characters
    build_character("Surfer", (4, -4, ground(4, -4)), SKINS[0], COL["teal"], COL["orange"], COL["yellow"], "CAP", COL["red"])
    build_character("Lifeguard", (-6, -2, ground(-6, -2)), SKINS[1], COL["red"], COL["red"], COL["black"], "BUCKET", COL["white"])
    build_character("Royal Tourist", (14, -3, ground(14, -3)), SKINS[2], COL["purple"], COL["blue"], COL["black"], "CROWN")

    # camera, light, sky
    cam = bpy.data.objects.new("BrickCam", bpy.data.cameras.new("BrickCam"))
    cam.data.lens = 24
    cam.location = (0, -42, 16)
    cam.rotation_euler = (Vector((0, 30, 2)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(cam)
    bpy.context.scene.camera = cam

    light = bpy.data.objects.new("BrickSunLight", bpy.data.lights.new("BrickSunLight", "SUN"))
    light.data.energy = 4
    light.rotation_euler = (math.radians(50), 0, math.radians(200))
    coll.objects.link(light)

    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.2, 0.85, 1)
        bg.inputs[1].default_value = 1.0


# ---------------------------------------------------------------- jungle island
LEAF_DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)]


def palm_tree(b, px, py, z, n, trunk, leaves, lean=(0, 0)):
    tx, ty = px, py
    for i in range(n):
        if i and i % 3 == 0:
            tx, ty = tx + lean[0], ty + lean[1]
        b.box(tx, ty, z, 1, 1, BRICK, trunk, False)
        z += BRICK
    for dx, dy in LEAF_DIRS:
        for k in range(1, 4 if dx and dy else 5):
            b.box(tx + dx * k, ty + dy * k, z - max(0, k - 2) * PLATE, 1, 1, PLATE, leaves[k % 2])
    b.box(tx, ty, z, 1, 1, PLATE, leaves[0])


def round_tree(b, x, y, z, trunk, leaf, leaf2):
    h = random.randint(1, 3) * BRICK
    b.box(x, y, z, 1, 1, h, trunk, False)
    z += h
    r = random.choice((1, 2, 2, 3))
    for i, s in enumerate(range(2 * r + 1, 0, -2)):
        m = leaf if i % 2 == 0 else leaf2
        o = s // 2
        if s >= 3:  # cross shape = rounded corners
            b.box(x - o, y - o + 1, z, s, s - 2, BRICK, m)
            b.box(x - o + 1, y - o, z, s - 2, s, BRICK, m)
        else:
            b.box(x - o, y - o, z, s, s, BRICK, m)
        z += BRICK


def column_tree(b, x, y, z, trunk, leaf):
    b.box(x, y, z, 1, 1, BRICK, trunk, False)
    b.box(x - 0.5, y - 0.5, z + BRICK, 2, 2, random.randint(2, 5) * BRICK, leaf)


def bush(b, x, y, z, leaf):
    for _ in range(random.randint(2, 5)):
        b.box(x + random.randint(-1, 1), y + random.randint(-1, 1), z, 1, 1, PLATE * random.randint(1, 3), leaf)


def build_island(seed=3):
    """Brick tropical island: hill of jungle, sloped beach, palms, rocks, foam, seagulls."""
    random.seed(seed)
    coll = collection("Brick Island", clear=True)
    M = {k: get_mat(v) for k, v in COL.items()}
    greens = [get_mat(c) for c in [(0.01, 0.13, 0.02, 1), (0.02, 0.25, 0.04, 1), (0.06, 0.38, 0.04, 1),
                                   (0.18, 0.5, 0.04, 1), (0.01, 0.2, 0.08, 1), (0.3, 0.6, 0.05, 1)]]
    palm_leaves = [(get_mat((0.15, 0.5, 0.03, 1)), get_mat((0.3, 0.65, 0.06, 1))),
                   (get_mat((0.05, 0.35, 0.04, 1)), get_mat((0.15, 0.5, 0.03, 1)))]
    sea_cols = [get_mat((0.25, 0.65, 0.95, 1)), get_mat((0.06, 0.4, 0.9, 1)), M["water"], M["water_light"]]
    floor = get_mat((0.02, 0.12, 0.03, 1))
    sand_c = [get_mat((0.85, 0.75, 0.55, 1)), get_mat((0.78, 0.66, 0.45, 1)), get_mat((0.6, 0.5, 0.35, 1))]
    rock = [get_mat((0.35, 0.35, 0.37, 1)), get_mat((0.55, 0.55, 0.55, 1))]
    trunk = M["trunk"]

    def shape(x, y):  # < 1 means land; two blobs make the heart-like outline
        a = ((x + 9) / 22) ** 2 + ((y - 2) / 14) ** 2
        c = ((x - 14) / 16) ** 2 + ((y + 3) / 12) ** 2
        return min(a, c) + 0.08 * math.sin(x * 0.7) * math.cos(y * 0.6)

    land, sea, trees = Builder(), Builder(), Builder()
    for x in range(-48, 48):
        for y in range(-34, 34):
            d = shape(x, y)
            if d < 1:
                if d < 0.55:  # jungle floor rises into a hill
                    h = 3 + int((0.55 - d) * 9)
                    land.box(x, y, 0, 1, 1, h * PLATE, floor)
                    z, r = h * PLATE, random.random()
                    if r < 0.11:
                        round_tree(trees, x, y, z, trunk, random.choice(greens), random.choice(greens))
                    elif r < 0.15:
                        column_tree(trees, x, y, z, trunk, random.choice(greens))
                    elif r < 0.28:
                        bush(trees, x, y, z, random.choice(greens))
                    elif r < 0.31 and d > 0.35:
                        palm_tree(trees, x, y, z, random.randint(5, 9), trunk, random.choice(palm_leaves))
                else:  # sand slopes down to the water
                    h = 3 if d < 0.7 else 2 if d < 0.85 else 1
                    land.box(x, y, 0, 1, 1, h * PLATE, sand_c[2] if d > 0.92 else random.choice(sand_c[:2]))
                    if d < 0.78 and random.random() < 0.06:
                        lean = (int(math.copysign(1, x - 2)) if abs(x - 2) > 8 else 0, int(math.copysign(1, y)))
                        palm_tree(trees, x, y, h * PLATE, random.randint(5, 9), trunk, random.choice(palm_leaves), lean)
                    elif random.random() < 0.015:
                        trees.box(x, y, h * PLATE, 2, 1, BRICK, random.choice(rock))
                        trees.box(x, y, h * PLATE + BRICK, 1, 1, PLATE * 2, random.choice(rock))
            else:
                m = sea_cols[0] if d < 1.25 else sea_cols[1] if d < 1.7 else sea_cols[3] if random.random() < 0.08 else sea_cols[2]
                sea.box(x, y, 0, 1, 1, PLATE, m)
                if d < 1.35 and random.random() < 0.3:
                    sea.box(x, y, PLATE, random.choice((1, 2, 3)), 1, PLATE * 0.6, M["white"], False)
                elif d < 1.2 and random.random() < 0.02:
                    sea.box(x, y, PLATE, 1, 1, BRICK, random.choice(rock))
    land.finish("Island", coll)
    sea.finish("Island Sea", coll)
    trees.finish("Jungle", coll)

    far = Builder()  # flat sea to the horizon so the edge doesn't show
    far.box(-400, -400, -0.05, 800, 800, PLATE, M["water"], False)
    far.finish("Far Sea", coll)

    gulls = Builder()
    gray = get_mat((0.4, 0.4, 0.42, 1))
    for gx, gy, gz in [(-34, 16, 24), (-28, 22, 27), (6, 28, 30), (14, 24, 26), (26, 30, 29)]:
        gulls.box(gx, gy, gz, 1, 2, PLATE, M["white"], False)
        gulls.box(gx - 1.5, gy + 0.5, gz + 0.2, 1.5, 1, PLATE * 0.5, M["white"], False)
        gulls.box(gx + 1, gy + 0.5, gz + 0.2, 1.5, 1, PLATE * 0.5, M["white"], False)
        gulls.box(gx - 2.5, gy + 0.5, gz + 0.5, 1, 1, PLATE * 0.5, gray, False)
        gulls.box(gx + 2.5, gy + 0.5, gz + 0.5, 1, 1, PLATE * 0.5, gray, False)
    gulls.finish("Seagulls", coll)

    cam = bpy.data.objects.new("IslandCam", bpy.data.cameras.new("IslandCam"))
    cam.data.lens = 38
    cam.location = (-4, -82, 44)
    cam.rotation_euler = (Vector((3, 2, 2)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(cam)
    bpy.context.scene.camera = cam
    light = bpy.data.objects.new("IslandSun", bpy.data.lights.new("IslandSun", "SUN"))
    light.data.energy, light.data.color, light.data.angle = 2.2, (1.0, 0.85, 0.65), math.radians(3)
    light.rotation_euler = (math.radians(60), 0, math.radians(160))
    coll.objects.link(light)
    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.85, 0.72, 0.58, 1)
        bg.inputs[1].default_value = 0.45


# ---------------------------------------------------------------- UI
def _col(default):
    return bpy.props.FloatVectorProperty(subtype="COLOR", size=4, min=0, max=1, default=default)


class BrickCharProps(bpy.types.PropertyGroup):
    name: bpy.props.StringProperty(default="Brick Buddy")
    skin: _col(SKINS[0])
    shirt: _col(COL["teal"])
    pants: _col(COL["blue"])
    hair: _col(COL["brown"])
    hat: bpy.props.EnumProperty(items=HATS, default="CAP")
    hat_color: _col(COL["red"])


class BRICK_OT_character(bpy.types.Operator):
    bl_idname = "brick.character"
    bl_label = "Build Character"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        p = context.scene.brick_char
        build_character(p.name, context.scene.cursor.location.copy(), tuple(p.skin), tuple(p.shirt),
                        tuple(p.pants), tuple(p.hair), p.hat, tuple(p.hat_color))
        return {"FINISHED"}


class BRICK_OT_random(bpy.types.Operator):
    bl_idname = "brick.random_character"
    bl_label = "Random Character"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        p, pal = context.scene.brick_char, list(COL.values())
        p.skin = random.choice(SKINS)
        p.shirt, p.pants, p.hair, p.hat_color = (random.choice(pal) for _ in range(4))
        p.hat = random.choice(HATS)[0]
        return bpy.ops.brick.character()


class BRICK_OT_beach(bpy.types.Operator):
    bl_idname = "brick.beach"
    bl_label = "Build Beach"
    bl_options = {"REGISTER", "UNDO"}
    seed: bpy.props.IntProperty(default=7)

    def execute(self, context):
        build_beach(self.seed)
        return {"FINISHED"}


class BRICK_OT_island(bpy.types.Operator):
    bl_idname = "brick.island"
    bl_label = "Build Jungle Island"
    bl_options = {"REGISTER", "UNDO"}
    seed: bpy.props.IntProperty(default=3)

    def execute(self, context):
        build_island(self.seed)
        return {"FINISHED"}


class BRICK_PT_panel(bpy.types.Panel):
    bl_label = "Brick Builder"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Bricks"

    def draw(self, context):
        lay, p = self.layout, context.scene.brick_char
        lay.operator("brick.beach", icon="WORLD")
        lay.operator("brick.island", icon="OUTLINER_OB_FORCE_FIELD")
        box = lay.box()
        box.label(text="Character Builder")
        for prop in ("name", "skin", "shirt", "pants", "hair", "hat", "hat_color"):
            box.prop(p, prop)
        box.operator("brick.character", icon="ADD")
        box.operator("brick.random_character", icon="FILE_REFRESH")


CLASSES = (BrickCharProps, BRICK_OT_character, BRICK_OT_random, BRICK_OT_beach, BRICK_OT_island, BRICK_PT_panel)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.brick_char = bpy.props.PointerProperty(type=BrickCharProps)


def unregister():
    del bpy.types.Scene.brick_char
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)


if __name__ == "__main__":
    try:
        unregister()
    except Exception:
        pass
    register()
    if "--beach" in sys.argv:
        build_beach()
    if "--island" in sys.argv:
        build_island()
