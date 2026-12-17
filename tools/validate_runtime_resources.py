import json
import math
import re
from pathlib import Path

from port_scope import is_excluded_non_mob_item, is_excluded_texture_path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "build/generated/resources/port"
ASSETS = RES / "assets/nbport"
DATA = RES / "data/nbport"
errors = []
counts = {
    "models": 0,
    "blockstates": 0,
    "local_textures": 0,
    "spawn_egg_models": 0,
    "sound_events": 0,
    "sound_files": 0,
    "configured_features": 0,
    "placed_features": 0,
    "biomes": 0
}


def load(path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def fail(message):
    errors.append(message)


def location(value, default_namespace="nbport"):
    if not isinstance(value, str) or not value:
        return None, None
    if ":" in value:
        namespace, path = value.split(":", 1)
    else:
        namespace, path = default_namespace, value
    if not re.fullmatch(r"[a-z0-9_.-]+", namespace):
        return None, None
    if not re.fullmatch(r"[a-z0-9_./-]+", path):
        return None, None
    return namespace, path


def model_path(identifier):
    namespace, path = location(identifier)
    if namespace != "nbport":
        return None
    return ASSETS / "models" / (path + ".json")


def validate_model_file(path):
    try:
        model = load(path)
    except Exception as error:
        fail(f"Invalid model JSON {path.relative_to(RES)}: {error}")
        return
    if not isinstance(model, dict):
        fail(f"Model must be an object: {path.relative_to(RES)}")
        return

    parent = model.get("parent")
    if parent:
        namespace, parent_path = location(parent)
        if namespace == "nbport":
            target = ASSETS / "models" / (parent_path + ".json")
            if not target.is_file():
                fail(f"Model {path.relative_to(RES)} references missing parent {parent}")

    textures = model.get("textures", {})
    if not isinstance(textures, dict):
        fail(f"Model textures must be an object: {path.relative_to(RES)}")
        return

    for slot, reference in textures.items():
        if not isinstance(reference, str) or reference.startswith("#"):
            continue
        namespace, texture_name = location(reference)
        if namespace == "nbport":
            texture_file = ASSETS / "textures" / (texture_name + ".png")
            if not texture_file.is_file():
                fail(f"Model {path.relative_to(RES)} texture {slot} is missing: {reference}")
            else:
                counts["local_textures"] += 1
                try:
                    with texture_file.open("rb") as stream:
                        header = stream.read(24)
                    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
                        fail(f"Texture is not a valid PNG: {texture_file.relative_to(RES)}")
                    elif int.from_bytes(header[16:20], "big") < 1 or int.from_bytes(header[20:24], "big") < 1:
                        fail(f"Texture has invalid dimensions: {texture_file.relative_to(RES)}")
                except OSError as error:
                    fail(f"Could not read texture {texture_file.relative_to(RES)}: {error}")
        elif namespace is None:
            fail(f"Model {path.relative_to(RES)} has invalid texture resource location: {reference}")


def collect_blockstate_models(value, source):
    if isinstance(value, dict):
        model = value.get("model")
        if isinstance(model, str):
            target = model_path(model)
            if target is not None and not target.is_file():
                fail(f"Blockstate {source} references missing model {model}")
        for child in value.values():
            collect_blockstate_models(child, source)
    elif isinstance(value, list):
        for child in value:
            collect_blockstate_models(child, source)


def validate_int_provider(value, context):
    if isinstance(value, int) and not isinstance(value, bool):
        return
    if not isinstance(value, dict) or value.get("type") != "minecraft:uniform":
        fail(context + " must be an integer or a supported IntProvider object")
        return
    bounds = value.get("value")
    if not isinstance(bounds, dict):
        fail(context + ".value must be an object with min_inclusive and max_inclusive")
        return
    minimum = bounds.get("min_inclusive")
    maximum = bounds.get("max_inclusive")
    if (
        isinstance(minimum, bool) or not isinstance(minimum, int)
        or isinstance(maximum, bool) or not isinstance(maximum, int)
        or minimum > maximum
    ):
        fail(context + ".value has invalid uniform integer bounds")


def validate_placement_modifiers(placement, context):
    if not isinstance(placement, list):
        fail(context + " must be an array")
        return
    for index, modifier in enumerate(placement):
        modifier_context = context + "[" + str(index) + "]"
        if not isinstance(modifier, dict):
            fail(modifier_context + " must be an object")
            continue
        modifier_type = modifier.get("type")
        if modifier_type == "minecraft:count":
            validate_int_provider(modifier.get("count"), modifier_context + ".count")
        elif modifier_type == "minecraft:random_offset":
            validate_int_provider(modifier.get("xz_spread"), modifier_context + ".xz_spread")
            validate_int_provider(modifier.get("y_spread"), modifier_context + ".y_spread")
        elif modifier_type == "nbport:bedrock_scatter":
            validate_int_provider(modifier.get("iterations"), modifier_context + ".iterations")
            if modifier.get("coordinate_eval_order") not in {"xyz", "xzy", "yxz", "yzx", "zxy", "zyx"}:
                fail(modifier_context + " has an invalid coordinate_eval_order")
            for axis_name in ("x", "y", "z"):
                axis = modifier.get(axis_name)
                if not isinstance(axis, dict):
                    fail(modifier_context + "." + axis_name + " must be an object")
                    continue
                if axis.get("distribution") not in {
                    "fixed", "uniform", "uniform_inclusive", "gaussian",
                    "inverse_gaussian", "triangle", "fixed_grid",
                    "jittered_grid", "heightmap"
                }:
                    fail(modifier_context + "." + axis_name + " has an unsupported distribution")
                minimum = axis.get("min")
                maximum = axis.get("max")
                if (
                    isinstance(minimum, bool) or not isinstance(minimum, int)
                    or isinstance(maximum, bool) or not isinstance(maximum, int)
                    or minimum > maximum
                ):
                    fail(modifier_context + "." + axis_name + " has invalid coordinate bounds")

LOOT_FUNCTIONS_1201 = {
    "minecraft:set_count",
    "minecraft:looting_enchant",
    "minecraft:furnace_smelt"
}
LOOT_CONDITIONS_1201 = {
    "minecraft:random_chance",
    "minecraft:killed_by_player",
    "minecraft:entity_properties"
}


def collect_registered_custom_items():
    source_bp = ROOT / "nb_extracted/Naturalist Biomes Add-On BP"
    registered = set()
    for folder, pattern, root_key in (
        ("blocks", "*.block.json", "minecraft:block"),
        ("items", "*.item.json", "minecraft:item")
    ):
        for path in sorted((source_bp / folder).rglob(pattern)):
            try:
                document = load(path)
                identifier = document.get(root_key, {}).get("description", {}).get("identifier")
                if not isinstance(identifier, str) or ":" not in identifier:
                    continue
                namespace, item_path = identifier.split(":", 1)
                if namespace != "sf_biomes":
                    continue
                if folder == "items" and is_excluded_non_mob_item(item_path):
                    continue
                registered.add("nbport:" + item_path)
            except Exception as error:
                fail("Could not inspect source custom item " + str(path.relative_to(ROOT)) + ": " + str(error))

    registered.update({
        "nbport:coelacanth_bucket",
        "nbport:silverside_bucket",
        "nbport:bucket_jelly",
        "nbport:bucket_jelly_small",
        "nbport:bucket_jelly_large"
    })
    entities_path = DATA / "port_entities.json"
    if entities_path.is_file():
        try:
            entity_data = load(entities_path)
            for entity in entity_data.get("entities", []):
                if isinstance(entity, dict) and entity.get("spawn_egg") is True and isinstance(entity.get("id"), str):
                    registered.add("nbport:" + entity["id"] + "_spawn_egg")
        except Exception as error:
            fail("Could not inspect generated entity items: " + str(error))
    return registered


def validate_loot_number_provider(value, context):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return
    if not isinstance(value, dict) or value.get("type") != "minecraft:uniform":
        fail(context + " is not a supported Minecraft 1.20.1 loot number provider")
        return
    minimum = value.get("min")
    maximum = value.get("max")
    if (
        isinstance(minimum, bool) or not isinstance(minimum, (int, float))
        or isinstance(maximum, bool) or not isinstance(maximum, (int, float))
        or not math.isfinite(minimum) or not math.isfinite(maximum)
        or minimum > maximum
    ):
        fail(context + " has invalid uniform bounds")


def validate_loot_condition(condition, context):
    if not isinstance(condition, dict):
        fail(context + " must be an object")
        return
    kind = condition.get("condition")
    if kind not in LOOT_CONDITIONS_1201:
        fail(context + " uses unsupported Minecraft 1.20.1 loot condition " + str(kind))
    elif kind == "minecraft:random_chance":
        chance = condition.get("chance")
        if isinstance(chance, bool) or not isinstance(chance, (int, float)) or not math.isfinite(chance) or not 0 <= chance <= 1:
            fail(context + " has an invalid random chance")
    elif kind == "minecraft:entity_properties":
        if condition.get("entity") != "this":
            fail(context + " has an unsupported entity target")


def validate_loot_table(path, registered_custom_items):
    try:
        table = load(path)
    except Exception as error:
        fail("Invalid loot table JSON " + str(path.relative_to(RES)) + ": " + str(error))
        return
    if not isinstance(table, dict) or table.get("type") not in {"minecraft:block", "minecraft:entity", "minecraft:generic"}:
        fail("Loot table has an invalid type: " + str(path.relative_to(RES)))
        return
    pools = table.get("pools")
    if not isinstance(pools, list) or not pools:
        fail("Loot table has no pools: " + str(path.relative_to(RES)))
        return
    for pool_index, pool in enumerate(pools):
        pool_context = str(path.relative_to(RES)) + ".pools[" + str(pool_index) + "]"
        if not isinstance(pool, dict):
            fail(pool_context + " must be an object")
            continue
        validate_loot_number_provider(pool.get("rolls", 1), pool_context + ".rolls")
        for condition_index, item in enumerate(pool.get("conditions", [])):
            validate_loot_condition(item, pool_context + ".conditions[" + str(condition_index) + "]")
        entries = pool.get("entries")
        if not isinstance(entries, list) or not entries:
            fail(pool_context + " has no entries")
            continue
        for entry_index, entry in enumerate(entries):
            entry_context = pool_context + ".entries[" + str(entry_index) + "]"
            if not isinstance(entry, dict):
                fail(entry_context + " must be an object")
                continue
            entry_type = entry.get("type")
            if entry_type == "minecraft:item":
                item_name = entry.get("name")
                namespace, item_path = location(item_name, "minecraft")
                if namespace is None:
                    fail(entry_context + " has an invalid item resource location: " + str(item_name))
                elif namespace == "nbport" and "nbport:" + item_path not in registered_custom_items:
                    fail(entry_context + " references an unregistered custom item: " + str(item_name))
                elif namespace == "minecraft" and item_path == "wool":
                    fail(entry_context + " uses the legacy Bedrock item ID minecraft:wool; convert its data value to a Java 1.20.1 colored wool item")
            elif entry_type != "minecraft:empty":
                fail(entry_context + " uses unsupported Minecraft 1.20.1 loot entry type " + str(entry_type))
            for condition_index, item in enumerate(entry.get("conditions", [])):
                validate_loot_condition(item, entry_context + ".conditions[" + str(condition_index) + "]")
            for function_index, function in enumerate(entry.get("functions", [])):
                function_context = entry_context + ".functions[" + str(function_index) + "]"
                if not isinstance(function, dict):
                    fail(function_context + " must be an object")
                    continue
                kind = function.get("function")
                if kind not in LOOT_FUNCTIONS_1201:
                    fail(function_context + " uses unsupported Minecraft 1.20.1 loot function " + str(kind))
                    continue
                if kind in {"minecraft:set_count", "minecraft:looting_enchant"}:
                    validate_loot_number_provider(function.get("count", 1), function_context + ".count")
                if kind == "minecraft:looting_enchant":
                    limit = function.get("limit", 0)
                    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
                        fail(function_context + " has an invalid looting limit")
                for condition_index, item in enumerate(function.get("conditions", [])):
                    validate_loot_condition(item, function_context + ".conditions[" + str(condition_index) + "]")


def validate_inline_feature(feature, context):
    if not isinstance(feature, dict):
        fail(f"{context} must contain an inline configured-feature object, not a registry-name string")
        return
    feature_type = feature.get("type")
    configuration = feature.get("config", {})
    if not isinstance(feature_type, str) or not isinstance(configuration, dict):
        fail(f"{context} is missing a valid feature type/configuration")
        return

    if feature_type == "nbport:search_feature":
        validate_inline_feature(configuration.get("feature"), context + ".config.feature")
    elif feature_type in {"nbport:aggregate_feature", "nbport:sequence_feature"}:
        child_key = "features" if feature_type == "nbport:aggregate_feature" else "steps"
        children = configuration.get(child_key)
        if not isinstance(children, list) or not children:
            fail(f"{context} has no nested {child_key} list")
            return
        for index, child in enumerate(children):
            if not isinstance(child, dict):
                fail(f"{context}.config.{child_key}[{index}] must be a PlacedFeature object")
                continue
            validate_inline_feature(child.get("feature"), f"{context}.config.{child_key}[{index}].feature")
            validate_placement_modifiers(
                child.get("placement"),
                context + ".config." + child_key + "[" + str(index) + "].placement"
            )
    elif feature_type == "nbport:weighted_random_feature":
        children = configuration.get("features")
        if not isinstance(children, list) or not children:
            fail(f"{context} has no weighted feature list")
            return
        for index, child in enumerate(children):
            if not isinstance(child, dict):
                fail(f"{context}.config.features[{index}] must be an object")
                continue
            placed = child.get("feature")
            if not isinstance(placed, dict) or "feature" not in placed:
                fail(f"{context}.config.features[{index}].feature must be a PlacedFeature object")
                continue
            validate_inline_feature(placed.get("feature"), f"{context}.config.features[{index}].feature.feature")
            validate_placement_modifiers(
                placed.get("placement"),
                context + ".config.features[" + str(index) + "].feature.placement"
            )
            weight = child.get("weight")
            if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight) or weight <= 0:
                fail(f"{context}.config.features[{index}] has an invalid weight")


def main():
    model_files = sorted((ASSETS / "models").rglob("*.json"))
    blockstate_files = sorted((ASSETS / "blockstates").rglob("*.json"))
    for path in model_files:
        validate_model_file(path)
    counts["models"] = len(model_files)

    item_model_root = ASSETS / "models/item"
    if item_model_root.is_dir():
        for path in item_model_root.rglob("*.json"):
            item_id = path.relative_to(item_model_root).as_posix().removesuffix(".json")
            if is_excluded_non_mob_item(item_id):
                fail(f"Out-of-scope utility item model was generated: {item_id}")

    texture_root = ASSETS / "textures"
    if texture_root.is_dir():
        for path in texture_root.rglob("*.png"):
            if is_excluded_texture_path(path.relative_to(texture_root)):
                fail(f"Out-of-scope utility or excluded effect texture was copied: {path.relative_to(texture_root)}")
    counts["blockstates"] = len(blockstate_files)

    for path in blockstate_files:
        try:
            collect_blockstate_models(load(path), path.relative_to(RES))
        except Exception as error:
            fail(f"Invalid blockstate JSON {path.relative_to(RES)}: {error}")

    entity_data_path = DATA / "port_entities.json"
    if not entity_data_path.is_file():
        fail("Missing generated data/nbport/port_entities.json")
    else:
        entity_data = load(entity_data_path)
        for entity in entity_data.get("entities", []):
            if not isinstance(entity, dict) or entity.get("spawn_egg") is not True:
                continue
            entity_id = entity.get("id")
            egg_model = ASSETS / "models/item" / (str(entity_id) + "_spawn_egg.json")
            if not egg_model.is_file():
                fail(f"Entity {entity_id} has no spawn-egg item model")
            else:
                counts["spawn_egg_models"] += 1

    sounds_path = ASSETS / "sounds.json"
    source_assets = ROOT / "src/main/resources/assets/nbport"
    sound_roots = [ASSETS / "sounds", source_assets / "sounds"]
    if not sounds_path.is_file():
        fail("Missing generated assets/nbport/sounds.json")
    else:
        sound_data = load(sounds_path)
        sound_files = {
            path.relative_to(sound_root).as_posix().removesuffix(".ogg")
            for sound_root in sound_roots if sound_root.is_dir()
            for path in sound_root.rglob("*.ogg")
        }
        counts["sound_events"] = len(sound_data)
        for event, definition in sound_data.items():
            if ":" in event:
                fail(f"Sound event key must not include a namespace inside sounds.json: {event}")
            if not re.fullmatch(r"[a-z0-9_./-]+", event):
                fail(f"Invalid SoundEvent resource location path: {event}")
            entries = definition.get("sounds", []) if isinstance(definition, dict) else []
            if not isinstance(entries, list) or not entries:
                fail(f"Sound event has no sound entries: {event}")
                continue
            for index, entry in enumerate(entries):
                if not isinstance(entry, dict):
                    fail(f"Sound event {event} entry {index} must be an object")
                    continue
                namespace, sound_name = location(entry.get("name"))
                if namespace == "nbport":
                    sound_path = next(
                        (root / (sound_name + ".ogg") for root in sound_roots
                         if (root / (sound_name + ".ogg")).is_file()),
                        None
                    )
                    if sound_name not in sound_files or sound_path is None:
                        fail(f"Sound event {event} references missing OGG: {sound_name}")
                    else:
                        counts["sound_files"] += 1
                        try:
                            with sound_path.open("rb") as stream:
                                signature = stream.read(4)
                            if signature != b"OggS":
                                fail(f"Sound file is not a valid OGG stream: {sound_path}")
                        except OSError as error:
                            fail(f"Could not read sound file {sound_path}: {error}")
                elif namespace is None:
                    fail(f"Sound event {event} has invalid sound location: {entry.get('name')}")
                for numeric in ("volume", "pitch", "weight"):
                    value = entry.get(numeric)
                    if value is not None and (
                        isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value) or (numeric == "pitch" and value <= 0)
                        or (numeric == "weight" and value <= 0)
                    ):
                        fail(f"Sound event {event} has invalid {numeric}: {value}")

    sound_registry_java = ROOT / "build/generated/sources/port/java/dev/xine/nbport/registry/GeneratedNaturalistSounds.java"
    if sound_registry_java.is_file():
        java_source = sound_registry_java.read_text(encoding="utf-8")
        for event_path in re.findall(r'SOUND_EVENTS\.register\("([^"]+)"', java_source):
            if not re.fullmatch(r"[a-z0-9_./-]+", event_path):
                fail(f"Generated SoundEvent registry contains an invalid ID: {event_path}")

    configured_dir = DATA / "worldgen/configured_feature"
    placed_dir = DATA / "worldgen/placed_feature"
    configured_files = sorted(configured_dir.glob("*.json"))
    placed_files = sorted(placed_dir.glob("*.json"))
    counts["configured_features"] = len(configured_files)
    counts["placed_features"] = len(placed_files)

    for path in configured_files:
        try:
            configured = load(path)
            feature_type = configured.get("type")
            configuration = configured.get("config", {})
            context = str(path.relative_to(RES))
            if feature_type == "nbport:search_feature":
                validate_inline_feature(configuration.get("feature"), context + ".config.feature")
            elif feature_type in {"nbport:aggregate_feature", "nbport:sequence_feature", "nbport:weighted_random_feature"}:
                validate_inline_feature(configured, context)
        except Exception as error:
            fail(f"Invalid configured feature {path.relative_to(RES)}: {error}")

    for path in placed_files:
        try:
            placed = load(path)
            feature = placed.get("feature")
            if not isinstance(feature, str):
                fail(f"Placed feature {path.name} must reference a configured feature by registered ID")
            else:
                namespace, feature_name = location(feature)
                if namespace == "nbport" and not (configured_dir / (feature_name + ".json")).is_file():
                    fail(f"Placed feature {path.name} references missing configured feature {feature}")
            validate_placement_modifiers(placed.get("placement"), "Placed feature " + path.name + ".placement")
        except Exception as error:
            fail(f"Invalid placed feature {path.relative_to(RES)}: {error}")

    loot_dir = DATA / "loot_tables"
    loot_files = sorted(loot_dir.rglob("*.json")) if loot_dir.is_dir() else []
    counts["loot_tables"] = len(loot_files)
    registered_custom_items = collect_registered_custom_items()
    for loot_path in loot_files:
        validate_loot_table(loot_path, registered_custom_items)

    biome_dir = DATA / "worldgen/biome"
    biome_files = sorted(biome_dir.glob("*.json"))
    counts["biomes"] = len(biome_files)
    if len(biome_files) < 26:
        fail(f"Expected all 26 Naturalist biomes, found {len(biome_files)}")
    for path in biome_files:
        try:
            biome = load(path)
            features = biome.get("features", [])
            if not isinstance(features, list) or len(features) != 11:
                fail(f"Biome {path.name} must contain 11 feature-generation steps")
                continue
            for step_index, step in enumerate(features):
                if not isinstance(step, list):
                    fail(f"Biome {path.name} generation step {step_index} is not an array")
                    continue
                for feature in step:
                    namespace, feature_name = location(feature)
                    if namespace == "nbport" and not (placed_dir / (feature_name + ".json")).is_file():
                        fail(f"Biome {path.name} references missing placed feature {feature}")
                    elif namespace is None:
                        fail(f"Biome {path.name} has invalid placed-feature reference: {feature}")
        except Exception as error:
            fail(f"Invalid biome JSON {path.relative_to(RES)}: {error}")

    report = {**counts, "errors": errors}
    report_path = RES / "nbport_runtime_resource_validation_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
