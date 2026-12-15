import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted" / "Naturalist Biomes Add-On BP"
RP = ROOT / "nb_extracted" / "Naturalist Biomes Add-On RP"
OUT = ROOT / "build" / "generated" / "resources" / "port"
GEO_OUT = OUT / "assets" / "nbport" / "geo" / "entity"
ANIMATION_OUT = OUT / "assets" / "nbport" / "animations" / "entity"
ENTITY_OUT = OUT / "data" / "nbport"


def read(path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def normalized_texture(value):
    if not isinstance(value, str) or not value:
        return None
    value = value.removeprefix("textures/").removesuffix(".png")
    if ":" in value:
        namespace, path = value.split(":", 1)
        if namespace == "sf_biomes":
            namespace = "nbport"
        if namespace != "nbport":
            return None
        value = path
    return value


def geo_index():
    result = {}
    for path in sorted((RP / "models" / "entity").rglob("*.geo.json")):
        try:
            document = read(path)
        except Exception:
            continue
        for geometry in document.get("minecraft:geometry", []):
            identifier = geometry.get("description", {}).get("identifier")
            if identifier:
                result[identifier] = (path, document, geometry)
    return result


def animation_index():
    result = {}
    for path in sorted((RP / "animations" / "entity").rglob("*.rp_anim.json")):
        try:
            document = read(path)
        except Exception:
            continue
        for identifier in document.get("animations", {}):
            result[identifier] = (path, document)
    return result


def choose_animation(animations, aliases):
    for alias in aliases:
        value = animations.get(alias)
        if isinstance(value, str) and value.startswith("animation."):
            return value
    return None


def resolve_model(reference, geometries, copied):
    if not isinstance(reference, str):
        return None
    entry = geometries.get(reference)
    if entry is None:
        return None
    source_path, source_document, geometry = entry
    relative = source_path.relative_to(RP / "models" / "entity")
    output_path = GEO_OUT / relative
    if output_path not in copied:
        document = {
            "format_version": source_document.get("format_version", "1.12.0"),
            "minecraft:geometry": [geometry]
        }
        write(output_path, document)
        copied.add(output_path)
    return "geo/entity/" + relative.as_posix()


def build_entity(path, geometries, animations, copied_geometries, copied_animations):
    document = read(path)
    entity = document.get("minecraft:entity", {})
    description = entity.get("description", {})
    identifier = description.get("identifier", "")
    if not identifier.startswith("sf_biomes:"):
        return None, "not in the source namespace"
    name = identifier.split(":", 1)[1]
    if name.endswith("_spawner") or name == "asset_renderer":
        return None, "spawner or shared asset renderer, not a standalone living creature"

    components = entity.get("components", {})
    health = components.get("minecraft:health")
    movement = components.get("minecraft:movement")
    collision = components.get("minecraft:collision_box")
    if not all(isinstance(value, dict) for value in (health, movement, collision)):
        return None, "missing one of health, movement or collision-box components"

    client_path = RP / "entity" / (name + ".entity.json")
    if not client_path.exists():
        return None, "client entity definition is missing"
    client_root = read(client_path).get("minecraft:client_entity", {}).get("description", {})
    geometry_refs = client_root.get("geometry", {})
    if isinstance(geometry_refs, str):
        geometry_refs = {"default": geometry_refs}
    if not isinstance(geometry_refs, dict):
        return None, "client geometry definition is invalid"

    adult_ref = geometry_refs.get("default") or next(iter(geometry_refs.values()), None)
    baby_ref = geometry_refs.get("baby")
    adult_model = resolve_model(adult_ref, geometries, copied_geometries)
    baby_model = resolve_model(baby_ref, geometries, copied_geometries)
    if not adult_model:
        return None, "default geometry is missing from the resource pack"

    animation_refs = client_root.get("animations", {})
    if not isinstance(animation_refs, dict):
        animation_refs = {}
    source_animation = RP / "animations" / "entity" / (name + ".rp_anim.json")
    animation_document = None
    if source_animation.exists():
        animation_document = read(source_animation)
    else:
        for reference in animation_refs.values():
            if isinstance(reference, str) and reference in animations:
                _, animation_document = animations[reference]
                break
    if animation_document is None:
        animation_document = {"format_version": "1.8.0", "animations": {}}
    animation_path = ANIMATION_OUT / (name + ".animation.json")
    if animation_path not in copied_animations:
        write(animation_path, animation_document)
        copied_animations.add(animation_path)

    texture_refs = client_root.get("textures", {})
    if not isinstance(texture_refs, dict):
        texture_refs = {}
    adult_texture = texture_refs.get("default")
    if not adult_texture:
        adult_texture = next((value for key, value in texture_refs.items() if not key.startswith("baby_")), None)
    baby_texture = next((value for key, value in texture_refs.items() if key.startswith("baby_")), None)
    if not baby_texture:
        baby_texture = adult_texture
    adult_texture = normalized_texture(adult_texture)
    baby_texture = normalized_texture(baby_texture)
    if not adult_texture:
        return None, "no usable client texture mapping"

    breedable = components.get("minecraft:breedable", {})
    breed_items = breedable.get("breed_items", []) if isinstance(breedable, dict) else []
    tempt = components.get("minecraft:behavior.tempt", {})
    tempt_items = tempt.get("items", []) if isinstance(tempt, dict) else []
    if isinstance(breed_items, str):
        breed_items = [breed_items]
    if isinstance(tempt_items, str):
        tempt_items = [tempt_items]
    food_items = []
    for item in list(breed_items or []) + list(tempt_items or []):
        if not isinstance(item, str):
            continue
        if ":" not in item:
            item = "minecraft:" + item
        elif item.startswith("sf_biomes:"):
            item = "nbport:" + item.split(":", 1)[1]
        if item not in food_items:
            food_items.append(item)

    all_components = dict(components)
    for group in entity.get("component_groups", {}).values():
        if isinstance(group, dict):
            for key, value in group.items():
                all_components.setdefault(key, value)

    ai = {
        "melee": "minecraft:behavior.melee_attack" in components,
        "target_players": "minecraft:behavior.nearest_attackable_target" in components,
        "panic": "minecraft:behavior.panic" in components,
        "breed": "minecraft:behavior.breed" in components and bool(breed_items),
        "tempt": "minecraft:behavior.tempt" in components and bool(tempt_items),
        "follow_parent": any(
            "minecraft:behavior.follow_parent" in group
            for group in entity.get("component_groups", {}).values()
            if isinstance(group, dict)
        ),
        "random_stroll": "minecraft:behavior.random_stroll" in components,
        "look_at_player": "minecraft:behavior.look_at_player" in components,
        "random_look": "minecraft:behavior.random_look_around" in components,
        "aquatic": (
            bool(components.get("minecraft:underwater_movement"))
            or bool(components.get("minecraft:water_movement"))
            or components.get("minecraft:breathable", {}).get("breathes_water") is True
            or any(key in components for key in (
                "minecraft:behavior.random_swim",
                "minecraft:behavior.swim_wander",
                "minecraft:behavior.swim_idle"
            ))
        ),
        "flying": any(key in components for key in (
            "minecraft:can_fly", "minecraft:navigation.fly", "minecraft:movement.fly"
        ))
    }

    sounds = client_root.get("sound_effects", {})
    ambient_sound = None
    if isinstance(sounds, dict):
        for key in ("ambient", "idle", "default"):
            value = sounds.get(key)
            if isinstance(value, str):
                ambient_sound = value
                break

    loot = components.get("minecraft:loot", {})
    loot_path = loot.get("table") if isinstance(loot, dict) else None
    if isinstance(loot_path, str):
        loot_path = loot_path.removeprefix("loot_tables/").removesuffix(".json")
    else:
        loot_path = None

    spawn_egg = description.get("is_spawnable") is True and isinstance(client_root.get("spawn_egg"), dict)
    animations_map = {
        "idle": choose_animation(animation_refs, ("idle", "swim_idle", "default_idle", "sleep")),
        "walk": choose_animation(animation_refs, ("walk", "swim", "swim_wander", "move", "random_swim")),
        "run": choose_animation(animation_refs, ("run", "sprint", "fly")),
        "fly": choose_animation(animation_refs, ("fly", "flap", "move"))
    }
    if not animations_map["walk"]:
        animations_map["walk"] = animations_map["fly"]

    try:
        max_health = float(health.get("max", health.get("value", 10)))
        speed = float(movement.get("value", 0.2))
        attack_damage = float(components.get("minecraft:attack", {}).get("damage", 0))
        knockback = float(components.get("minecraft:knockback_resistance", {}).get("value", 0))
        width = float(collision.get("width", 0.6))
        height = float(collision.get("height", 1.0))
    except (TypeError, ValueError):
        return None, "invalid numeric entity component"

    return {
        "id": name,
        "width": max(0.1, min(width, 8.0)),
        "height": max(0.1, min(height, 8.0)),
        "health": max(1.0, min(max_health, 2048.0)),
        "speed": max(0.01, min(speed, 2.0)),
        "attack_damage": max(0.0, min(attack_damage, 2048.0)),
        "knockback_resistance": max(0.0, min(knockback, 1.0)),
        "ai": ai,
        "breed_items": food_items,
        "model": adult_model,
        "baby_model": baby_model,
        "texture": adult_texture,
        "baby_texture": baby_texture,
        "animation": "animations/entity/" + name + ".animation.json",
        "animations": animations_map,
        "ambient_sound": ambient_sound,
        "loot_table": loot_path,
        "spawn_egg": spawn_egg
    }, None


def main():
    geometries = geo_index()
    animations = animation_index()
    entities = []
    skipped = {}
    copied_geometries = set()
    copied_animations = set()

    for path in sorted((BP / "entities").rglob("*.behavior.json")):
        try:
            data, reason = build_entity(path, geometries, animations, copied_geometries, copied_animations)
        except Exception as error:
            data, reason = None, "conversion exception: " + str(error)
        if data:
            entities.append(data)
        else:
            skipped[path.relative_to(BP).as_posix()] = reason

    ENTITY_OUT.mkdir(parents=True, exist_ok=True)
    write(ENTITY_OUT / "port_entities.json", {"entities": entities})
    report = {
        "source_behavior_entity_files": len(list((BP / "entities").rglob("*.behavior.json"))),
        "converted_living_entities": len(entities),
        "entity_ids": [entry["id"] for entry in entities],
        "copied_geometry_models": len(copied_geometries),
        "copied_animation_files": len(copied_animations),
        "entities_with_spawn_eggs": sum(1 for entry in entities if entry["spawn_egg"]),
        "entities_with_breeding_items": sum(1 for entry in entities if entry["breed_items"]),
        "entities_with_attack_ai": sum(1 for entry in entities if entry["ai"]["melee"]),
        "entities_with_loot_tables": sum(1 for entry in entities if entry["loot_table"]),
        "skipped": skipped,
        "limitations": [
            "This pass maps source entity stats, primary/baby geometry, primary texture, basic locomotion animations, common AI goal families and source loot-table references.",
            "Bedrock component groups, event/property state machines, biome-dependent texture variants, render controllers, Molang scripts, particle effects and specialized movement/navigation still need entity-specific Java behavior."
        ]
    }
    write(ENTITY_OUT / "nbport_entity_conversion_report.json", report)
    print(
        f"Converted {len(entities)} living entities, "
        f"{len(copied_geometries)} geometries and {len(copied_animations)} animation files; "
        f"skipped {len(skipped)} source entity definitions."
    )


if __name__ == "__main__":
    main()
