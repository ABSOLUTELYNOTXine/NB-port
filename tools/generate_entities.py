import json
import re
import shutil
from pathlib import Path

from port_scope import is_excluded_texture_path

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


MOLANG_REWRITE_COUNT = 0


def split_molang_statements(expression):
    statements = []
    start = 0
    depth = 0
    quote = None
    escaped = False
    for index, character in enumerate(expression):
        if quote is not None:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            continue
        if character in ("'", '"'):
            quote = character
        elif character == "(":
            depth += 1
        elif character == ")":
            depth = max(0, depth - 1)
        elif character == ";" and depth == 0:
            part = expression[start:index].strip()
            if part:
                statements.append(part)
            start = index + 1
    tail = expression[start:].strip()
    if tail:
        statements.append(tail)
    return statements


def matching_parenthesis(expression, opening):
    depth = 0
    quote = None
    escaped = False
    for index in range(opening, len(expression)):
        character = expression[index]
        if quote is not None:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            continue
        if character in ("'", '"'):
            quote = character
        elif character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
            if depth == 0:
                return index
    return None


def extract_compound_return(expression):
    pairs = []
    stack = []
    quote = None
    escaped = False
    for index, character in enumerate(expression):
        if quote is not None:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            continue
        if character in ("'", '"'):
            quote = character
        elif character == "(":
            stack.append(index)
        elif character == ")" and stack:
            opening = stack.pop()
            pairs.append((opening, index))
    for opening, closing in sorted(pairs):
        statements = split_molang_statements(expression[opening + 1:closing])
        if len(statements) < 2 or not re.match(r"^return\b", statements[-1], re.IGNORECASE):
            continue
        returned = re.sub(r"^return\s+", "", statements[-1], count=1, flags=re.IGNORECASE).strip()
        if not returned:
            continue
        replacement = "(" + returned + ")"
        rewritten = expression[:opening] + replacement + expression[closing + 1:]
        return statements[:-1], rewritten
    return None


def rewrite_negative_function_calls(expression):
    rewritten = []
    index = 0
    changes = 0
    quote = None
    escaped = False
    while index < len(expression):
        character = expression[index]
        if quote is not None:
            rewritten.append(character)
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            index += 1
            continue
        if character in ("'", '"'):
            quote = character
            rewritten.append(character)
            index += 1
            continue
        if character != "-":
            rewritten.append(character)
            index += 1
            continue

        previous = next((value for value in reversed(expression[:index]) if not value.isspace()), "")
        if previous and previous not in "(,+-*/?=:^":
            rewritten.append(character)
            index += 1
            continue

        operand_start = index + 1
        while operand_start < len(expression) and expression[operand_start].isspace():
            operand_start += 1
        if operand_start >= len(expression):
            rewritten.append(character)
            index += 1
            continue

        if expression[operand_start] == "(":
            closing = matching_parenthesis(expression, operand_start)
            if closing is None:
                rewritten.append(character)
                index += 1
                continue
            operand_end = closing + 1
        else:
            match = re.match(r"[A-Za-z_][A-Za-z0-9_.]*", expression[operand_start:])
            if not match:
                rewritten.append(character)
                index += 1
                continue
            name_end = operand_start + match.end()
            if name_end < len(expression) and expression[name_end] == "(":
                closing = matching_parenthesis(expression, name_end)
                if closing is None:
                    rewritten.append(character)
                    index += 1
                    continue
                operand_end = closing + 1
            else:
                operand_end = name_end

        operand = expression[operand_start:operand_end]
        rewritten.append("(0 - " + operand + ")")
        index = operand_end
        changes += 1
    return "".join(rewritten), changes


def normalize_molang_expression(expression):
    rewritten = expression
    changes = 0

    sleeping_property_pattern = re.compile(
        r"\bquery\.property\(\s*(['\"])sf_biomes:sleeping\1\s*\)"
    )
    rewritten, property_changes = sleeping_property_pattern.subn("query.nbport_sleeping", rewritten)
    changes += property_changes

    nullish_pattern = re.compile(
        r"\b((?:v|q|t|c)\.[A-Za-z_][A-Za-z0-9_.]*)\s*\?\?\s*(-?(?:\d+(?:\.\d*)?|\.\d+))"
    )

    def replace_nullish(match):
        variable, default = match.group(1), match.group(2)
        if float(default) == 0:
            return variable
        return (
            "math.lerp(" + variable + ", " + default
            + ", math.clamp(1 - math.abs(" + variable + ") * 1000000000000, 0, 1))"
        )

    rewritten, nullish_changes = nullish_pattern.subn(replace_nullish, rewritten)
    changes += nullish_changes

    statements = split_molang_statements(rewritten)
    flattened = []
    for statement in statements:
        current = statement
        while True:
            extracted = extract_compound_return(current)
            if extracted is None:
                break
            assignments, current = extracted
            flattened.extend(assignments)
            changes += len(assignments) + 1
        flattened.append(current)

    if flattened:
        rewritten = "; ".join(flattened)

    rewritten, negative_changes = rewrite_negative_function_calls(rewritten)
    changes += negative_changes
    return rewritten, changes


def normalize_animation_document(document):
    rewritten = 0

    def visit(value):
        nonlocal rewritten
        if isinstance(value, dict):
            for key, child in list(value.items()):
                value[key] = visit(child)
            return value
        if isinstance(value, list):
            return [visit(child) for child in value]
        if isinstance(value, str):
            result, changes = normalize_molang_expression(value)
            rewritten += changes
            return result
        return value

    visit(document.get("animations", {}))
    return rewritten


def resolve_model(reference, geometries, copied):
    if not isinstance(reference, str):
        return None
    entry = geometries.get(reference)
    if entry is None:
        return None
    source_path, source_document, geometry = entry
    relative = source_path.relative_to(RP / "models" / "entity")
    geometry_id = geometry.get("description", {}).get("identifier", "geometry")
    geometry_name = geometry_id.split(".")[-1]
    output_relative = relative.with_name(source_path.stem + "_" + geometry_name + ".geo.json")
    output_path = GEO_OUT / output_relative
    if output_path not in copied:
        document = {
            "format_version": source_document.get("format_version", "1.12.0"),
            "minecraft:geometry": [geometry]
        }
        write(output_path, document)
        copied.add(output_path)
    return "geo/entity/" + output_relative.as_posix()



def event_adds_group(action, group_names, events, visited=None):
    if not isinstance(action, dict):
        return False
    if visited is None:
        visited = set()
    added = action.get("add", {})
    if isinstance(added, dict):
        if set(added.get("component_groups", [])) & group_names:
            return True
    for key in ("event", "trigger"):
        name = action.get(key)
        if isinstance(name, str) and name in events and name not in visited:
            if event_adds_group(events[name], group_names, events, visited | {name}):
                return True
    for key in ("sequence", "first_valid"):
        values = action.get(key)
        if isinstance(values, list) and any(event_adds_group(value, group_names, events, visited) for value in values):
            return True
    return False


def source_baby_profile(entity):
    groups = entity.get("component_groups", {})
    events = entity.get("events", {})
    baby_groups = {
        name for name, value in groups.items()
        if isinstance(value, dict) and "minecraft:is_baby" in value
    }
    baby_group = next(
        (groups[name] for name in sorted(baby_groups)),
        {}
    )
    if not isinstance(baby_group, dict):
        baby_group = {}
    ageable = baby_group.get("minecraft:ageable", {})
    baby_health_component = baby_group.get("minecraft:health", {})
    baby_health = 0.0
    if isinstance(baby_health_component, dict):
        baby_health = float(baby_health_component.get("max", baby_health_component.get("value", 0)) or 0)
    baby_age_ticks = 1200
    if isinstance(ageable, dict):
        duration = ageable.get("duration", 1200)
        if isinstance(duration, (int, float)):
            baby_age_ticks = int(duration)

    spawn_event = events.get("minecraft:entity_spawned", {})
    chance = 0.0

    def find_chance(node):
        nonlocal chance
        if isinstance(node, dict):
            choices = node.get("randomize")
            if isinstance(choices, list):
                total_weight = 0.0
                baby_weight = 0.0
                for choice in choices:
                    if not isinstance(choice, dict):
                        continue
                    weight = max(0.0, float(choice.get("weight", 1)))
                    total_weight += weight
                    if event_adds_group(choice, baby_groups, events):
                        baby_weight += weight
                if total_weight > 0 and baby_weight > 0:
                    chance = baby_weight / total_weight
                    return True
            for key in ("sequence", "first_valid"):
                children = node.get(key)
                if isinstance(children, list):
                    for child in children:
                        if find_chance(child):
                            return True
        elif isinstance(node, list):
            for child in node:
                if find_chance(child):
                    return True
        return False

    find_chance(spawn_event)
    return {
        "baby_spawn_chance": max(0.0, min(chance, 1.0)),
        "baby_health": max(0.0, min(baby_health, 2048.0)),
        "baby_age_ticks": max(1, min(baby_age_ticks, 120000))
    }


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

    component_groups = entity.get("component_groups", {})
    components = dict(entity.get("components", {}))
    baby_profile = source_baby_profile(entity)
    for property_name, property_data in description.get("properties", {}).items():
        if not isinstance(property_data, dict):
            continue
        default_value = property_data.get("default")
        if default_value is None:
            continue
        property_path = property_name.split(":")[-1]
        default_group = property_path + "_" + str(default_value)
        for group_name, group_data in component_groups.items():
            if group_name.split(":")[-1] == default_group and isinstance(group_data, dict):
                components.update(group_data)
                break
    for group_data in component_groups.values():
        if isinstance(group_data, dict):
            for component_name, component_value in group_data.items():
                components.setdefault(component_name, component_value)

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
    geometry_variants = {}
    for variant, reference in geometry_refs.items():
        if variant == "baby":
            continue
        variant_model = resolve_model(reference, geometries, copied_geometries)
        if variant_model:
            geometry_variants[variant] = variant_model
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
    merged_animations = dict(animation_document.get("animations", {}))
    for reference in animation_refs.values():
        if not isinstance(reference, str) or not reference.startswith("animation.") or reference in merged_animations:
            continue
        source_entry = animations.get(reference)
        if source_entry is None:
            continue
        _, referenced_document = source_entry
        animation_data = referenced_document.get("animations", {}).get(reference)
        if animation_data is not None:
            merged_animations[reference] = animation_data
    animation_document["animations"] = merged_animations
    animation_path = ANIMATION_OUT / (name + ".animation.json")
    if animation_path not in copied_animations:
        global MOLANG_REWRITE_COUNT
        MOLANG_REWRITE_COUNT += normalize_animation_document(animation_document)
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
    texture_variants = {
        variant: normalized_texture(value)
        for variant, value in texture_refs.items()
        if normalized_texture(value)
    }
    if not adult_texture:
        return None, "no usable client texture mapping"

    type_family = components.get("minecraft:type_family", {})
    raw_families = type_family.get("family", []) if isinstance(type_family, dict) else []
    if isinstance(raw_families, str):
        raw_families = [raw_families]
    entity_families = []
    for family in raw_families or []:
        if isinstance(family, str):
            normalized = "nbport:" + family.split(":", 1)[1] if family.startswith("sf_biomes:") else family
            if normalized not in entity_families:
                entity_families.append(normalized)

    breedable = components.get("minecraft:breedable", {})
    raw_breed_items = breedable.get("breed_items", []) if isinstance(breedable, dict) else []
    tempt = components.get("minecraft:behavior.tempt", {})
    raw_tempt_items = tempt.get("items", []) if isinstance(tempt, dict) else []

    def normalize_items(values):
        if isinstance(values, str):
            values = [values]
        result = []
        for item in values or []:
            if not isinstance(item, str):
                continue
            if ":" not in item:
                item = "minecraft:" + item
            elif item.startswith("sf_biomes:"):
                item = "nbport:" + item.split(":", 1)[1]
            if item not in result:
                result.append(item)
        return result

    breed_items = normalize_items(raw_breed_items)
    tempt_items = normalize_items(raw_tempt_items)

    def collect_family_values(value):
        found = set()
        if isinstance(value, dict):
            if value.get("test") == "is_family" and value.get("subject", "other") == "other":
                family = value.get("value")
                if isinstance(family, str):
                    found.add("nbport:" + family.split(":", 1)[1] if family.startswith("sf_biomes:") else family)
            for child in value.values():
                found.update(collect_family_values(child))
        elif isinstance(value, list):
            for child in value:
                found.update(collect_family_values(child))
        return found

    def has_baby_filter(value):
        if isinstance(value, dict):
            if value.get("test") == "is_baby" and value.get("subject", "other") == "other" and value.get("value") is True:
                return True
            return any(has_baby_filter(child) for child in value.values())
        if isinstance(value, list):
            return any(has_baby_filter(child) for child in value)
        return False

    def collect_target_families(value):
        normal, babies = set(), set()
        if isinstance(value, dict):
            if value.get("test") == "is_family" and value.get("subject", "other") == "other":
                family = value.get("value")
                if isinstance(family, str):
                    normal.add("nbport:" + family.split(":", 1)[1] if family.startswith("sf_biomes:") else family)
            for key, child in value.items():
                if key == "all_of" and isinstance(child, list):
                    families = collect_family_values(child)
                    normal.update(families)
                    if has_baby_filter(child):
                        babies.update(families)
                elif isinstance(child, (dict, list)):
                    child_normal, child_babies = collect_target_families(child)
                    normal.update(child_normal)
                    babies.update(child_babies)
        elif isinstance(value, list):
            for child in value:
                child_normal, child_babies = collect_target_families(child)
                normal.update(child_normal)
                babies.update(child_babies)
        return normal, babies

    target_families, target_baby_families = set(), set()
    for candidate_components in [components] + [
        group for group in component_groups.values() if isinstance(group, dict)
    ]:
        target_component = candidate_components.get("minecraft:behavior.nearest_attackable_target")
        if not isinstance(target_component, dict):
            continue
        entity_types = target_component.get("entity_types", [])
        if not isinstance(entity_types, list):
            continue
        for entity_type in entity_types:
            if isinstance(entity_type, dict):
                families, baby_families = collect_target_families(entity_type.get("filters", {}))
                target_families.update(families)
                target_baby_families.update(baby_families)

    navigation = components.get("minecraft:navigation.generic", {})
    if not isinstance(navigation, dict):
        navigation = {}
    breathable = components.get("minecraft:breathable", {})
    if not isinstance(breathable, dict):
        breathable = {}
    group_components = list(component_groups.values())
    all_group_keys = {
        key for group in group_components if isinstance(group, dict) for key in group
    }
    nearest_target = components.get("minecraft:behavior.nearest_attackable_target", {})
    ai = {
        "melee": any(key in components or key in all_group_keys for key in (
            "minecraft:behavior.melee_attack",
            "minecraft:behavior.slime_attack",
            "minecraft:behavior.melee_box_attack",
            "minecraft:behavior.eat_mob"
        )),
        "target_players": "player" in target_families,
        "panic": "minecraft:behavior.panic" in components,
        "hurt_by_target": "minecraft:behavior.hurt_by_target" in components or "minecraft:behavior.hurt_by_target" in all_group_keys,
        "breed": "minecraft:behavior.breed" in components and bool(breed_items),
        "tempt": "minecraft:behavior.tempt" in components and bool(tempt_items),
        "follow_parent": "minecraft:behavior.follow_parent" in all_group_keys,
        "random_stroll": "minecraft:behavior.random_stroll" in components,
        "look_at_player": "minecraft:behavior.look_at_player" in components,
        "random_look": "minecraft:behavior.random_look_around" in components,
        "swim": any(key in components or key in all_group_keys for key in (
            "minecraft:behavior.random_swim",
            "minecraft:behavior.swim_wander",
            "minecraft:behavior.swim_idle"
        )),
        "aquatic": (
            navigation.get("can_swim") is True and navigation.get("can_walk") is False
        ) or breathable.get("breathes_air") is False or any(
            isinstance(group, dict)
            and isinstance(group.get("minecraft:navigation.generic"), dict)
            and group["minecraft:navigation.generic"].get("can_swim") is True
            and group["minecraft:navigation.generic"].get("can_walk") is False
            for group in group_components
        ),
        "amphibious": navigation.get("is_amphibious") is True or (
            navigation.get("can_swim") is True and navigation.get("can_walk") is True
        ),
        "flying": any(key in components or key in all_group_keys for key in (
            "minecraft:can_fly",
            "minecraft:navigation.fly",
            "minecraft:movement.fly",
            "minecraft:behavior.random_hover"
        ))
    }

    sounds = client_root.get("sound_effects", {})
    ambient_sound = None
    sound_effects = {}
    if isinstance(sounds, dict):
        for alias, value in sounds.items():
            if not isinstance(alias, str) or not isinstance(value, str):
                continue
            sound_effects[alias] = "nbport:" + value.split(":", 1)[1] if value.startswith("sf_biomes:") else value
        for key in ("ambient", "idle", "default"):
            value = sounds.get(key)
            if isinstance(value, str):
                ambient_sound = "nbport:" + value.split(":", 1)[1] if value.startswith("sf_biomes:") else value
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
        **baby_profile,
        "knockback_resistance": max(0.0, min(knockback, 1.0)),
        "ai": ai,
        "breed_items": breed_items,
        "tempt_items": tempt_items,
        "families": entity_families,
        "target_families": sorted(target_families),
        "target_baby_families": sorted(target_baby_families),
        "sound_effects": sound_effects,
        "model": adult_model,
        "baby_model": baby_model,
        "texture": adult_texture,
        "baby_texture": baby_texture,
        "geometry_variants": geometry_variants,
        "texture_variants": texture_variants,
        "animation": "animations/entity/" + name + ".animation.json",
        "animations": animations_map,
        "animation_aliases": {
            alias: value for alias, value in animation_refs.items()
            if isinstance(alias, str) and isinstance(value, str) and value.startswith("animation.")
        },
        "ambient_sound": ambient_sound,
        "loot_table": loot_path,
        "spawn_egg": spawn_egg
    }, None



def java_map(value):
    if not value:
        return "Map.of()"
    entries = []
    for key, item in sorted(value.items()):
        entries.append("Map.entry(" + java_literal(key) + ", " + java_literal(item) + ")")
    return "Map.ofEntries(" + ", ".join(entries) + ")"


def java_literal(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def java_map_literal(value):
    if not value:
        return "Map.of()"
    entries = [
        "Map.entry(" + java_literal(key) + ", " + java_literal(item) + ")"
        for key, item in sorted(value.items())
    ]
    return "Map.ofEntries(" + ", ".join(entries) + ")"


def generate_java(entities):
    source_root = ROOT / "build" / "generated" / "sources" / "port" / "java" / "dev" / "xine" / "nbport" / "registry"
    source_root.mkdir(parents=True, exist_ok=True)
    lines = [
        "package dev.xine.nbport.registry;",
        "",
        "import dev.xine.nbport.NBPort;",
        "import dev.xine.nbport.entity.NaturalistMob;",
        "import dev.xine.nbport.entity.NaturalistMobDefinition;",
        "import dev.xine.nbport.item.NaturalistMobBucketItem;",
        "import net.minecraft.world.entity.MobCategory;"
        "import net.minecraft.world.entity.EntityType;",
        "import net.minecraft.world.item.Item;",
        "import net.minecraftforge.common.ForgeSpawnEggItem;",
        "import net.minecraftforge.eventbus.api.IEventBus;",
        "import net.minecraftforge.registries.DeferredRegister;",
        "import net.minecraftforge.registries.ForgeRegistries;",
        "import net.minecraftforge.registries.RegistryObject;",
        "import java.util.LinkedHashMap;",
        "import java.util.List;",
        "import java.util.Map;",
        "",
        "public final class GeneratedNaturalistEntities {",
        "    public static final DeferredRegister<EntityType<?>> ENTITY_TYPES = DeferredRegister.create(ForgeRegistries.ENTITY_TYPES, NBPort.MOD_ID);",
        "    public static final DeferredRegister<Item> ITEMS = DeferredRegister.create(ForgeRegistries.ITEMS, NBPort.MOD_ID);",
        "    private static final Map<String, RegistryObject<EntityType<NaturalistMob>>> TYPES = new LinkedHashMap<>();",
        "    private static final Map<String, NaturalistMobDefinition> DEFINITIONS = new LinkedHashMap<>();",
        "",
        "    static {"
    ]
    aquatic_ids = {"coelacanth", "giant_squid", "jelly", "silverside"}
    ambient_ids = {"moth", "woodpecker"}
    for entity in entities:
        name = entity["id"]
        ai = entity.get("ai", {})
        breed_food = entity.get("breed_items", [])
        tempt_food = entity.get("tempt_items", [])
        animations = entity.get("animations", {})
        if "monster" in entity.get("families", []):
            category = "MONSTER"
        else:
            category = "WATER_CREATURE" if name in aquatic_ids else ("AMBIENT" if name in ambient_ids else "CREATURE")
        fields = [
            java_literal(name),
            java_literal(float(entity.get("width", 0.6))),
            java_literal(float(entity.get("height", 1.0))),
            java_literal(float(entity.get("health", 10.0))),
            java_literal(float(entity.get("speed", 0.2))),
            java_literal(float(entity.get("attack_damage", 0.0))),
            java_literal(float(entity.get("baby_spawn_chance", 0.0))),
            java_literal(float(entity.get("baby_health", 0.0))),
            java_literal(int(entity.get("baby_age_ticks", 1200))),
            java_literal(bool(ai.get("aquatic"))),
            java_literal(bool(ai.get("amphibious"))),
            java_literal(bool(ai.get("flying"))),
            java_literal(bool(ai.get("panic"))),
            java_literal(bool(ai.get("hurt_by_target"))),
            java_literal(bool(ai.get("melee"))),
            java_literal(bool(ai.get("target_players"))),
            java_literal(bool(ai.get("breed"))),
            java_literal(bool(ai.get("follow_parent"))),
            java_literal(bool(ai.get("tempt"))),
            java_literal(bool(ai.get("random_stroll"))),
            java_literal(bool(ai.get("look_at_player"))),
            java_literal(bool(ai.get("random_look"))),
            java_literal(bool(ai.get("swim"))),
            "List.of(" + ", ".join(java_literal(v) for v in breed_food) + ")",
            "List.of(" + ", ".join(java_literal(v) for v in tempt_food) + ")",
            "List.of(" + ", ".join(java_literal(v) for v in entity.get("families", [])) + ")",
            "List.of(" + ", ".join(java_literal(v) for v in entity.get("target_families", [])) + ")",
            "List.of(" + ", ".join(java_literal(v) for v in entity.get("target_baby_families", [])) + ")",
            java_literal(entity.get("model")),
            java_literal(entity.get("baby_model")),
            java_literal(entity.get("texture")),
            java_literal(entity.get("baby_texture")),
            java_map_literal(entity.get("geometry_variants", {})),
            java_map_literal(entity.get("texture_variants", {})),
            java_literal(entity.get("animation")),
            java_literal(animations.get("idle")),
            java_literal(animations.get("walk")),
            java_literal(animations.get("run")),
            java_literal(animations.get("fly")),
            java_map(entity.get("animation_aliases", {})),
            java_map(entity.get("sound_effects", {})),
            java_literal(entity.get("loot_table")),
            java_literal(bool(entity.get("spawn_egg")))
        ]
        lines.append("        register(new NaturalistMobDefinition(" + ", ".join(fields) + "), MobCategory." + category + ");")
    lines += [
        '        registerBucket("coelacanth_bucket", "coelacanth", -1);',
        '        registerBucket("silverside_bucket", "silverside", -1);',
        '        registerBucket("bucket_jelly", "jelly", 1);',
        '        registerBucket("bucket_jelly_small", "jelly", 0);',
        '        registerBucket("bucket_jelly_large", "jelly", 2);',
        "    }",
        "",
        "    private static void registerBucket(String bucketId, String entityId, int jellySize) {",
        "        RegistryObject<EntityType<NaturalistMob>> type = TYPES.get(entityId);",
        '        if (type == null) throw new IllegalStateException("Missing Naturalist bucket entity " + entityId);',
        "        ITEMS.register(bucketId, () -> new NaturalistMobBucketItem(type, jellySize));",
        "    }",
        "",
        "    private static void register(NaturalistMobDefinition definition, MobCategory category) {",
        "        String id = definition.id();",
        "        DEFINITIONS.put(id, definition);",
        "        RegistryObject<EntityType<NaturalistMob>> type = ENTITY_TYPES.register(id, () -> EntityType.Builder.<NaturalistMob>of(NaturalistMob::new, category)",
        "            .sized((float)definition.width(), (float)definition.height())",
        "            .clientTrackingRange(10)",
        "            .updateInterval(3)",
        "            .build(id));",
        "        TYPES.put(id, type);",
        "        if (definition.spawnEgg()) {",
        "            int hash = id.hashCode();",
        "            int primary = 0x505050 | (hash & 0xAFAFAF);",
        "            int secondary = 0x303030 | ((Integer.rotateLeft(hash, 11)) & 0xCFCFCF);",
        "            ITEMS.register(id + \"_spawn_egg\", () -> new ForgeSpawnEggItem(type, primary, secondary, new Item.Properties()));",
        "        }",
        "    }",
        "",
        "    public static void register(IEventBus modBus) {",
        "        ENTITY_TYPES.register(modBus);",
        "        ITEMS.register(modBus);",
        "    }",
        "",
        "    public static Map<String, RegistryObject<EntityType<NaturalistMob>>> types() { return TYPES; }",
        "    public static Map<String, NaturalistMobDefinition> definitions() { return DEFINITIONS; }",
        "    public static NaturalistMobDefinition definition(String id) { return DEFINITIONS.get(id); }",
        "    private GeneratedNaturalistEntities() {}",
        "}"
    ]
    (source_root / "GeneratedNaturalistEntities.java").write_text("\n".join(lines) + "\n", encoding="utf-8")

def write_spawn_egg_models(entities):
    model_root = OUT / "assets/nbport/models/item"
    generated = 0
    for entity in entities:
        if entity.get("spawn_egg") is True:
            write(model_root / (entity["id"] + "_spawn_egg.json"), {
                "parent": "minecraft:item/template_spawn_egg"
            })
            generated += 1
    return generated


def copy_entity_textures():
    source_root = RP / "textures"
    output_root = OUT / "assets" / "nbport" / "textures"
    copied = 0
    for source_path in sorted(source_root.rglob("*.png")):
        relative = source_path.relative_to(source_root)
        if is_excluded_texture_path(relative):
            continue
        destination = output_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination)
        copied += 1
    return copied


def main():
    global MOLANG_REWRITE_COUNT
    MOLANG_REWRITE_COUNT = 0
    copied_texture_files = copy_entity_textures()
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
    generated_spawn_egg_models = write_spawn_egg_models(entities)

    language_path = OUT / "assets/nbport/lang/en_us.json"
    language_path.parent.mkdir(parents=True, exist_ok=True)
    language = read(language_path) if language_path.exists() else {}
    for entity in entities:
        display_name = entity["id"].replace("_", " ").title()
        language["entity.nbport." + entity["id"]] = display_name
        if entity["spawn_egg"]:
            language["item.nbport." + entity["id"] + "_spawn_egg"] = display_name + " Spawn Egg"
    for bucket_id, display_name in (
        ("coelacanth_bucket", "Coelacanth Bucket"),
        ("silverside_bucket", "Silverside Bucket"),
        ("bucket_jelly", "Jelly Bucket"),
        ("bucket_jelly_small", "Small Jelly Bucket"),
        ("bucket_jelly_large", "Large Jelly Bucket")
    ):
        language["item.nbport." + bucket_id] = display_name
    write(language_path, language)
    report = {
        "source_behavior_entity_files": len(list((BP / "entities").rglob("*.behavior.json"))),
        "converted_living_entities": len(entities),
        "entity_ids": [entry["id"] for entry in entities],
        "copied_geometry_models": len(copied_geometries),
        "copied_texture_files": copied_texture_files,
        "copied_animation_files": len(copied_animations),
        "molang_compatibility_rewrites": MOLANG_REWRITE_COUNT,
        "entities_with_spawn_eggs": sum(1 for entry in entities if entry["spawn_egg"]),
        "generated_spawn_egg_models": generated_spawn_egg_models,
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
    generate_java(entities)
    print(
        f"Converted {len(entities)} living entities, "
        f"{len(copied_geometries)} geometries and {len(copied_animations)} animation files; "
        f"skipped {len(skipped)} source entity definitions."
    )


if __name__ == "__main__":
    main()
