import json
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

        for entry in converted_entities:
            if not isinstance(entry, dict):
                continue
            model = entry.get("model")
            animation = entry.get("animation")
            if isinstance(model, str):
                check((RES / "assets/nbport" / model).is_file(),
                      f"Entity {entry.get('id')} references missing model asset {model}", errors)
            else:
                errors.append(f"Entity {entry.get('id')} has no model asset path")
            if isinstance(animation, str):
                check((RES / "assets/nbport" / animation).is_file(),
                      f"Entity {entry.get('id')} references missing animation asset {animation}", errors)
            else:
                errors.append(f"Entity {entry.get('id')} has no animation asset path")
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
    if missing_sounds:
        warnings.append(f"{len(missing_sounds)} generated sound references do not resolve to copied OGG assets")

    configured_dir = RES / "data/nbport/worldgen/configured_feature"
    placed_dir = RES / "data/nbport/worldgen/placed_feature"
    configured = list(configured_dir.glob("*.json")) if configured_dir.exists() else []
    placed = list(placed_dir.glob("*.json")) if placed_dir.exists() else []
    for path in placed:
        data = load(path)
        feature = data.get("feature", "")
        if feature.startswith("nbport:"):
            name = feature.split(":", 1)[1]
            check((configured_dir / (name + ".json")).exists(),
                  f"Placed feature {path.name} refers to missing configured feature {feature}", errors)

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
        RES / "nbport_recipe_conversion_report.json",
        RES / "nbport_loot_conversion_report.json",
        RES / "nbport_feature_conversion_report.json",
        RES / "nbport_structure_conversion_report.json",
        RES / "nbport_tag_conversion_report.json",
        RES / "nbport_script_api_audit.json"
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
