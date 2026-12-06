"""Brick Beach & Character Builder for Blender (3.6+ / 4.x).

HOW TO USE
  1. Blender > Scripting tab > Open this file > Run Script.
  2. In the 3D view press N > "Bricks" tab.
     - Build Jungle Island: brick tropical island with jungle + seagulls.
     - Build Taxi Street: brick road, yellow taxi, tree, bench, blue backdrop.
     - Build Taxi Asset: just the taxi at the center, ready to export for games.
     - Build Cinematic Sea: brick waves, round-brick clouds, glowing sun, fisheye camera.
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


def _rgba(color):
    """Validate a color: 3 or 4 numbers from 0 to 1. Returns a 4-tuple."""
    try:
        vals = tuple(float(v) for v in color)
    except (TypeError, ValueError):
        raise ValueError(f"color must be 3 or 4 numbers from 0 to 1, got {color!r}") from None
    if isinstance(color, str) or len(vals) not in (3, 4) or not all(0.0 <= v <= 1.0 for v in vals):
        raise ValueError(f"color must be 3 or 4 numbers from 0 to 1, got {color!r}")
    return vals if len(vals) == 4 else vals + (1.0,)


def get_mat(rgba, emit=0.0, rough=0.25):
    """Shiny brick-plastic material for a color (3 or 4 values, 0-1). Same color -> same material.
    rough: 0 = mirror-glossy, 1 = matte."""
    rgba = _rgba(rgba)
    name = "Brick_%02x%02x%02x%s%s" % (int(rgba[0] * 255), int(rgba[1] * 255), int(rgba[2] * 255),
                                       "_glow" if emit else "", "" if rough == 0.25 else "_r%02d" % int(rough * 100))
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = rgba
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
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

    CHUNK = 3000  # bmesh ops slow down on big meshes, so build in small chunks and merge at the end

    def __init__(self, off=(0, 0, 0)):
        self.bm = bmesh.new()
        self.mats = []
        self.off = off
        self.chunks = []

    def _flush(self, force=False):
        if force or len(self.bm.faces) > self.CHUNK:
            me = bpy.data.meshes.new("_brick_chunk")
            self.bm.to_mesh(me)
            self.bm.free()
            self.bm = bmesh.new()
            self.chunks.append(me)

    def box(self, x, y, z, sx, sy, sz, mat, studs=True, seg=12):
        self._flush()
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
                    verts += bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg,
                                                   radius1=STUD_R, radius2=STUD_R, depth=STUD_H, matrix=T)["verts"]
        for v in verts:
            for f in v.link_faces:
                f.material_index = mi

    def cyl(self, x, y, z, r, depth, mat):
        """Wheel-style cylinder lying along Y, starting at y."""
        self._flush()
        x, y, z = x + self.off[0], y + self.off[1], z + self.off[2]
        if mat not in self.mats:
            self.mats.append(mat)
        mi = self.mats.index(mat)
        T = Matrix.Translation((x, y + depth / 2, z)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        for v in bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=24,
                                       radius1=r, radius2=r, depth=depth, matrix=T)["verts"]:
            for f in v.link_faces:
                f.material_index = mi

    def _tag(self, verts, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        mi = self.mats.index(mat)
        for v in verts:
            for f in v.link_faces:
                f.material_index = mi

    def vcyl(self, x, y, z, r, h, mat, seg=20):
        """Upright round brick/plate centered on (x, y), bottom at z."""
        self._flush()
        T = Matrix.Translation((x + self.off[0], y + self.off[1], z + self.off[2] + h / 2))
        self._tag(bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg,
                                        radius1=r, radius2=r, depth=h, matrix=T)["verts"], mat)

    def dome(self, x, y, z, r, h, mat):
        """Rounded dome top of radius r and height h, sitting on z."""
        self._flush()
        T = Matrix.Translation((x + self.off[0], y + self.off[1], z + self.off[2])) @ Matrix.Diagonal((r, r, h, 1))
        self._tag(bmesh.ops.create_uvsphere(self.bm, u_segments=20, v_segments=10, radius=1.0, matrix=T)["verts"], mat)

    def hull(self, pts, mat):
        """Smooth solid shape wrapped around the given points (curved hulls, raked bows)."""
        self._flush()
        o = self.off
        vs = [self.bm.verts.new((p[0] + o[0], p[1] + o[1], p[2] + o[2])) for p in pts]
        res = bmesh.ops.convex_hull(self.bm, input=vs)
        if mat not in self.mats:
            self.mats.append(mat)
        mi = self.mats.index(mat)
        for g in res["geom"]:
            if isinstance(g, bmesh.types.BMFace):
                g.material_index = mi
        junk = [v for v in res["geom_interior"] + res["geom_unused"] if isinstance(v, bmesh.types.BMVert)]
        if junk:
            bmesh.ops.delete(self.bm, geom=junk, context="VERTS")

    def beam(self, p0, p1, w, h, mat, round_=False):
        """Straight bar from p0 to p1 (any angle): w wide, h tall; round_=True for a tube of width w."""
        self._flush()
        o = Vector(self.off)
        a, c = Vector(p0) + o, Vector(p1) + o
        d = c - a
        T = Matrix.Translation((a + c) / 2)
        if round_:
            R = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
            vs = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=16, radius1=1, radius2=1,
                                       depth=1, matrix=T @ R @ Matrix.Diagonal((w / 2, w / 2, d.length, 1)))["verts"]
        else:
            R = d.to_track_quat("X", "Z").to_matrix().to_4x4()
            vs = bmesh.ops.create_cube(self.bm, size=1.0, matrix=T @ R @ Matrix.Diagonal((d.length, w, h, 1)))["verts"]
        self._tag(vs, mat)

    def finish(self, name, coll, loc=(0, 0, 0), rot=(0, 0, 0)):
        if self.chunks:
            self._flush(force=True)
            self.bm = bmesh.new()
            for ch in self.chunks:
                self.bm.from_mesh(ch)  # appends each chunk
                bpy.data.meshes.remove(ch)
            self.chunks = []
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
HAT_IDS = tuple(h[0] for h in HATS)


def build_character(name, loc=(0, 0, 0), skin=SKINS[0], shirt=COL["teal"], pants=COL["blue"],
                    hair=COL["brown"], hat="CAP", hat_col=COL["red"], coll=None):
    """Build one brick character facing -Y with its feet at loc. Returns the object.
    hat: one of NONE, CAP, TOP, CROWN, BUCKET. Colors: 3 or 4 numbers from 0 to 1."""
    if hat not in HAT_IDS:
        raise ValueError(f"hat must be one of {', '.join(HAT_IDS)}, got {hat!r}")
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
    return coll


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
    """Brick tropical island modeled on Bailey's reference photo."""
    random.seed(seed)
    coll = collection("Brick Island", clear=True)
    M = {k: get_mat(v) for k, v in COL.items()}
    greens = [get_mat(c) for c in [(0.02, 0.2, 0.03, 1), (0.04, 0.32, 0.05, 1), (0.1, 0.45, 0.05, 1),
                                   (0.22, 0.55, 0.05, 1), (0.02, 0.26, 0.1, 1), (0.35, 0.65, 0.08, 1)]]
    palm_leaves = [(get_mat((0.25, 0.6, 0.05, 1)), get_mat((0.45, 0.75, 0.12, 1))),
                   (get_mat((0.1, 0.45, 0.06, 1)), get_mat((0.25, 0.6, 0.05, 1)))]
    turq, mid, deep = get_mat((0.2, 0.6, 0.9, 1)), get_mat((0.05, 0.35, 0.85, 1)), get_mat((0.02, 0.2, 0.7, 1))
    foam = get_mat((0.95, 0.95, 0.95, 1))
    floor = get_mat((0.03, 0.18, 0.03, 1))
    sand_c = [get_mat((0.92, 0.85, 0.68, 1)), get_mat((0.88, 0.8, 0.62, 1))]
    trunk = M["trunk"]

    def shape(x, y):  # < 1 means land; two lobes like the photo
        a = ((x + 10) / 24) ** 2 + ((y - 3) / 15) ** 2
        c = ((x - 16) / 17) ** 2 + ((y + 4) / 12) ** 2
        return min(a, c) + 0.06 * math.sin(x * 0.7) * math.cos(y * 0.6)

    land, sea, trees = Builder(), Builder(), Builder()
    for x in range(-62, 62):
        for y in range(-46, 46):
            d = shape(x, y)
            if d < 1:
                if d < 0.5:  # jungle floor rising to a low hill
                    h = 3 + int((0.5 - d) * 6)
                    land.box(x, y, 0, 1, 1, h * PLATE, floor, False)
                    z, r = h * PLATE, random.random()
                    if d > 0.32 and r < 0.13:
                        palm_tree(trees, x, y, z, random.randint(5, 9), trunk, random.choice(palm_leaves),
                                  (int(math.copysign(1, x - 3)) if abs(x - 3) > 10 else 0, int(math.copysign(1, y))))
                    elif r < 0.17:
                        round_tree(trees, x, y, z, trunk, random.choice(greens), random.choice(greens))
                    elif r < 0.22:
                        column_tree(trees, x, y, z, trunk, random.choice(greens))
                    elif r < 0.45:
                        bush(trees, x, y, z, random.choice(greens))
                else:  # wide smooth pale beach, studs only at the outer edge
                    h = 2 if d < 0.8 else 1
                    land.box(x, y, 0, 1, 1, h * PLATE, random.choice(sand_c), d > 0.88)
                    if d < 0.65 and random.random() < 0.04:
                        palm_tree(trees, x, y, h * PLATE, random.randint(5, 8), trunk, random.choice(palm_leaves),
                                  (int(math.copysign(1, x - 3)), int(math.copysign(1, y))))
            else:
                m = turq if d < 1.3 else mid if d < 1.9 else deep
                sea.box(x, y, 0, 1, 1, PLATE, m, True, 8)
                if d < 1.6 and random.random() < (0.3 if d < 1.2 else 0.08):
                    L = random.choice((2, 3, 4))
                    sea.box(x, y, PLATE, L, 1, PLATE * 0.7, foam, False)
                    sea.box(x + 0.5, y + 0.2, PLATE * 1.7, L - 1, 0.6, PLATE * 0.4, foam, False)
    land.finish("Island", coll)
    sea.finish("Island Sea", coll)
    trees.finish("Jungle", coll)

    far = Builder()
    far.box(-500, -500, -0.05, 1000, 1000, PLATE, mid, False)
    far.finish("Far Sea", coll)

    gulls = Builder()
    tan = get_mat((0.5, 0.35, 0.2, 1))
    for gx, gy, gz in [(-40, 20, 26), (-30, 24, 28), (8, 30, 32), (20, 28, 30)]:
        gulls.box(gx, gy, gz, 1, 2, PLATE, M["white"], False)
        gulls.box(gx - 2, gy + 0.5, gz + 0.3, 2, 1, PLATE * 0.4, tan, False)
        gulls.box(gx + 1, gy + 0.5, gz + 0.3, 2, 1, PLATE * 0.4, tan, False)
    gulls.finish("Seagulls", coll)

    cam = bpy.data.objects.new("IslandCam", bpy.data.cameras.new("IslandCam"))
    cam.data.lens = 30
    cam.location = (2, -66, 46)
    cam.rotation_euler = (Vector((3, 4, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(cam)
    bpy.context.scene.camera = cam
    light = bpy.data.objects.new("IslandSun", bpy.data.lights.new("IslandSun", "SUN"))
    light.data.energy, light.data.color, light.data.angle = 3.0, (1.0, 0.85, 0.65), math.radians(4)
    light.rotation_euler = (math.radians(-55), 0, math.radians(-15))  # low warm sun behind the island
    coll.objects.link(light)
    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (1.0, 0.82, 0.62, 1)
        bg.inputs[1].default_value = 0.6
    return coll


# ---------------------------------------------------------------- taxi street
def glass_mat():
    m = bpy.data.materials.get("Brick_glass")
    if m:
        return m
    m = get_mat((0.05, 0.07, 0.08, 1))
    m.name = "Brick_glass"
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    for key in ("Transmission Weight", "Transmission"):
        if bsdf and key in bsdf.inputs:
            bsdf.inputs[key].default_value = 0.85
            bsdf.inputs["Roughness"].default_value = 0.05
            break
    return m


def build_taxi(b, x, y, z, M):
    """Yellow brick taxi, front at x, 10 long (x) by 4 wide (y)."""
    yel, blk, gray = get_mat((1.0, 0.65, 0.0, 1)), M["black"], get_mat((0.45, 0.45, 0.47, 1))
    light, red = get_mat((0.95, 0.95, 0.85, 1), emit=2.0), get_mat((0.8, 0.02, 0.02, 1), emit=1.5)
    glass, skin = glass_mat(), get_mat((1.0, 0.75, 0.05, 1))
    b.box(x, y, z + 0.6, 10, 4, PLATE, blk, False)                    # chassis
    b.box(x, y, z + 1.0, 10, 4, BRICK, yel, False)                    # body
    for side in (y - 0.06, y + 3.96):
        b.box(x, side, z + 1.45, 10, 0.1, 0.22, blk, False)           # side stripe
        b.box(x + 3, side - 0.01, z + 1.75, 4, 0.12, 0.42, M["white"], False)  # door sign panel
        for i in range(4):                                            # checker ends
            for cx in (x + 3.05, x + 6.55):
                b.box(cx + (i % 2) * 0.2, side - 0.02, z + 1.77 + (i // 2) * 0.2, 0.2, 0.14, 0.18, blk, False)
        for wx in (x + 1.8, x + 8.2):                                 # black wheel arches
            b.box(wx - 1.15, side - 0.02, z + 1.9, 2.3, 0.14, 0.15, blk, False)
    b.box(x - 0.3, y + 0.3, z + 1.0, 0.3, 3.4, 0.5, gray, False)      # front bumper
    b.box(x - 0.1, y + 1.4, z + 1.5, 0.1, 1.2, 0.5, gray, False)      # grille
    for ly in (y + 0.4, y + 2.8):
        b.box(x - 0.12, ly, z + 1.6, 0.12, 0.8, 0.4, light, False)    # headlights
        b.box(x + 10, ly, z + 1.6, 0.12, 0.8, 0.4, red, False)        # tail lights
    b.box(x + 10, y + 0.3, z + 1.0, 0.3, 3.4, 0.5, gray, False)       # rear bumper
    b.box(x, y, z + 2.2, 2.5, 4, PLATE, yel)                          # hood with studs
    b.box(x + 7.5, y, z + 2.2, 2.5, 4, PLATE, yel)                    # trunk lid
    b.box(x + 2.5, y + 0.15, z + 2.2, 5, 3.7, BRICK, glass, False)    # cabin glass
    for px in (x + 2.5, x + 4.85, x + 7.2):
        for py in (y, y + 3.7):
            b.box(px, py, z + 2.2, 0.3, 0.3, BRICK, yel, False)       # pillars
    b.box(x + 4.4, y + 0.8, z + 2.2, 1, 1, 0.6, blk, False)           # driver torso
    b.box(x + 4.5, y + 0.9, z + 2.8, 0.8, 0.8, 0.55, skin, False)     # driver head
    b.box(x + 2.5, y, z + 3.4, 5, 4, PLATE, yel)                      # roof with studs
    b.box(x + 4, y + 1.5, z + 3.8 + STUD_H, 2, 1, PLATE, blk, False)  # roof sign base
    b.box(x + 4, y + 1.5, z + 4.2 + STUD_H, 2, 1, 0.55, yel, False)   # roof sign
    b.box(x + 4.2, y + 1.6, z + 4.75 + STUD_H, 1.6, 0.8, 0.12, blk, False)
    for wx in (x + 1.8, x + 8.2):
        b.cyl(wx, y - 0.3, z + 0.9, 0.9, 0.9, blk)                    # tires
        b.cyl(wx, y + 3.4, z + 0.9, 0.9, 0.9, blk)
        b.cyl(wx, y - 0.38, z + 0.9, 0.5, 0.1, gray)                  # hubs
        b.cyl(wx, y + 4.28, z + 0.9, 0.5, 0.1, gray)


def taxi_text(coll, x, y, z, parent=None):
    """Black 'TAXI' letters on both door signs (real mesh, exports to games)."""
    blk = get_mat(COL["black"])
    for side, rz in ((y - 0.09, 0), (y + 4.09, math.pi)):
        cu = bpy.data.curves.new("TaxiText", "FONT")
        cu.body, cu.size, cu.extrude = "TAXI", 0.36, 0.015
        cu.align_x, cu.align_y = "CENTER", "CENTER"
        tob = bpy.data.objects.new("TaxiText", cu)
        coll.objects.link(tob)
        tob.location, tob.rotation_euler = (x + 5, side, z + 1.96), (math.pi / 2, 0, rz)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tob.evaluated_get(dg))
        me.materials.append(blk)
        mob = bpy.data.objects.new("TaxiLetters", me)
        mob.matrix_world = tob.matrix_world.copy()
        coll.objects.link(mob)
        bpy.data.objects.remove(tob, do_unlink=True)
        bpy.data.curves.remove(cu)
        if parent:
            mob.parent = parent
            mob.matrix_parent_inverse = parent.matrix_world.inverted()


def build_taxi_asset(export_path=None):
    """Standalone taxi at the origin, ready for games. Optionally exports .glb."""
    coll = collection("Brick Taxi", clear=True)
    M = {k: get_mat(v) for k, v in COL.items()}
    b = Builder(off=(-5, -2, 0))
    build_taxi(b, 0, 0, 0, M)
    ob = b.finish("Brick Taxi", coll)
    taxi_text(coll, -5, -2, 0, parent=ob)
    if export_path:
        bpy.ops.object.select_all(action="DESELECT")
        for o in coll.objects:
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=export_path, use_selection=True, export_apply=True)
    return ob


def build_street(seed=1):
    """Brick city street with a yellow taxi, modeled on Bailey's reference photo."""
    random.seed(seed)
    coll = collection("Brick Street", clear=True)
    M = {k: get_mat(v) for k, v in COL.items()}
    road, lgray, dgray = get_mat((0.55, 0.55, 0.57, 1)), get_mat((0.62, 0.62, 0.64, 1)), get_mat((0.3, 0.3, 0.32, 1))
    grass, lime = get_mat((0.05, 0.45, 0.06, 1)), get_mat((0.45, 0.75, 0.05, 1))
    leaf_dk, trunk_c = get_mat((0.02, 0.2, 0.04, 1)), get_mat((0.22, 0.04, 0.03, 1))
    bench_c, base_blue = get_mat((0.4, 0.1, 0.04, 1)), get_mat((0.02, 0.12, 0.55, 1))
    roof_c = get_mat((0.02, 0.05, 0.25, 1))
    b = Builder()
    G = PLATE * 2  # top of sidewalk / grass level

    # road with two dashed white lines
    b.box(-32, -40, 0, 64, 46, PLATE, road, False)
    for dx in range(-32, 32, 7):
        b.box(dx, 4.2, PLATE, 4, 0.35, 0.03, M["white"], False)
        b.box(dx, -9.5, PLATE, 4, 0.35, 0.03, M["white"], False)
    # sidewalk: dark curb + light gray studded strip
    b.box(-32, 6, 0, 64, 0.6, G, dgray, False)
    b.box(-32, 6.6, 0, 64, 2.4, G, lgray)
    # back ground: gray on the left, studded green grass to the right
    b.box(-32, 9, 0, 30, 5, G, lgray)
    b.box(-2, 9, 0, 22, 5, G, grass)

    # black lattice fence (diagonal cross-hatch)
    fx0, fx1, fy, fh = -32, -19, 9.4, 1.8
    b.box(fx0, fy, G, fx1 - fx0, 0.2, 0.15, M["black"], False)
    b.box(fx0, fy, G + fh, fx1 - fx0, 0.2, 0.15, M["black"], False)
    step = 0.6
    for k in range(int((fx1 - fx0) / step) + 4):
        for t in range(12):
            u = t * fh / 12
            for sx in (fx0 + k * step + u, fx0 + k * step - u):
                if fx0 <= sx <= fx1 - 0.15:
                    b.box(sx, fy, G + u, 0.16, 0.2, 0.16, M["black"], False)

    # tree: dark red trunk that splits, wide mushroom canopy with lime dots
    tx = -16
    b.box(tx, 10.5, G, 2, 2, BRICK * 4, trunk_c, False)
    b.box(tx - 1, 10.5, G + BRICK * 4, 4, 2, BRICK, trunk_c, False)
    b.box(tx - 2, 10.5, G + BRICK * 5, 2, 2, BRICK, trunk_c, False)
    b.box(tx + 2, 10.5, G + BRICK * 5, 2, 2, BRICK, trunk_c, False)
    cz = G + BRICK * 6
    b.box(tx - 6, 9.5, cz, 14, 4, BRICK, leaf_dk)
    b.box(tx - 4, 9.5, cz + BRICK, 10, 4, PLATE, M["green"])
    b.box(tx - 2, 10, cz + BRICK + PLATE, 6, 3, PLATE, leaf_dk)
    cz += BRICK - PLATE
    for _ in range(14):
        lx, ly = random.randint(-6, 7), random.choice((9.5, 10.5, 11.5, 12.5))
        lz = cz + PLATE * (1 if abs(lx) > 4 else 2 if abs(lx) > 2 else 3)
        b.box(tx + lx, ly, lz, 1, 1, PLATE * 0.6, lime, True, 12)

    # bench: brown studded seat on light gray legs
    b.box(-12, 9.8, G, 1, 2, BRICK * 0.9, lgray, False)
    b.box(-5, 9.8, G, 1, 2, BRICK * 0.9, lgray, False)
    b.box(-12, 9.8, G + BRICK * 0.9, 8, 2, BRICK * 0.8, bench_c)

    # tall spiky grass plant
    for i in range(26):
        a = i / 26 * math.tau
        r = random.uniform(0, 0.7)
        b.box(-2.6 + r * math.cos(a), 10.8 + r * math.sin(a), G, 0.14, 0.14,
              random.uniform(1.6, 3.2), random.choice((grass, M["leaf"])), False)

    # red building on the right with gray base and dark blue stepped roof
    b.box(21, 7, 0, 11, 7, BRICK * 9, M["red"], False)
    b.box(21, 6.8, 0, 11, 0.4, BRICK * 1.5, lgray, False)
    b.box(21, 6.8, BRICK * 9, 11, 0.4, 0.3, M["white"], False)
    for i in range(8):
        b.box(19.5 + i * 0.9, 6.5, BRICK * 9 + 0.3 + i * PLATE, 12.5 - i * 0.9, 7.5, PLATE, roof_c, False)

    build_taxi(b, -4, -7.5, PLATE, M)
    b.finish("Street", coll)
    taxi_text(coll, -4, -7.5, PLATE)

    wall = Builder()  # blue baseplate backdrop
    wall.box(-32, 0, 0, 64, 28, PLATE, base_blue)
    wall.finish("Backdrop", coll, loc=(0, 14.4, 0), rot=(math.pi / 2, 0, 0))

    cam = bpy.data.objects.new("StreetCam", bpy.data.cameras.new("StreetCam"))
    cam.data.lens = 32
    cam.location = (2, -30, 3.2)
    cam.rotation_euler = (Vector((2, 8, 4.5)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(cam)
    bpy.context.scene.camera = cam
    light = bpy.data.objects.new("StreetLight", bpy.data.lights.new("StreetLight", "SUN"))
    light.data.energy, light.data.angle = 2.5, math.radians(15)
    light.rotation_euler = (math.radians(30), 0, math.radians(15))
    coll.objects.link(light)
    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (1, 1, 1, 1)
        bg.inputs[1].default_value = 0.7
    return coll


# ---------------------------------------------------------------- research ship
def tiny_fig(b, x, y, z, shirt, hat=None):
    """Small crew figure (about 2 plates wide)."""
    b.box(x, y, z, 0.6, 0.4, 0.8, get_mat((0.02, 0.05, 0.2, 1)), False)
    b.box(x, y, z + 0.8, 0.6, 0.4, 0.7, shirt, False)
    b.vcyl(x + 0.3, y + 0.2, z + 1.5, 0.22, 0.4, get_mat(SKINS[0]), 12)
    if hat:
        b.vcyl(x + 0.3, y + 0.2, z + 1.9, 0.26, 0.15, hat, 12)


SHIP_LEN = 44  # bow tip x of build_research_ship


def build_research_ship(b, x, y, z, M, crew=True):
    """Brick research vessel like Bailey's underwater-diorama photo.
    Navy hull with a raked, rising bow and yellow stripe; white two-level cabin with window rows,
    dark-red band, framed bridge windows, black roof, radar dome + mast, orange life rings;
    yellow crane boom with hook line into a gray diving cage; long white deck pipe;
    helipad with a red/white helicopter (bubble canopy, pilot, tail boom, fin, tail rotor, skids);
    crew in orange vests. Bow points to +x. About 44 long, 10 wide; waterline at z."""
    navy, yel, white = get_mat((0.01, 0.02, 0.07, 1)), get_mat((1.0, 0.62, 0.0, 1)), M["white"]
    deck, gray, dred = get_mat((0.55, 0.55, 0.57, 1)), get_mat((0.3, 0.3, 0.32, 1)), get_mat((0.35, 0.0, 0.02, 1))
    red, black, orange = get_mat((0.8, 0.04, 0.04, 1)), M["black"], get_mat((1.0, 0.25, 0.0, 1))
    win = get_mat((0.02, 0.03, 0.06, 1), rough=0.05)
    glass = glass_mat()
    zb, zt = z - 1.6, z + 4.0           # hull bottom / hull top
    zd = zt + PLATE                     # deck surface
    # hull: one smooth piece, flat stern, flared bow that rises to a point
    b.hull([(x, y, zb), (x, y + 10, zb), (x, y, zt), (x, y + 10, zt),
            (x + 30, y, zb), (x + 30, y + 10, zb), (x + 30, y, zt), (x + 30, y + 10, zt),
            (x + 38, y + 1.5, zb + 0.8), (x + 38, y + 8.5, zb + 0.8),
            (x + 37, y + 0.3, zt + 0.4), (x + 37, y + 9.7, zt + 0.4),
            (x + SHIP_LEN, y + 5, zt + 1.0), (x + 41.5, y + 5, zb + 1.6)], navy)
    for s in (-1, 1):                   # yellow stripe on both sides, bending round the bow
        sy = y + 5 + s * 5.05
        b.beam((x, sy, zt - 0.5), (x + 30, sy, zt - 0.5), 0.1, 0.35, yel)
        b.beam((x + 30, sy, zt - 0.5), (x + 37.3, y + 5 + s * 4.75, zt - 0.1), 0.1, 0.35, yel)
    b.box(x + 0.2, y + 0.3, zt, 36, 9.4, PLATE, deck)                    # studded deck

    # cabin at the stern
    b.box(x + 1, y + 1, zd, 11, 8, BRICK * 2, white, False)             # lower level
    for i in range(8):                                                   # side window rows
        wx = x + 1.6 + i * 1.25
        b.box(wx, y + 0.94, zd + 1.1, 0.7, 0.1, 0.8, win, False)
        b.box(wx, y + 8.96, zd + 1.1, 0.7, 0.1, 0.8, win, False)
    for j in range(4):                                                   # front windows + door
        b.box(x + 11.96, y + 1.8 + j * 1.7, zd + 1.1, 0.1, 0.9, 0.8, win, False)
    b.box(x + 11.96, y + 4.4, zd, 0.1, 1.2, 1.9, gray, False)
    for s in (y + 0.84, y + 9.0):                                        # orange life rings
        for rx in (x + 3.2, x + 9.2):
            b.cyl(rx, s, zd + 1.5, 0.45, 0.16, orange)
            b.cyl(rx, s - 0.02 if s < y + 5 else s + 0.02, zd + 1.5, 0.2, 0.16, white)
    b.box(x + 0.9, y + 0.9, zd + 2.4, 11.2, 8.2, PLATE, dred, False)    # dark-red band
    b.box(x + 2, y + 1.4, zd + 2.8, 9, 7.2, BRICK * 2, white, False)    # bridge
    b.box(x + 1.95, y + 1.35, zd + 3.6, 9.1, 7.3, 1.0, win, False)      # bridge windows
    for k in range(7):                                                   # white window frames
        b.box(x + 11.0, y + 1.5 + k * 1.15, zd + 3.55, 0.12, 0.14, 1.1, white, False)
        b.box(x + 2.2 + k * 1.3, y + 1.28, zd + 3.55, 0.14, 0.12, 1.1, white, False)
        b.box(x + 2.2 + k * 1.3, y + 8.6, zd + 3.55, 0.14, 0.12, 1.1, white, False)
    b.box(x + 1.6, y + 1, zd + 5.2, 10, 8, PLATE, black)                 # black roof
    b.box(x + 3, y + 2, zd + 5.6 + STUD_H, 2, 2, BRICK, red, False)
    b.box(x + 3, y + 6, zd + 5.6 + STUD_H, 2, 1, BRICK, get_mat((0.0, 0.2, 0.7, 1)), False)
    b.vcyl(x + 8.5, y + 3, zd + 5.6, 0.5, 0.6, white, 16)              # radar dome
    b.dome(x + 8.5, y + 3, zd + 6.2, 0.5, 0.45, white)
    b.box(x + 6.3, y + 5.85, zd + 5.6, 0.3, 0.3, 4.0, gray, False)       # mast
    b.box(x + 5.2, y + 5.85, zd + 8.4, 2.5, 0.3, 0.2, gray, False)
    b.vcyl(x + 6.45, y + 6.0, zd + 9.6, 0.2, 0.3, get_mat((1.0, 0.8, 0.0, 1), emit=2.0), 12)

    # crane: white base, yellow turret, one solid angled boom, hook line into the diving cage
    b.box(x + 13, y + 3.5, zd, 3, 3, BRICK * 2, white, False)
    b.box(x + 13.4, y + 3.9, zd + 2.4, 2.2, 2.2, BRICK, yel, False)
    b.beam((x + 14.5, y + 5, zd + 3.2), (x + 23, y + 5, zd + 12), 1.2, 1.2, yel)
    b.beam((x + 15.4, y + 5, zd + 2.6), (x + 18.2, y + 5, zd + 6.3), 0.45, 0.45, gray, round_=True)
    b.box(x + 22.6, y + 4.6, zd + 11.6, 0.8, 0.8, 0.8, yel, False)       # boom head
    b.box(x + 22.96, y + 4.96, zd + 6.6, 0.08, 0.08, 5.0, black, False)  # hook line
    b.box(x + 22.8, y + 4.8, zd + 6.2, 0.4, 0.4, 0.4, gray, False)       # hook
    # gray diving cage with ladder rungs
    for cx in (x + 21.5, x + 24.2):
        for cy in (y + 3.5, y + 6.2):
            b.box(cx, cy, zd, 0.3, 0.3, 6, gray, False)
    for k in range(7):
        zk = zd + 0.5 + k * 0.8
        for cy in (y + 3.5, y + 6.2):
            b.box(x + 21.5, cy, zk, 3.0, 0.3, 0.15, gray, False)
        b.box(x + 21.5, y + 3.5, zk, 0.3, 3.0, 0.15, gray, False)
    b.box(x + 21.5, y + 3.5, zd + 5.8, 3.0, 3.0, 0.2, gray, False)       # cage roof frame
    # long white deck pipe on stands
    b.beam((x + 13, y + 1.4, zd + 0.9), (x + 31, y + 1.4, zd + 0.9), 1.1, 1.1, white, round_=True)
    b.beam((x + 30.6, y + 1.4, zd + 0.9), (x + 31.2, y + 1.4, zd + 0.9), 1.2, 1.2, yel, round_=True)
    for px in (x + 15, x + 21, x + 27):
        b.box(px, y + 1, zd, 0.6, 0.8, 0.4, gray, False)
    b.box(x + 17, y + 7.6, zd, 2, 1.4, BRICK, gray, False)               # winch
    b.cyl(x + 18, y + 7.4, zd + 1.4, 0.5, 1.8, yel)

    # helipad at the bow with the helicopter (nose toward the bow)
    hx, hy = x + 33.5, y + 5
    b.vcyl(hx, hy, zd + 0.1, 3.4, 0.3, gray, 28)
    b.vcyl(hx, hy, zd + 0.4, 3.0, 0.04, yel, 28)
    b.vcyl(hx, hy, zd + 0.41, 2.75, 0.04, gray, 28)
    zh = zd + 0.45
    for s in (-1, 1):                                                    # skids + struts
        b.beam((hx - 1.7, hy + s * 0.9, zh + 0.1), (hx + 1.5, hy + s * 0.9, zh + 0.1), 0.16, 0.16, black, True)
        b.beam((hx + 1.5, hy + s * 0.9, zh + 0.1), (hx + 1.85, hy + s * 0.9, zh + 0.35), 0.16, 0.16, black, True)
        for sx in (hx - 0.9, hx + 0.7):
            b.box(sx, hy + s * 0.9 - 0.06, zh + 0.1, 0.12, 0.12, 0.45, black, False)
    b.box(hx - 1.3, hy - 1.0, zh + 0.5, 2.6, 2.0, 0.8, white, False)      # white belly
    b.box(hx - 1.3, hy - 1.0, zh + 1.3, 2.0, 2.0, 1.0, red, False)        # red top
    b.box(hx - 0.8, hy - 0.6, zh + 2.3, 1.2, 1.2, 0.3, red, False)
    tiny_fig(b, hx + 0.6, hy - 0.3, zh + 0.5, white, red)                # pilot
    b.dome(hx + 1.1, hy, zh + 1.25, 1.15, 1.05, glass)                    # clear bubble canopy
    b.beam((hx - 1.2, hy, zh + 1.9), (hx - 4.6, hy, zh + 2.2), 0.5, 0.5, red, True)   # tail boom
    b.box(hx - 4.9, hy - 0.08, zh + 1.9, 0.7, 0.16, 1.3, red, False)      # fin
    b.box(hx - 4.4, hy - 0.7, zh + 2.05, 0.5, 1.4, 0.1, white, False)     # tail plane
    for s in (-1, 1):                                                    # tail rotor
        b.beam((hx - 5.0, hy + 0.2, zh + 2.6 - 0.5 * s), (hx - 4.0, hy + 0.2, zh + 2.6 + 0.5 * s), 0.05, 0.14, black)
    b.vcyl(hx - 0.2, hy, zh + 2.6, 0.14, 0.45, gray, 12)                 # rotor mast + hub
    b.vcyl(hx - 0.2, hy, zh + 3.0, 0.32, 0.16, black, 16)
    for ang in (45, 135):                                                # crossed main blades
        c, s = math.cos(math.radians(ang)) * 3.4, math.sin(math.radians(ang)) * 3.4
        b.beam((hx - 0.2 - c, hy - s, zh + 3.12), (hx - 0.2 + c, hy + s, zh + 3.12), 0.4, 0.06, black)

    # crew in orange vests and white helmets
    for fx, fy in () if not crew else ((x + 12.4, y + 1.0), (x + 20.2, y + 6.8), (x + 25.6, y + 4.4), (x + 28.6, y + 8.0)):
        tiny_fig(b, fx, fy, zd + STUD_H, orange, white)


def build_dinghy(b, x, y, z, M):
    """Yellow inflatable dinghy: two round side tubes, rounded bow, black floor and transom,
    outboard motor, one crew figure. Front at +x; tubes ride at the waterline z."""
    yel, black, gray = get_mat((1.0, 0.62, 0.0, 1)), M["black"], get_mat((0.3, 0.3, 0.32, 1))
    zc, r = z + 0.1, 0.45
    for ty in (y + 0.45, y + 1.95):                                      # side tubes with round ends
        b.beam((x + 0.6, ty, zc), (x + 4.8, ty, zc), 2 * r, 2 * r, yel, round_=True)
        b.dome(x + 0.6, ty, zc, r, r, yel)
    b.vcyl(x + 4.8, y + 1.2, zc - r, 1.2, 2 * r, yel, 24)              # rounded bow
    b.box(x + 0.5, y + 0.5, zc - r, 4.4, 1.4, 0.55, black, False)       # floor
    b.box(x + 0.3, y + 0.45, zc - r, 0.3, 1.5, 0.95, black, False)      # transom
    b.box(x - 0.4, y + 0.9, zc + 0.1, 0.7, 0.6, 0.8, black, False)      # outboard motor
    b.box(x - 0.15, y + 1.1, zc - 0.9, 0.2, 0.2, 1.0, gray, False)
    tiny_fig(b, x + 2.4, y + 1.0, zc - r + 0.55, get_mat((0.02, 0.05, 0.2, 1)), black)


def _bob(ob, frames, amp=0.25, roll=0.02, phase=0.0, period=72):
    """Gentle up/down + rocking keyframes so a boat floats on the moving waves."""
    base_z, base_r = ob.location.z, tuple(ob.rotation_euler)
    for f in range(1, frames + 2, 6):
        a = (f / period) * math.tau + phase
        ob.location.z = base_z + amp * math.sin(a)
        ob.rotation_euler = (base_r[0] + roll * math.sin(a + 1.0), base_r[1] + roll * 0.6 * math.sin(a), base_r[2])
        ob.keyframe_insert("location", index=2, frame=f)
        ob.keyframe_insert("rotation_euler", frame=f)


def build_ship_asset(export_path=None, crew=True):
    """Research ship + dinghy as standalone game assets at the origin. Optionally exports .glb."""
    coll = collection("Brick Ship", clear=True)
    M = {k: get_mat(v) for k, v in COL.items()}
    b = Builder(off=(-SHIP_LEN / 2, -5, 0))
    build_research_ship(b, 0, 0, 0, M, crew=crew)
    ship = b.finish("Research Ship", coll)
    d = Builder(off=(-3, -1.2, 0))
    build_dinghy(d, 0, 0, 0, M)
    dinghy = d.finish("Dinghy", coll, loc=(0, -12, 0))
    if export_path:
        bpy.ops.object.select_all(action="DESELECT")
        for o in coll.objects:
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=export_path, use_selection=True, export_apply=True)
    return ship, dinghy


# ---------------------------------------------------------------- cinematic sea
def wave_h(x, y, t=0.0):
    """Programmed brick waves: a long diagonal swell plus two smaller cross-waves.
    Returns roughly -1.5 .. 1.5. Change t to move the waves (for animation)."""
    a = math.radians(12)
    u = y * math.cos(a) + x * math.sin(a) + 2.2 * math.sin(x * 0.11 + 0.4 * y * 0.05)  # wiggly wave rows
    return (0.9 * math.sin(u * 0.42 - t)
            + 0.35 * math.sin(u * 0.9 + x * 0.15 + 1.3 - 1.7 * t)
            + 0.25 * math.sin(x * 0.21 - y * 0.13 + 0.5 * t))


def _mix(c1, c2, f):
    return tuple(a + (b - a) * f for a, b in zip(c1, c2))


SEA_LEVELS = [(0.02, 0.16, 0.6, 1), (0.03, 0.24, 0.72, 1), (0.06, 0.32, 0.8, 1), (0.12, 0.42, 0.88, 1)]
HAZE = (0.6, 0.7, 0.88, 1)


def round_studs(b, x, y, z, r, mat):
    """Studs on top of a round plate of radius r centered at (x, y)."""
    n = int(r)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            if (i * i + j * j) ** 0.5 <= r - 0.6:
                b.vcyl(x + i, y + j, z, STUD_R, STUD_H, mat, 10)


def round_cloud(b, cx, cy, cz, s, white, under):
    """Tall bubbly cloud made of round bricks: tubes underneath, round plate,
    stacked round bricks (taller in the middle) and a rounded dome brick on top."""
    for i in range(int(6 + s * 1.5)):
        ang = random.uniform(0, math.tau)
        rr = random.uniform(0, 1) ** 0.8
        px, py = cx + math.cos(ang) * rr * s * 2.2, cy + math.sin(ang) * rr * s * 0.8
        r = max(1.0, round(s * random.uniform(0.35, 0.6) * (1.3 - rr * 0.6)))
        stack = 1 + int((1 - rr) * 3 + random.random())           # middle puffs stand taller
        for k in range(int(r) + 1):                               # tubes under the plate
            a = k / (int(r) + 1) * math.tau
            b.vcyl(px + math.cos(a) * (r - 0.7), py + math.sin(a) * (r - 0.7), cz - 0.3, 0.3, 0.3, under, 10)
        b.vcyl(px, py, cz, r, PLATE, under)                       # bottom round plate
        z = cz + PLATE
        for k in range(stack):                                    # stacked round bricks
            b.vcyl(px, py, z, r, BRICK, white)
            z += BRICK
        b.dome(px, py, z, r, r * 0.8, white)                      # rounded dome top
        if r >= 2:
            round_studs(b, px, py, z + r * 0.8 - 0.1, max(1.0, r * 0.35), white)


def _mix_node(nt, blend, fac, a, b):
    """RGBA mix node (works in Blender 3.4 - 5.x). a/b are sockets or RGBA tuples."""
    nd = nt.nodes.new("ShaderNodeMix")
    nd.data_type, nd.blend_type = "RGBA", blend
    sa = [i for i in nd.inputs if i.name == "A" and i.type == "RGBA"][0]
    sb = [i for i in nd.inputs if i.name == "B" and i.type == "RGBA"][0]
    for sock, v in ((nd.inputs["Factor"], fac), (sa, a), (sb, b)):
        if isinstance(v, (int, float, tuple)):
            sock.default_value = v
        else:
            nt.links.new(v, sock)
    return [o for o in nd.outputs if o.type == "RGBA"][0]


def _sky_gradient(world, horizon, zenith, strength=1.0, sun_dir=None, soft_clouds=False):
    """Sky: pale horizon to blue zenith, optional warm glow around the sun and
    soft painted clouds behind the brick ones (like the reference photo)."""
    world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc, sep = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp, bg = nt.nodes.new("ShaderNodeValToRGB"), nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, horizon
    e[1].position, e[1].color = 0.22, zenith
    color = ramp.outputs["Color"]
    if soft_clouds:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 2.5
        noise.inputs["Detail"].default_value = 8
        noise.inputs["Roughness"].default_value = 0.6
        nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
        puff = nt.nodes.new("ShaderNodeValToRGB")
        puff.color_ramp.elements[0].position, puff.color_ramp.elements[0].color = 0.52, (0, 0, 0, 1)
        puff.color_ramp.elements[1].position, puff.color_ramp.elements[1].color = 0.68, (1, 1, 1, 1)
        nt.links.new(noise.outputs["Fac"], puff.inputs["Fac"])
        band = nt.nodes.new("ShaderNodeValToRGB")  # clouds only in a band above the horizon
        be = band.color_ramp.elements
        be[0].position, be[0].color = 0.02, (0, 0, 0, 1)
        be[1].position, be[1].color = 0.6, (0, 0, 0, 1)
        mid = be.new(0.12)
        mid.color = (0.85, 0.85, 0.85, 1)
        nt.links.new(sep.outputs["Z"], band.inputs["Fac"])
        mask = nt.nodes.new("ShaderNodeMath")
        mask.operation = "MULTIPLY"
        nt.links.new(puff.outputs["Color"], mask.inputs[0])
        nt.links.new(band.outputs["Color"], mask.inputs[1])
        color = _mix_node(nt, "MIX", mask.outputs[0], color, (0.97, 0.97, 0.98, 1))
    if sun_dir is not None:
        norm = nt.nodes.new("ShaderNodeVectorMath")
        norm.operation = "NORMALIZE"
        nt.links.new(tc.outputs["Generated"], norm.inputs[0])
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        nt.links.new(norm.outputs["Vector"], dot.inputs[0])
        dot.inputs[1].default_value = tuple(Vector(sun_dir).normalized())
        clamp = nt.nodes.new("ShaderNodeMath")
        clamp.operation = "MAXIMUM"
        nt.links.new(dot.outputs["Value"], clamp.inputs[0])
        clamp.inputs[1].default_value = 0.0
        powr = nt.nodes.new("ShaderNodeMath")
        powr.operation = "POWER"
        nt.links.new(clamp.outputs[0], powr.inputs[0])
        powr.inputs[1].default_value = 40.0
        color = _mix_node(nt, "ADD", powr.outputs[0], color, (1.0, 0.75, 0.4, 1))
    nt.links.new(color, bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    bg.inputs["Strength"].default_value = strength


def _cinematic_camera(coll, loc, target, focus):
    cam = bpy.data.objects.new("CinemaCam", bpy.data.cameras.new("CinemaCam"))
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cd = cam.data
    try:  # curved wide fisheye horizon like the reference
        cd.type = "PANO"
        holder = cd if hasattr(cd, "panorama_type") else cd.cycles
        holder.panorama_type = "FISHEYE_EQUISOLID"
        holder.fisheye_lens = 18
        holder.fisheye_fov = math.radians(180)
    except (AttributeError, TypeError):
        cd.type = "PERSP"
        cd.lens = 16
    cd.dof.use_dof = True
    cd.dof.focus_distance = focus
    cd.dof.aperture_fstop = 4.0
    cd.clip_end = 2000
    coll.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def setup_cinematic_render(scene, samples=96):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    try:
        scene.cycles.use_denoising = True
    except AttributeError:
        pass
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    vs = scene.view_settings
    try:
        vs.view_transform = "AgX"
        looks = [i.identifier for i in vs.bl_rna.properties["look"].enum_items]
        for want in ("AgX - Punchy", "Punchy", "AgX - Medium High Contrast", "Medium High Contrast"):
            if want in looks:
                vs.look = want
                break
    except TypeError:
        pass


class _Nodes:
    """Tiny helper to build Geometry Nodes math from Python."""

    def __init__(self, ng):
        self.n, self.l = ng.nodes, ng.links

    def _set(self, sock, v):
        if isinstance(v, (int, float)):
            sock.default_value = v
        else:
            self.l.new(v, sock)

    def m(self, op, a, b=None):
        nd = self.n.new("ShaderNodeMath")
        nd.operation = op
        self._set(nd.inputs[0], a)
        if b is not None:
            self._set(nd.inputs[1], b)
        return nd.outputs[0]

    def add(self, *xs):
        out = xs[0]
        for x in xs[1:]:
            out = self.m("ADD", out, x)
        return out

    def mul(self, a, b):
        return self.m("MULTIPLY", a, b)

    def sin(self, a):
        return self.m("SINE", a)


def _wave_nodes(ng, speed, t0):
    """Same formula as wave_h(), but live in Geometry Nodes and driven by the clock."""
    N = _Nodes(ng)
    pos = ng.nodes.new("GeometryNodeInputPosition")
    sep = ng.nodes.new("ShaderNodeSeparateXYZ")
    ng.links.new(pos.outputs[0], sep.inputs[0])
    x, y = sep.outputs["X"], sep.outputs["Y"]
    clock = ng.nodes.new("GeometryNodeInputSceneTime")
    t = N.add(N.mul(clock.outputs["Seconds"], speed), t0)
    a = math.radians(12)
    u = N.add(N.mul(y, math.cos(a)), N.mul(x, math.sin(a)),
              N.mul(N.sin(N.add(N.mul(x, 0.11), N.mul(y, 0.02))), 2.2))
    h = N.add(N.mul(N.sin(N.m("SUBTRACT", N.mul(u, 0.42), t)), 0.9),
              N.mul(N.sin(N.add(N.mul(u, 0.9), N.mul(x, 0.15), 1.3, N.mul(t, -1.7))), 0.35),
              N.mul(N.sin(N.add(N.mul(x, 0.21), N.mul(y, -0.13), N.mul(t, 0.5))), 0.25))
    level = N.m("MINIMUM", N.m("MAXIMUM", N.m("ROUND", N.mul(N.m("SUBTRACT", h, 0.15), 2)), 0), 3)
    return N, level


def _animated_sea(coll, size, wave_time, speed):
    """Brick sea driven by Geometry Nodes: smooth tiles in troughs, studded crest bricks
    that rise and fall in rolling rows as the animation plays."""
    y_end = 320 * size
    bands = [(1, -6, 40, True), (2, 40, 120, True), (4, 120, 320, False)]

    old = bpy.data.node_groups.get("BrickWaves")
    if old:
        bpy.data.node_groups.remove(old)
    ng = bpy.data.node_groups.new("BrickWaves", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gin, gout = ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")
    join = ng.nodes.new("GeometryNodeJoinGeometry")
    ng.links.new(join.outputs[0], gout.inputs[0])
    N, level = _wave_nodes(ng, speed, wave_time)
    is_crest = N.m("GREATER_THAN", level, 0.5)
    is_flat = N.m("LESS_THAN", level, 0.5)
    lift = ng.nodes.new("ShaderNodeCombineXYZ")
    ng.links.new(N.mul(level, 0.24), lift.inputs["Z"])

    for bi, (cell, y0, y1, studs) in enumerate(bands):
        y0 = y0 * size if y0 > 0 else y0
        y1 = y1 * size
        far = min(max((y0 + y1) / 2, 0) / y_end, 1.0) ** 1.4 * 0.85
        half = (24 + y1 * 0.9) * max(size, 0.3)
        # the two brick pieces this band uses (kept far below the sea, only instanced)
        tile = Builder(off=(-cell / 2, -cell / 2, 0))
        tile.box(0, 0, 0, cell, cell, PLATE, get_mat(_mix(SEA_LEVELS[0], HAZE, far), rough=0.12), False)
        tile_ob = tile.finish(f"SeaTile{bi}", coll, loc=(0, 0, -500))
        crest = Builder(off=(-cell / 2, -cell / 2, 0))
        crest.box(0, 0, -1.2, cell, cell, 1.2 + PLATE, get_mat(_mix(SEA_LEVELS[2], HAZE, far), rough=0.12), studs, 8)
        crest_ob = crest.finish(f"SeaCrest{bi}", coll, loc=(0, 0, -500))

        grid = ng.nodes.new("GeometryNodeMeshGrid")
        nx, ny = max(2, int(2 * half / cell)), max(2, int((y1 - y0) / cell))
        grid.inputs["Size X"].default_value = (nx - 1) * cell
        grid.inputs["Size Y"].default_value = (ny - 1) * cell
        grid.inputs["Vertices X"].default_value = nx
        grid.inputs["Vertices Y"].default_value = ny
        move = ng.nodes.new("GeometryNodeTransform")
        move.inputs["Translation"].default_value = (0, (y0 + y1) / 2, 0)
        ng.links.new(grid.outputs[0], move.inputs[0])
        setp = ng.nodes.new("GeometryNodeSetPosition")
        ng.links.new(move.outputs[0], setp.inputs["Geometry"])
        ng.links.new(lift.outputs[0], setp.inputs["Offset"])
        for ob, sel in ((tile_ob, is_flat), (crest_ob, is_crest)):
            info = ng.nodes.new("GeometryNodeObjectInfo")
            info.inputs["Object"].default_value = ob
            info.inputs["As Instance"].default_value = True
            inst = ng.nodes.new("GeometryNodeInstanceOnPoints")
            ng.links.new(setp.outputs[0], inst.inputs["Points"])
            ng.links.new(sel, inst.inputs["Selection"])
            ng.links.new(info.outputs["Geometry"], inst.inputs["Instance"])
            ng.links.new(inst.outputs[0], join.inputs[0])

    sea_ob = bpy.data.objects.new("Brick Sea", bpy.data.meshes.new("Brick Sea"))
    coll.objects.link(sea_ob)
    mod = sea_ob.modifiers.new("Brick Waves", "NODES")
    mod.node_group = ng
    return sea_ob, y_end


def build_cinematic_sea(seed=5, wave_time=0.0, size=1.0, speed=1.2, seconds=10, ship=True):
    """Cinematic brick ocean like Bailey's reference: programmed waves of real bricks
    (smooth tiles in the troughs, studded plates on the crests), round-brick clouds,
    a glowing brick sun, horizon haze, fisheye camera with depth of field.
    size < 1 builds a smaller test version. The waves are animated: press play
    (Space) to watch them roll; speed sets how fast, seconds sets the clip length."""
    random.seed(seed)
    coll = collection("Brick Cinematic Sea", clear=True)
    _animated_sea(coll, size, wave_time, speed)
    y_end = 320 * size

    def mat(level, far):
        return get_mat(_mix(SEA_LEVELS[level], HAZE, far), rough=0.12)

    far_sea = Builder()
    far_sea.box(-2000, y_end, -0.1, 4000, 3000, PLATE, mat(0, 0.9), False)
    far_sea.finish("Far Sea", coll)

    cam_loc = Vector((0, -5, 2.6))
    sun_pos = Vector((45 * size + 10, 130 * size + 20, 50 * max(size, 0.3)))
    sun_dir = (sun_pos - cam_loc).normalized()

    clouds = Builder()
    white = get_mat((0.92, 0.93, 0.95, 1), emit=0.35, rough=0.35)  # slight glow = bright sky fill
    under = get_mat((0.62, 0.7, 0.85, 1), emit=0.2, rough=0.35)
    n = max(4, int(34 * size))
    for i in range(n):
        if i < n // 2:  # low cloud bank along the horizon
            cy = random.uniform(110, 200) * size + 20
            cx = random.uniform(-0.9, 0.9) * cy
            cz = random.uniform(9, 15) * max(size, 0.3)
            s = random.uniform(5, 9)
        else:           # bigger clouds higher up
            cy = random.uniform(30, 100) * size + 20
            cx = random.uniform(-1.0, 1.0) * cy
            cz = random.uniform(16, 32) * max(size, 0.3)
            s = random.uniform(4, 8)
        to_cloud = (Vector((cx, cy, cz)) - cam_loc).normalized()
        if to_cloud.dot(sun_dir) > math.cos(math.radians(13)):
            continue  # keep the sun clear, like the photo
        round_cloud(clouds, cx, cy, cz, s * max(size, 0.4), white, under)
    clouds.finish("Brick Clouds", coll)

    sun = Builder(off=(-3, -3, 0))
    glow = get_mat((1.0, 0.6, 0.0, 1), emit=1.6)
    rim = get_mat((1.0, 0.35, 0.0, 1), emit=1.0)
    sun.box(1, 1, 0, 4, 4, BRICK, glow)
    for x, y, w, d in [(2, 0, 2, 1), (2, 5, 2, 1), (0, 2, 1, 2), (5, 2, 1, 2)]:
        sun.box(x, y, 0, w, d, BRICK, rim)
    sun.box(2, 2, BRICK, 2, 2, PLATE, glow)                      # raised center with studs
    for x, y, w, d in [(1, -1, 4, 1), (1, 6, 4, 1), (-1, 1, 1, 4), (6, 1, 1, 4)]:
        sun.box(x, y, -PLATE, w, d, PLATE, rim)                   # stepped outer ring
    sun_ob = sun.finish("Brick Sun", coll, loc=sun_pos, rot=(math.pi / 2, 0, 0))
    sun_ob.scale = (3.2, 3.2, 3.2)

    light = bpy.data.objects.new("CinemaSunLight", bpy.data.lights.new("CinemaSunLight", "SUN"))
    light.data.energy, light.data.color, light.data.angle = 4.0, (1.0, 0.9, 0.75), math.radians(1.5)
    light.rotation_euler = (Vector((0, 0, 0)) - sun_pos).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(light)

    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    _sky_gradient(world, (0.9, 0.92, 0.95, 1), (0.06, 0.26, 0.85, 1), 1.3, sun_dir=sun_dir, soft_clouds=True)

    _cinematic_camera(coll, tuple(cam_loc), (6, 60, 14), focus=16)
    scene = bpy.context.scene
    setup_cinematic_render(scene)
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 1, int(seconds * 24)  # press play: the waves roll

    if ship:  # research ship and dinghy, gently bobbing on the waves
        M = {k: get_mat(v) for k, v in COL.items()}
        sb = Builder(off=(-SHIP_LEN / 2, -5, 0))
        build_research_ship(sb, 0, 0, 0, M)
        ship_ob = sb.finish("Research Ship", coll, loc=(8 * max(size, 0.3), 48 * max(size, 0.3), 0.3),
                            rot=(0, 0, math.radians(-20)))
        _bob(ship_ob, scene.frame_end, amp=0.18, roll=0.015)
        db = Builder(off=(-3, -1.2, 0))
        build_dinghy(db, 0, 0, 0, M)
        dinghy_ob = db.finish("Dinghy", coll, loc=(-7 * max(size, 0.3), 20 * max(size, 0.3), 0.4),
                              rot=(0, 0, math.radians(30)))
        _bob(dinghy_ob, scene.frame_end, amp=0.3, roll=0.05, phase=1.7, period=48)
    return coll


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


class BRICK_OT_street(bpy.types.Operator):
    bl_idname = "brick.street"
    bl_label = "Build Taxi Street"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        build_street()
        return {"FINISHED"}


class BRICK_OT_taxi(bpy.types.Operator):
    bl_idname = "brick.taxi"
    bl_label = "Build Taxi Asset"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        build_taxi_asset()
        return {"FINISHED"}


class BRICK_OT_cinematic_sea(bpy.types.Operator):
    bl_idname = "brick.cinematic_sea"
    bl_label = "Build Cinematic Sea"
    bl_options = {"REGISTER", "UNDO"}
    wave_time: bpy.props.FloatProperty(name="Wave time", default=0.0)

    def execute(self, context):
        build_cinematic_sea(wave_time=self.wave_time)
        return {"FINISHED"}


class BRICK_OT_ship(bpy.types.Operator):
    bl_idname = "brick.ship"
    bl_label = "Build Research Ship Asset"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        build_ship_asset()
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
        lay.operator("brick.street", icon="AUTO")
        lay.operator("brick.taxi", icon="AUTO")
        lay.operator("brick.cinematic_sea", icon="CAMERA_DATA")
        lay.operator("brick.ship", icon="MOD_OCEAN")
        box = lay.box()
        box.label(text="Character Builder")
        for prop in ("name", "skin", "shirt", "pants", "hair", "hat", "hat_color"):
            box.prop(p, prop)
        box.operator("brick.character", icon="ADD")
        box.operator("brick.random_character", icon="FILE_REFRESH")


CLASSES = (BrickCharProps, BRICK_OT_character, BRICK_OT_random, BRICK_OT_beach, BRICK_OT_island, BRICK_OT_street, BRICK_OT_taxi, BRICK_OT_cinematic_sea, BRICK_OT_ship, BRICK_PT_panel)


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
    if "--sea" in sys.argv:
        build_cinematic_sea()
    if "--street" in sys.argv:
        build_street()
