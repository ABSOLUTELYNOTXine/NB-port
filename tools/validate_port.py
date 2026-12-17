import gzip
import json
import math
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted/Naturalist Biomes Add-On BP"
RP = ROOT / "nb_extracted/Naturalist Biomes Add-On RP"
RES = ROOT / "build/generated/resources/port"
SRC_RES = ROOT / "src/main/resources/assets/nbport"


def load(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def check(condition, message, errors):
    if not condition:
        errors.append(message)




class JavaNbtReader:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def read(self, size):
        end = self.offset + size
        if size < 0 or end > len(self.data):
            raise ValueError(f"Unexpected end of Java NBT at byte {self.offset}")
        result = self.data[self.offset:end]
        self.offset = end
        return result

    def u8(self):
        return self.read(1)[0]

    def i32(self):
        return struct.unpack(">i", self.read(4))[0]

    def string(self):
        length = struct.unpack(">H", self.read(2))[0]
        return self.read(length).decode("utf-8")

    def skip_payload(self, tag_type, depth=0):
        if depth > 512:
            raise ValueError("Java NBT nesting exceeds 512 levels")
        if tag_type == 1:
            self.read(1)
        elif tag_type == 2:
            self.read(2)
        elif tag_type == 3 or tag_type == 5:
            self.read(4)
        elif tag_type == 4 or tag_type == 6:
            self.read(8)
        elif tag_type == 7:
            length = self.i32()
            if length < 0:
                raise ValueError("Negative Java NBT byte-array length")
            self.read(length)
        elif tag_type == 8:
            self.string()
        elif tag_type == 9:
            element_type = self.u8()
            length = self.i32()
            if length < 0:
                raise ValueError("Negative Java NBT list length")
            for _ in range(length):
                self.skip_payload(element_type, depth + 1)
        elif tag_type == 10:
            while True:
                child_type = self.u8()
                if child_type == 0:
                    break
                self.string()
                self.skip_payload(child_type, depth + 1)
        elif tag_type == 11:
            length = self.i32()
            if length < 0:
                raise ValueError("Negative Java NBT int-array length")
            self.read(length * 4)
        elif tag_type == 12:
            length = self.i32()
            if length < 0:
                raise ValueError("Negative Java NBT long-array length")
            self.read(length * 8)
        else:
            raise ValueError(f"Invalid Java NBT tag type {tag_type}")

    def read_int_list(self):
        element_type = self.u8()
        length = self.i32()
        if element_type != 3 or length < 0:
            raise ValueError("Expected a list of Java NBT ints")
        return [self.i32() for _ in range(length)]

    def validate_compound_list(self, element_type, length, size, palette_size, kind):
        if element_type != 10 or length < 0:
            raise ValueError(f"Expected a compound list for Java structure {kind}")
        block_count = 0
        for _ in range(length):
            if kind == "blocks":
                position = None
                state = None
                while True:
                    tag_type = self.u8()
                    if tag_type == 0:
                        break
                    name = self.string()
                    if name == "pos" and tag_type == 9:
                        position = self.read_int_list()
                    elif name == "state" and tag_type == 3:
                        state = self.i32()
                    else:
                        self.skip_payload(tag_type, 1)
                if position is None or len(position) != 3 or state is None:
                    raise ValueError("A Java structure block is missing pos or state")
                x, y, z = position
                sx, sy, sz = size
                if not (0 <= x < sx and 0 <= y < sy and 0 <= z < sz):
                    raise ValueError(f"Structure block position {position} is outside size {size}")
                if not (0 <= state < palette_size):
                    raise ValueError(f"Structure block palette index {state} is outside palette size {palette_size}")
                block_count += 1
            else:
                self.skip_payload(10, 1)
        return block_count


def validate_java_structure(path):
    with gzip.open(path, "rb") as stream:
        reader = JavaNbtReader(stream.read())
    root_type = reader.u8()
    if root_type != 10:
        raise ValueError("Java structure root must be a compound")
    reader.string()
    data_version = None
    size = None
    palette_size = None
    block_count = None
    while True:
        tag_type = reader.u8()
        if tag_type == 0:
            break
        name = reader.string()
        if name == "DataVersion" and tag_type == 3:
            data_version = reader.i32()
        elif name == "size" and tag_type == 9:
            size = reader.read_int_list()
        elif name == "palette" and tag_type == 9:
            element_type = reader.u8()
            palette_size = reader.i32()
            if element_type != 10 or palette_size <= 0:
                raise ValueError("Java structure palette must be a non-empty compound list")
            for _ in range(palette_size):
                reader.skip_payload(10, 1)
        elif name == "blocks" and tag_type == 9:
            element_type = reader.u8()
            block_list_size = reader.i32()
            if size is None or palette_size is None:
                raise ValueError("Java structure blocks appear before size or palette")
            block_count = reader.validate_compound_list(element_type, block_list_size, size, palette_size, "blocks")
        elif name == "entities" and tag_type == 9:
            element_type = reader.u8()
            entity_count = reader.i32()
            if element_type != 10 or entity_count < 0:
                raise ValueError("Java structure entities must be a compound list")
            for _ in range(entity_count):
                reader.skip_payload(10, 1)
        else:
            reader.skip_payload(tag_type, 1)

    if data_version != 3465:
        raise ValueError(f"Unexpected Java structure DataVersion: {data_version}")
    if not isinstance(size, list) or len(size) != 3 or min(size) <= 0:
        raise ValueError(f"Invalid Java structure size: {size}")
    if palette_size is None or block_count is None:
        raise ValueError("Java structure is missing palette or blocks")
    if reader.offset != len(reader.data):
        raise ValueError("Unexpected trailing bytes in Java structure NBT")
    return {"size": size, "palette_size": palette_size, "block_count": block_count}


def contains_null(value):
    if value is None:
        return True
    if isinstance(value, dict):
        return any(contains_null(child) for child in value.values())
    if isinstance(value, list):
        return any(contains_null(child) for child in value)
    return False


def validate_placed_feature(value, label, configured_dir, errors):
    check(isinstance(value, dict), f"{label} must be a PlacedFeature object", errors)
    if not isinstance(value, dict):
        return
    feature = value.get("feature")
    check(isinstance(feature, str) and bool(feature),
          f"{label} must contain a configured feature identifier", errors)
    if isinstance(feature, str) and feature.startswith("nbport:"):
        name = feature.split(":", 1)[1]
        check((configured_dir / (name + ".json")).is_file(),
              f"{label} refers to missing configured feature {feature}", errors)
    placement = value.get("placement")
    check(isinstance(placement, list), f"{label}.placement must be an array", errors)
    if isinstance(placement, list):
        for index, modifier in enumerate(placement):
            modifier_label = f"{label}.placement[{index}]"
            check(isinstance(modifier, dict), f"{modifier_label} must be an object", errors)
            if isinstance(modifier, dict):
                check(isinstance(modifier.get("type"), str) and bool(modifier.get("type")),
                      f"{modifier_label} has no placement modifier type", errors)
                check(not contains_null(modifier),
                      f"{modifier_label} contains a null value that cannot be decoded", errors)


def validate_inline_placed_feature(value, label, errors):
    check(isinstance(value, dict), f"{label} must be a PlacedFeature object", errors)
    if not isinstance(value, dict):
        return
    feature = value.get("feature")
    validate_inline_configured_feature(feature, label + ".feature", errors)
    placement = value.get("placement")
    check(isinstance(placement, list), f"{label}.placement must be an array", errors)
    if isinstance(placement, list):
        for index, modifier in enumerate(placement):
            modifier_label = f"{label}.placement[{index}]"
            check(isinstance(modifier, dict), f"{modifier_label} must be an object", errors)
            if isinstance(modifier, dict):
                check(isinstance(modifier.get("type"), str) and bool(modifier.get("type")),
                      f"{modifier_label} has no placement modifier type", errors)
                check(not contains_null(modifier),
                      f"{modifier_label} contains a null value that cannot be decoded", errors)


def validate_inline_configured_feature(data, label, errors):
    check(isinstance(data, dict), f"{label} must be an inline ConfiguredFeature object", errors)
    if not isinstance(data, dict):
        return
    feature_type = data.get("type")
    config = data.get("config")
    check(isinstance(feature_type, str) and bool(feature_type),
          f"{label} has no feature type", errors)
    check(isinstance(config, dict), f"{label}.config must be an object", errors)
    check(not contains_null(data), f"{label} contains a null value that cannot be decoded", errors)
    if not isinstance(config, dict):
        return

    if feature_type in {"nbport:aggregate_feature", "nbport:sequence_feature"}:
        field = "features" if feature_type == "nbport:aggregate_feature" else "steps"
        entries = config.get(field)
        check(isinstance(entries, list) and bool(entries),
              f"{label} must contain a non-empty {field} array", errors)
        if isinstance(entries, list):
            for index, entry in enumerate(entries):
                validate_inline_placed_feature(entry, f"{label}.{field}[{index}]", errors)

    elif feature_type == "nbport:weighted_random_feature":
        entries = config.get("features")
        check(isinstance(entries, list) and bool(entries),
              f"{label} must contain a non-empty weighted features array", errors)
        if isinstance(entries, list):
            for index, entry in enumerate(entries):
                entry_label = f"{label}.features[{index}]"
                check(isinstance(entry, dict), f"{entry_label} must be an object", errors)
                if not isinstance(entry, dict):
                    continue
                validate_inline_placed_feature(entry.get("feature"), entry_label + ".feature", errors)
                weight = entry.get("weight")
                check(
                    isinstance(weight, (int, float)) and not isinstance(weight, bool)
                    and math.isfinite(weight) and weight > 0,
                    f"{entry_label}.weight must be a finite positive number",
                    errors
                )

    elif feature_type == "nbport:search_feature":
        validate_inline_configured_feature(config.get("feature"), label + ".config.feature", errors)


def validate_configured_feature(path, configured_dir, errors):
    data = load(path)
    label = path.name
    check(isinstance(data, dict), f"Configured feature {label} must be an object", errors)
    if not isinstance(data, dict):
        return
    feature_type = data.get("type")
    check(isinstance(feature_type, str) and bool(feature_type),
          f"Configured feature {label} has no feature type", errors)
    check(isinstance(data.get("config"), dict),
          f"Configured feature {label} config must be an object", errors)
    check(not contains_null(data),
          f"Configured feature {label} contains a null value that cannot be decoded", errors)

    if feature_type in {
        "nbport:aggregate_feature",
        "nbport:sequence_feature",
        "nbport:weighted_random_feature",
        "nbport:search_feature"
    }:
        validate_inline_configured_feature(data, "Configured feature " + label, errors)


def main():
    errors, warnings = [], []
    generated_json = list(RES.rglob("*.json"))
    for path in generated_json:
        try:
            load(path)
        except Exception as error:
            errors.append(f"Invalid generated JSON {path.relative_to(RES)}: {error}")

    source_biomes = sorted((BP / "biomes").rglob("*.biome.json"))
    for path in source_biomes:
        name = path.name.removesuffix(".biome.json")
        check((RES / "data/nbport/worldgen/biome" / (name + ".json")).exists(),
              f"Missing Java biome: {name}", errors)

    source_blocks = sorted((BP / "blocks").rglob("*.block.json"))
    source_items = sorted((BP / "items").rglob("*.item.json"))
    source_recipes = sorted((BP / "recipes").rglob("*.recipe.json"))
    source_loot = sorted((BP / "loot_tables").rglob("*.json"))
    source_features = sorted((BP / "features").rglob("*.json"))
    source_rules = sorted((BP / "feature_rules").rglob("*.json"))

    source_structures = sorted((BP / "structures").rglob("*.mcstructure"))
    structure_report_path = RES / "nbport_structure_conversion_report.json"
    structure_report = {}
    if structure_report_path.exists():
        structure_report = load(structure_report_path)
        converted_structures = structure_report.get("converted_structures", 0)
        failed_structures = structure_report.get("failed_structures", 0)
        missing_structure_references = structure_report.get("missing_structure_references", [])
        duplicate_structure_ids = structure_report.get("duplicate_structure_ids", {})
        generated_structures = list((RES / "data/nbport/structures").rglob("*.nbt"))
        check(structure_report.get("source_structure_files") == len(source_structures),
              f"Structure report source count mismatch: expected {len(source_structures)}, found {structure_report.get('source_structure_files')}", errors)
        check(converted_structures == len(generated_structures),
              f"Structure output count mismatch: report says {converted_structures}, found {len(generated_structures)}", errors)
        check(failed_structures == 0, f"Structure converter failed to convert {failed_structures} source structures", errors)
        check(not missing_structure_references,
              f"Structure feature references unresolved: {len(missing_structure_references)}", errors)
        check(not duplicate_structure_ids,
              f"Duplicate structure identifiers: {len(duplicate_structure_ids)}", errors)
        java_nbt_errors = []
        java_nbt_blocks = 0
        java_nbt_palette_entries = 0
        for structure_path in generated_structures:
            try:
                structure_info = validate_java_structure(structure_path)
                java_nbt_blocks += structure_info["block_count"]
                java_nbt_palette_entries += structure_info["palette_size"]
            except Exception as error:
                java_nbt_errors.append(f"{structure_path.relative_to(RES)}: {error}")
        check(not java_nbt_errors,
              f"Invalid Java structure NBT files: {len(java_nbt_errors)}; first: {java_nbt_errors[0] if java_nbt_errors else ''}", errors)
    else:
        generated_structures = []
        errors.append("Missing structure conversion report: nbport_structure_conversion_report.json")

    source_entities = sorted((BP / "entities").rglob("*.behavior.json"))
    entity_report_path = RES / "data/nbport/nbport_entity_conversion_report.json"
    entity_data_path = RES / "data/nbport/port_entities.json"
    converted_entities = []
    entity_skipped_count = 0

    if entity_report_path.exists():
        entity_report = load(entity_report_path)
        check(entity_data_path.exists(), "Missing generated data/nbport/port_entities.json", errors)
        if entity_data_path.exists():
            entity_data = load(entity_data_path)
            raw_entities = entity_data.get("entities", [])
            if isinstance(raw_entities, list):
                converted_entities = raw_entities
            else:
                errors.append("Generated port_entities.json must contain an entities array")

        reported_source_count = entity_report.get("source_behavior_entity_files")
        reported_converted_count = entity_report.get("converted_living_entities")
        skipped_entities = entity_report.get("skipped", {})
        if not isinstance(skipped_entities, dict):
            errors.append("Entity conversion report skipped field must be an object")
            skipped_entities = {}
        entity_skipped_count = len(skipped_entities)

        check(reported_source_count == len(source_entities),
              f"Entity report source count mismatch: expected {len(source_entities)}, found {reported_source_count}", errors)
        check(reported_converted_count == len(converted_entities),
              f"Entity report conversion count mismatch: report says {reported_converted_count}, metadata contains {len(converted_entities)}", errors)
        check(reported_source_count == len(converted_entities) + entity_skipped_count,
              "Entity conversion report does not account for every source behavior definition", errors)

        entity_ids = [entry.get("id") for entry in converted_entities if isinstance(entry, dict)]
        check(len(entity_ids) == len(converted_entities),
              "Generated entity metadata contains a non-object entry", errors)
        check(len(entity_ids) == len(set(entity_ids)),
              "Generated entity metadata contains duplicate entity IDs", errors)

        generated_entity_source = (
            ROOT / "build/generated/sources/port/java/dev/xine/nbport/registry/GeneratedNaturalistEntities.java"
        )
        generated_entity_java = generated_entity_source.read_text(encoding="utf-8") if generated_entity_source.exists() else ""
        for entry in converted_entities:
            if not isinstance(entry, dict):
                continue
            entity_id = entry.get("id", "<unknown>")
            model = entry.get("model")
            baby_model = entry.get("baby_model")
            animation = entry.get("animation")
            model_paths = [model, baby_model] + list(entry.get("geometry_variants", {}).values())
            for model_path in filter(lambda value: isinstance(value, str), model_paths):
                check((RES / "assets/nbport" / model_path).is_file(),
                      f"Entity {entity_id} references missing model asset {model_path}", errors)
            if not isinstance(model, str):
                errors.append(f"Entity {entity_id} has no model asset path")

            texture_paths = [
                entry.get("texture"),
                entry.get("baby_texture"),
                *entry.get("texture_variants", {}).values()
            ]
            for texture_path in filter(lambda value: isinstance(value, str), texture_paths):
                texture_file = RES / "assets/nbport/textures" / (texture_path.removesuffix(".png") + ".png")
                check(texture_file.is_file(),
                      f"Entity {entity_id} references missing texture asset {texture_path}", errors)
            if not isinstance(entry.get("texture"), str):
                errors.append(f"Entity {entity_id} has no primary texture path")

            if isinstance(animation, str):
                animation_file = RES / "assets/nbport" / animation
                check(animation_file.is_file(),
                      f"Entity {entity_id} references missing animation asset {animation}", errors)
                if animation_file.is_file():
                    try:
                        animation_names = set(load(animation_file).get("animations", {}))
                        for alias, animation_name in entry.get("animation_aliases", {}).items():
                            check(animation_name in animation_names,
                                  f"Entity {entity_id} animation alias {alias} points to missing animation {animation_name}", errors)
                    except Exception as error:
                        errors.append(f"Entity {entity_id} animation file cannot be read: {error}")
            else:
                errors.append(f"Entity {entity_id} has no animation asset path")

        for entry in converted_entities:
            if not isinstance(entry, dict):
                continue
            entity_id = entry.get("id", "<unknown>")
            check(
                f'new NaturalistMobDefinition("{entity_id}",' in generated_entity_java,
                f"Entity {entity_id} has no generated Forge registration entry",
                errors
            )

        if any(entry.get("spawn_egg") for entry in converted_entities if isinstance(entry, dict)):
            check(
                "ForgeSpawnEggItem" in generated_entity_java
                and 'ITEMS.register(id + "_spawn_egg"' in generated_entity_java
                and "if (definition.spawnEgg())" in generated_entity_java,
                "Source spawn eggs exist but the generated Forge egg registration path is missing",
                errors
            )
        for entry in converted_entities:
            if not isinstance(entry, dict) or entry.get("spawn_egg") is not True:
                continue
            egg_id = entry.get("id", "<unknown>") + "_spawn_egg"
            egg_model_path = RES / "assets/nbport/models/item" / (egg_id + ".json")
            check(egg_model_path.is_file(),
                  f"Spawn egg {egg_id} has no generated item model", errors)
            if egg_model_path.is_file():
                egg_model = load(egg_model_path)
                check(egg_model.get("parent") == "minecraft:item/template_spawn_egg",
                      f"Spawn egg {egg_id} has an invalid item model parent", errors)

        required_bucket_items = (
            "coelacanth_bucket",
            "silverside_bucket",
            "bucket_jelly",
            "bucket_jelly_small",
            "bucket_jelly_large"
        )
        for bucket_item in required_bucket_items:
            check(
                f'registerBucket("{bucket_item}"' in generated_entity_java,
                f"Missing Naturalist entity bucket item registration: {bucket_item}",
                errors
            )

        mob_runtime_path = ROOT / "src/main/java/dev/xine/nbport/entity/NaturalistMob.java"
        mob_runtime = mob_runtime_path.read_text(encoding="utf-8") if mob_runtime_path.exists() else ""
        check(
            'if ("jelly".equals(this.definition.id()))' in mob_runtime and "causeFallDamage" in mob_runtime,
            "Jelly's source fall-damage immunity is missing from the Forge mob runtime",
            errors
        )

        check(generated_entity_source.is_file(),
              "Missing generated Java entity registry source", errors)
        spawn_report_path = RES / "nbport_spawn_conversion_report.json"
        check(spawn_report_path.is_file(), "Missing spawn conversion report", errors)
        if spawn_report_path.is_file():
            spawn_report = load(spawn_report_path)
            managed_ids = set(spawn_report.get("managed_entity_ids", []))
            converted_ids = set(entity_ids)
            check(converted_ids.issubset(managed_ids),
                  "Living entities missing source-driven spawn rules: " + ", ".join(sorted(converted_ids - managed_ids)), errors)
    else:
        errors.append("Missing entity conversion report: nbport_entity_conversion_report.json")

    generated_models = list((RES / "assets/nbport/models/block").glob("*.json"))
    generated_blockstates = list((RES / "assets/nbport/blockstates").glob("*.json"))
    generated_items = list((RES / "assets/nbport/models/item").glob("*.json"))
    check(len(generated_models) >= 500, f"Expected at least 500 generated block models, found {len(generated_models)}", errors)
    check(len(generated_blockstates) >= 500, f"Expected at least 500 generated blockstates, found {len(generated_blockstates)}", errors)
    check(len(generated_items) >= 400, f"Expected at least 400 generated item models, found {len(generated_items)}", errors)

    textures = list((SRC_RES / "textures").rglob("*.png"))
    sounds = list((SRC_RES / "sounds").rglob("*.ogg"))
    check(len(textures) >= 1400, f"Expected 1,400+ original PNG textures, found {len(textures)}", errors)
    check(len(sounds) >= 1100, f"Expected 1,100+ original OGG sounds, found {len(sounds)}", errors)

    sound_file_set = {p.relative_to(SRC_RES / "sounds").as_posix().removesuffix(".ogg") for p in sounds}
    sounds_json = RES / "assets/nbport/sounds.json"
    missing_sounds = []
    if sounds_json.exists():
        sound_data = load(sounds_json)
        for event, definition in sound_data.items():
            for entry in definition.get("sounds", []):
                name = entry.get("name", "").split(":", 1)[-1]
                if name not in sound_file_set:
                    missing_sounds.append(f"{event} -> {name}")
    else:
        errors.append("Missing generated assets/nbport/sounds.json")
    if sounds_json.exists():
        for event, definition in sound_data.items():
            check(isinstance(event, str) and ":" not in event,
                  f"Sound event key {event!r} must be relative to the nbport namespace", errors)
            check(isinstance(definition, dict) and isinstance(definition.get("sounds"), list)
                  and bool(definition.get("sounds")),
                  f"Sound event {event!r} has an invalid or empty sound definition", errors)
    if missing_sounds:
        errors.append(f"{len(missing_sounds)} generated sound references do not resolve to copied OGG assets")

    atlas_root = RES / "assets/minecraft/atlases"
    atlas_texture_root = RES / "assets/nbport/textures"
    required_atlas_sources = {
        "blocks": {
            ("sf/biomes/blocks", "sf/biomes/blocks/"),
            ("sf/biomes/items", "sf/biomes/items/")
        },
        "particles": {
            ("sf/biomes/particle", "sf/biomes/particle/")
        }
    }
    required_single_sources = {
        "blocks": {
            ("nbport:sf/biomes/blank", "nbport:sf/biomes/blank")
        }
    }
    for atlas_name, required_sources in required_atlas_sources.items():
        atlas_path = atlas_root / (atlas_name + ".json")
        check(atlas_path.is_file(),
              f"Missing vanilla {atlas_name} atlas extension at assets/minecraft/atlases/{atlas_name}.json",
              errors)
        if not atlas_path.is_file():
            continue
        atlas = load(atlas_path)
        atlas_sources = atlas.get("sources", [])
        actual_atlas_sources = {
            (source.get("source"), source.get("prefix"))
            for source in atlas_sources
            if isinstance(source, dict) and source.get("type") == "minecraft:directory"
        }
        for source, prefix in required_sources:
            check((source, prefix) in actual_atlas_sources,
                  f"Vanilla {atlas_name} atlas is missing directory source {source} with prefix {prefix}",
                  errors)
            source_dir = atlas_texture_root / source
            source_textures = list(source_dir.rglob("*.png")) if source_dir.is_dir() else []
            check(bool(source_textures),
                  f"Vanilla {atlas_name} atlas source {source} contains no copied PNG files", errors)
            for texture_path in source_textures:
                sprite_path = texture_path.relative_to(atlas_texture_root).as_posix().removesuffix(".png")
                check(bool(re.fullmatch(r"[a-z0-9_./-]+", sprite_path)),
                      f"Atlas source {source} contains a texture path that is not a valid ResourceLocation: {sprite_path}",
                      errors)

        actual_single_sources = {
            (source.get("resource"), source.get("sprite"))
            for source in atlas_sources
            if isinstance(source, dict) and source.get("type") == "minecraft:single"
        }
        for resource, sprite in required_single_sources.get(atlas_name, set()):
            check((resource, sprite) in actual_single_sources,
                  f"Vanilla {atlas_name} atlas is missing single texture source {resource}", errors)
            resource_path = resource.split(":", 1)[-1]
            check((atlas_texture_root / (resource_path + ".png")).is_file(),
                  f"Vanilla {atlas_name} atlas single texture source {resource} does not resolve to a copied PNG",
                  errors)

    legacy_atlas = RES / "assets/nbport/atlases/blocks.json"
    check(not legacy_atlas.exists(),
          "The mod-namespaced blocks atlas is ignored by Minecraft's vanilla blocks atlas; remove it",
          errors)

    model_root = RES / "assets/nbport/models"
    texture_root = RES / "assets/nbport/textures"
    for model_path in model_root.rglob("*.json"):
        try:
            model = load(model_path)
        except Exception:
            continue
        textures_map = model.get("textures", {}) if isinstance(model, dict) else {}
        if isinstance(textures_map, dict):
            for texture_name, texture_id in textures_map.items():
                if not isinstance(texture_id, str) or texture_id.startswith("#"):
                    continue
                namespace, texture_path = texture_id.split(":", 1) if ":" in texture_id else ("minecraft", texture_id)
                if namespace == "nbport":
                    texture_file = texture_root / (texture_path + ".png")
                    check(texture_file.is_file(),
                          f"Model {model_path.relative_to(RES)} references missing texture {texture_id}", errors)
                    check(
                        texture_path.startswith(("sf/biomes/blocks/", "sf/biomes/items/"))
                        or texture_path == "sf/biomes/blank",
                        f"Model {model_path.relative_to(RES)} references {texture_id} outside the configured vanilla blocks atlas sources",
                        errors
                    )
        parent = model.get("parent") if isinstance(model, dict) else None
        if isinstance(parent, str) and parent.startswith("nbport:"):
            parent_path = parent.split(":", 1)[1]
            parent_file = model_root / (parent_path + ".json")
            check(parent_file.is_file(),
                  f"Model {model_path.relative_to(RES)} references missing parent model {parent}", errors)

    configured_dir = RES / "data/nbport/worldgen/configured_feature"
    placed_dir = RES / "data/nbport/worldgen/placed_feature"
    configured = list(configured_dir.glob("*.json")) if configured_dir.exists() else []
    placed = list(placed_dir.glob("*.json")) if placed_dir.exists() else []
    for path in configured:
        try:
            validate_configured_feature(path, configured_dir, errors)
        except Exception as error:
            errors.append(f"Could not validate configured feature {path.name}: {error}")

    for path in placed:
        try:
            data = load(path)
            validate_placed_feature(data, f"Placed feature {path.name}", configured_dir, errors)
        except Exception as error:
            errors.append(f"Could not validate placed feature {path.name}: {error}")

    for path in (RES / "data/nbport/worldgen/biome").glob("*.json"):
        biome = load(path)
        features = biome.get("features", [])
        check(len(features) == 11, f"Biome {path.name} must have 11 generation-step feature lists; found {len(features)}", errors)
        for step in features:
            for feature in step:
                if feature.startswith("nbport:"):
                    name = feature.split(":", 1)[1]
                    check((placed_dir / (name + ".json")).exists(),
                          f"Biome {path.name} refers to missing placed feature {feature}", errors)

    report_paths = [
        RES / "nbport_biome_conversion_report.json",
        RES / "nbport_asset_conversion_report.json",
        RES / "nbport_loot_conversion_report.json",
        RES / "nbport_feature_conversion_report.json",
        RES / "nbport_structure_conversion_report.json",
        RES / "nbport_tag_conversion_report.json",
        RES / "nbport_spawn_conversion_report.json"
    ]
    missing_reports = [p.name for p in report_paths if not p.exists()]
    check(not missing_reports, "Missing conversion reports: " + ", ".join(missing_reports), errors)

    summary = {
        "source_biomes":len(source_biomes),
        "source_blocks":len(source_blocks),
        "source_items":len(source_items),
        "source_recipes":len(source_recipes),
        "source_loot_tables":len(source_loot),
        "source_features":len(source_features),
        "source_feature_rules":len(source_rules),
        "source_structure_files":len(source_structures),
        "converted_structures":len(generated_structures),
        "validated_java_structure_files":len(generated_structures) - len(java_nbt_errors),
        "validated_java_structure_blocks":java_nbt_blocks,
        "validated_java_structure_palette_entries":java_nbt_palette_entries,
        "source_entity_behavior_files":len(source_entities),
        "converted_living_entities":len(converted_entities),
        "skipped_entity_behavior_files":entity_skipped_count,
        "java_block_models":len(generated_models),
        "java_blockstates":len(generated_blockstates),
        "java_item_models":len(generated_items),
        "copied_textures":len(textures),
        "copied_sounds":len(sounds),
        "configured_features":len(configured),
        "placed_features":len(placed),
        "errors":errors,
        "warnings":warnings
    }
    out = RES / "nbport_validation_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")

    print(json.dumps(summary, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
