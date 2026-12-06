"""Tests for brick_beach.py. Needs Blender's Python module:

    pip install bpy pytest        (bpy needs Python 3.11)
    pytest tools/blender/tests

Set BRICK_SCRIPT=/path/to/brick_beach.py to test another copy of the script.
"""

import importlib.util
import math
import os
from collections import Counter

import bpy
import pytest

SCRIPT = os.environ.get("BRICK_SCRIPT", os.path.join(os.path.dirname(__file__), "..", "brick_beach.py"))
STUD_FACES = 14  # 12 sides + 2 caps
BOX_FACES = 6


@pytest.fixture
def bb():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    spec = importlib.util.spec_from_file_location("brick_beach", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def faces_per_material(ob):
    return {ob.data.materials[i].name: n for i, n in Counter(p.material_index for p in ob.data.polygons).items()}


def test_each_brick_keeps_its_own_color(bb):
    """Regression: brick bodies used to get the first color used in the mesh."""
    b = bb.Builder()
    brown, green = bb.get_mat((0.25, 0.12, 0.04, 1)), bb.get_mat((0.06, 0.38, 0.04, 1))
    b.box(0, 0, 0, 1, 1, 1, brown, studs=False)   # trunk
    b.box(-1, 0, 1, 3, 1, 1, green, studs=True)   # leaves, like a tree canopy
    b.box(0, -1, 1, 1, 3, 1, green, studs=True)   # (bug needed 2+ studded bricks)
    ob = b.finish("T", bpy.context.scene.collection)
    counts = faces_per_material(ob)
    assert counts[brown.name] == BOX_FACES
    assert counts[green.name] == 2 * (BOX_FACES + 3 * STUD_FACES)


def test_brick_gets_one_stud_per_cell(bb):
    b = bb.Builder()
    b.box(0, 0, 0, 2, 3, bb.BRICK, bb.get_mat(bb.COL["red"]))
    ob = b.finish("T", bpy.context.scene.collection)
    assert len(ob.data.polygons) == BOX_FACES + 6 * STUD_FACES


def test_brick_without_studs_is_a_plain_box(bb):
    b = bb.Builder()
    b.box(0, 0, 0, 4, 4, bb.PLATE, bb.get_mat(bb.COL["red"]), studs=False)
    ob = b.finish("T", bpy.context.scene.collection)
    assert len(ob.data.polygons) == BOX_FACES


def test_same_color_reuses_one_material(bb):
    assert bb.get_mat((0.5, 0.2, 0.1, 1)) is bb.get_mat((0.5, 0.2, 0.1, 1))


@pytest.mark.parametrize("hat", ["NONE", "CAP", "TOP", "CROWN", "BUCKET"])
def test_character_builds_with_every_hat(bb, hat):
    ob = bb.build_character("Buddy", (0, 0, 0), bb.SKINS[0], bb.COL["teal"], bb.COL["blue"],
                            bb.COL["brown"], hat, bb.COL["red"])
    top = max(v.co.z for v in ob.data.vertices)
    assert 8.4 < top < 12, "head plus hat should sit about 8.4–12 units tall"
    assert len(ob.data.materials) >= 5


def test_taxi_asset_has_taxi_letters_on_both_sides(bb):
    ob = bb.build_taxi_asset()
    letters = [c for c in ob.children if c.name.startswith("TaxiLetters")]
    assert len(letters) == 2
    assert all(len(c.data.polygons) > 0 for c in letters)


def test_taxi_asset_is_centered_on_origin(bb):
    ob = bb.build_taxi_asset()
    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    assert math.isclose((min(xs) + max(xs)) / 2, 0, abs_tol=0.3)
    assert math.isclose((min(ys) + max(ys)) / 2, 0, abs_tol=0.3)
    assert min(v.co.z for v in ob.data.vertices) >= -0.01, "wheels must not sink below the ground"


def test_taxi_asset_exports_a_glb(bb, tmp_path):
    path = tmp_path / "taxi.glb"
    bb.build_taxi_asset(str(path))
    assert path.exists() and path.stat().st_size > 10_000


def test_street_scene_has_set_pieces_and_camera(bb):
    bb.build_street()
    coll = bpy.data.collections["Brick Street"]
    names = {o.name for o in coll.objects}
    assert {"Street", "Backdrop", "StreetCam", "StreetLight"} <= names
    assert bpy.context.scene.camera.name == "StreetCam"


def test_rebuilding_street_replaces_old_objects(bb):
    bb.build_street()
    bb.build_street()
    names = [o.name for o in bpy.data.collections["Brick Street"].objects]
    assert names.count("Street") == 1


# ---- interface contract ----
def test_unknown_hat_is_rejected_with_the_allowed_list(bb):
    with pytest.raises(ValueError, match="CAP"):
        bb.build_character("Oops", hat="tophat")


def test_character_needs_only_a_name(bb):
    ob = bb.build_character("Default Buddy")
    assert tuple(ob.location) == (0, 0, 0)


def test_three_value_colors_are_accepted(bb):
    m = bb.get_mat((0.1, 0.2, 0.3))
    assert tuple(m.diffuse_color) == pytest.approx((0.1, 0.2, 0.3, 1.0))


@pytest.mark.parametrize("bad", [(1, 0), (0.5, 0.5, 2.0), "red", (0, 0, 0, 1, 1)])
def test_bad_colors_are_rejected(bb, bad):
    with pytest.raises(ValueError, match="color"):
        bb.get_mat(bad)


def test_scene_builders_return_their_collection(bb):
    assert bb.build_street().name == "Brick Street"


# ---- cinematic sea ----
def test_cinematic_sea_builds_sea_clouds_sun_and_camera(bb):
    coll = bb.build_cinematic_sea(size=0.15)
    names = {o.name for o in coll.objects}
    assert {"Brick Sea", "Brick Clouds", "Brick Sun"} <= names
    assert bpy.context.scene.camera is not None


def _sea_instances():
    dg = bpy.context.evaluated_depsgraph_get()
    return [(i.object.original.name, round(i.matrix_world.translation.z, 3), round(i.matrix_world.translation.x, 1),
             round(i.matrix_world.translation.y, 1)) for i in dg.object_instances if i.is_instance]


def test_cinematic_sea_has_smooth_tiles_and_studded_crests(bb):
    bb.build_cinematic_sea(size=0.15)
    names = [n for n, *_ in _sea_instances()]
    tiles = sum(n.startswith("SeaTile") for n in names)
    crests = sum(n.startswith("SeaCrest") for n in names)
    assert crests > 0, "crest bricks with studs should appear on the waves"
    assert tiles > crests, "most of the sea is smooth tiles"


def test_waves_move_when_the_animation_plays(bb):
    bb.build_cinematic_sea(size=0.15)
    scene = bpy.context.scene
    scene.frame_set(1)
    first = sorted(_sea_instances())
    scene.frame_set(40)
    later = sorted(_sea_instances())
    assert first != later, "the wave crests should move between frames"
    assert scene.frame_end > scene.frame_start


def test_wave_time_moves_the_waves(bb):
    a = [bb.wave_h(x, y, 0.0) for x in range(5) for y in range(5)]
    b = [bb.wave_h(x, y, 1.0) for x in range(5) for y in range(5)]
    assert a != b


def test_material_roughness_can_be_set(bb):
    m = bb.get_mat((0.1, 0.2, 0.7), rough=0.12)
    assert m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value == pytest.approx(0.12)


# ---- research ship ----
def test_ship_asset_builds_ship_and_dinghy(bb, tmp_path):
    ship, dinghy = bb.build_ship_asset(str(tmp_path / "ship.glb"))
    assert len(ship.data.polygons) > 500 and len(dinghy.data.polygons) > 50
    assert (tmp_path / "ship.glb").stat().st_size > 10_000
    top = max(v.co.z for v in ship.data.vertices)
    bottom = min(v.co.z for v in ship.data.vertices)
    assert bottom < 0 < top, "hull should sit partly below the waterline"


def test_ship_bobs_on_the_cinematic_sea(bb):
    coll = bb.build_cinematic_sea(size=0.15)
    ship = coll.objects["Research Ship"]
    scene = bpy.context.scene
    scene.frame_set(1)
    z1 = ship.matrix_world.translation.z
    scene.frame_set(19)
    assert ship.matrix_world.translation.z != pytest.approx(z1)
