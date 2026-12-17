import copy
import json, re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted/Naturalist Biomes Add-On BP"
RESOURCE = ROOT / "build/generated/resources/port"
FEATURE_ROOT = RESOURCE / "data/nbport/worldgen"
BIOME_ROOT = RESOURCE / "data/nbport/worldgen/biome"
NAMESPACE = "nbport"
BIOME_NAMES = {
    "alpine_grottos","arid_grasslands","aspen_forest","bioluminescent_depths",
    "enchanted_forest","flower_fields","frozen_forest","fungal_forests",
    "hot_springs","icebergs","kelp_forest","maple_forest","oasis",
    "rainbow_mountains","rainy_plains","redwood_forest","rolling_hills",
    "salt_flats","seagrass_meadows","shortgrass_prairie","tallgrass_prairie",
    "temperate_rainforest","tropical_rainforest","volcanoes","wetland","whirring_tundra"
}
ID = re.compile(r"^[a-z0-9_./-]+$")

VANILLA_INLINE_CONFIGURED_FEATURES = {
    "minecraft:oak_tree_feature": {
        "type": "minecraft:tree",
        "config": {
            "decorators": [],
            "dirt_provider": {"type": "minecraft:simple_state_provider", "state": {"Name": "minecraft:dirt"}},
            "foliage_placer": {"type": "minecraft:blob_foliage_placer", "height": 3, "offset": 0, "radius": 2},
            "foliage_provider": {
                "type": "minecraft:simple_state_provider",
                "state": {"Name": "minecraft:oak_leaves", "Properties": {"distance": "7", "persistent": "false", "waterlogged": "false"}}
            },
            "force_dirt": False,
            "ignore_vines": True,
            "minimum_size": {"type": "minecraft:two_layers_feature_size", "limit": 1, "lower_size": 0, "upper_size": 1},
            "trunk_placer": {"type": "minecraft:straight_trunk_placer", "base_height": 4, "height_rand_a": 2, "height_rand_b": 0},
            "trunk_provider": {
                "type": "minecraft:simple_state_provider",
                "state": {"Name": "minecraft:oak_log", "Properties": {"axis": "y"}}
            }
        }
    },
    "minecraft:birch_tree_feature": {
        "type": "minecraft:tree",
        "config": {
            "decorators": [],
            "dirt_provider": {"type": "minecraft:simple_state_provider", "state": {"Name": "minecraft:dirt"}},
            "foliage_placer": {"type": "minecraft:blob_foliage_placer", "height": 3, "offset": 0, "radius": 2},
            "foliage_provider": {
                "type": "minecraft:simple_state_provider",
                "state": {"Name": "minecraft:birch_leaves", "Properties": {"distance": "7", "persistent": "false", "waterlogged": "false"}}
            },
            "force_dirt": False,
            "ignore_vines": True,
            "minimum_size": {"type": "minecraft:two_layers_feature_size", "limit": 1, "lower_size": 0, "upper_size": 1},
            "trunk_placer": {"type": "minecraft:straight_trunk_placer", "base_height": 5, "height_rand_a": 2, "height_rand_b": 0},
            "trunk_provider": {
                "type": "minecraft:simple_state_provider",
                "state": {"Name": "minecraft:birch_log", "Properties": {"axis": "y"}}
            }
        }
    }
}



def read(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def parse_id(value):
    if not isinstance(value, str) or ":" not in value:
        return None
    ns, name = value.split(":", 1)
    if ns != "sf_biomes" or not ID.fullmatch(name):
        return None
    return name


def block_state(block):
    if isinstance(block, str):
        name, states = block, {}
    elif isinstance(block, dict):
        name = block.get("name")
        states = block.get("states", {})
    else:
        return None
    if not isinstance(name, str):
        return None
    namespace, path = name.split(":", 1) if ":" in name else ("minecraft", name)
    if namespace == "sf_biomes":
        namespace = "nbport"
    if not re.fullmatch(r"[a-z0-9_.-]+", namespace) or not ID.fullmatch(path):
        return None
    properties = {}
    for key, value in states.items():
        properties[key.split(":")[-1]] = str(value).lower() if isinstance(value, bool) else str(value)
    state = {"Name": namespace + ":" + path}
    if properties:
        state["Properties"] = properties
    return state


class FeatureConverter:
    def __init__(self):
        self.documents = {}
        self.configured = {}
        self.resolution_cache = {}
        self.skipped_features = {}
        self.skipped_rules = []
        self.feature_types = Counter()
        self.feature_ids_by_type = {}
        self.feature_references = set()
        self.converted_rules = 0
        self.converted_placed = 0
        self.structure_features_converted = 0
        self.search_features_converted = 0
        self.fixed_grid_rules_converted = 0
        self.native_axis_scatter_rules_converted = 0
        self.native_scatter_features_converted = 0
        self.native_molang_scatter_features_converted = 0
        self.ore_features_converted = 0
        self.snap_surface_features_converted = 0
        self.biome_features = {name: [[] for _ in range(11)] for name in BIOME_NAMES}
        self.biome_tags = {}
        self.biome_load_errors = []
        self.vanilla_biome_modifiers = 0
        self.vanilla_biome_tag_counts = Counter()
        self.sapling_feature_ids = set()
        self.handled_sapling_growth_rules = []

    def load(self):
        for path in sorted((BP / "features").rglob("*.json")):
            try:
                document = read(path)
            except Exception as error:
                self.skipped_features[path.as_posix()] = "invalid JSON: " + str(error)
                continue
            for key, value in document.items():
                if key.startswith("minecraft:") and isinstance(value, dict) and "description" in value:
                    identifier = parse_id(value.get("description", {}).get("identifier"))
                    if identifier:
                        self.documents[identifier] = (key, value, path)
                        self.feature_types[key] += 1
                        self.feature_ids_by_type.setdefault(key, []).append(identifier)
                    break

    def load_biome_tags(self):
        for path in sorted((BP / "biomes").rglob("*.biome.json")):
            try:
                document = read(path)
                biome = document.get("minecraft:biome", {})
                description = biome.get("description", {})
                name = parse_id(description.get("identifier"))
                if name not in BIOME_NAMES:
                    continue
                components = biome.get("components", {})
                tag_component = components.get("minecraft:tags", {})
                source_tags = tag_component.get("tags", []) if isinstance(tag_component, dict) else []
                if not isinstance(source_tags, list):
                    self.biome_load_errors.append(f"{path.relative_to(BP).as_posix()}: biome tags are not an array")
                    continue
                tags = {tag for tag in source_tags if isinstance(tag, str)}
                tags.add("sf_biomes:" + name)
                self.biome_tags[name] = tags
            except Exception as error:
                self.biome_load_errors.append(f"{path.relative_to(BP).as_posix()}: {error}")

    def load_sapling_feature_ids(self):
        for path in sorted((BP / "blocks").rglob("*.block.json")):
            try:
                document = read(path)
                block = document.get("minecraft:block", {})
                components = block.get("components", {})
                sapling = components.get("sf_biomes:sapling")
                if not isinstance(sapling, dict):
                    continue
                raw_features = sapling.get("place_features", [])
                if not isinstance(raw_features, list):
                    continue
                for raw_feature in raw_features:
                    if not isinstance(raw_feature, str):
                        continue
                    try:
                        feature = json.loads(raw_feature)
                    except json.JSONDecodeError:
                        continue
                    feature_name = parse_id(feature.get("id"))
                    if feature_name:
                        self.sapling_feature_ids.add(feature_name)
            except Exception:
                continue

    def make_state_provider(self, source):
        if isinstance(source, list):
            entries = []
            for value in source:
                if not isinstance(value, dict):
                    continue
                state = block_state(value.get("block"))
                if state:
                    entries.append({"data": state, "weight": int(value.get("weight", 1))})
            if not entries:
                return None
            if len(entries) == 1:
                return {"type":"minecraft:simple_state_provider","state":entries[0]["data"]}
            return {"type":"minecraft:weighted_state_provider","entries":entries}
        state = block_state(source)
        return {"type":"minecraft:simple_state_provider","state":state} if state else None

    def inline_configured_feature(self, feature_id, active=None):
        if feature_id in VANILLA_INLINE_CONFIGURED_FEATURES:
            return copy.deepcopy(VANILLA_INLINE_CONFIGURED_FEATURES[feature_id])
        if not isinstance(feature_id, str) or feature_id not in self.configured:
            raise ValueError("Nested configured feature is unresolved: " + str(feature_id))

        active = set(active or ())
        if feature_id in active:
            raise ValueError("Cyclic nested configured feature: " + feature_id)
        active.add(feature_id)

        configured = copy.deepcopy(self.configured[feature_id])
        feature_type = configured.get("type")
        configuration = configured.get("config", {})

        if feature_type == "nbport:search_feature":
            configuration["feature"] = self.inline_configured_feature(configuration.get("feature"), active)
        elif feature_type in {"nbport:aggregate_feature", "nbport:sequence_feature"}:
            child_key = "features" if feature_type == "nbport:aggregate_feature" else "steps"
            for child in configuration.get(child_key, []):
                placed_feature = child.get("feature")
                if not isinstance(placed_feature, dict) or "feature" not in placed_feature:
                    raise ValueError("Nested PlacedFeature wrapper is missing in " + feature_id)
                placed_feature["feature"] = self.inline_configured_feature(placed_feature["feature"], active)
                if not isinstance(placed_feature.get("placement"), list):
                    raise ValueError("Nested PlacedFeature placement must be an array in " + feature_id)
        elif feature_type == "nbport:weighted_random_feature":
            for child in configuration.get("features", []):
                placed_feature = child.get("feature")
                if not isinstance(placed_feature, dict) or "feature" not in placed_feature:
                    raise ValueError("Weighted-random PlacedFeature wrapper is missing in " + feature_id)
                placed_feature["feature"] = self.inline_configured_feature(placed_feature["feature"], active)
                if not isinstance(placed_feature.get("placement"), list):
                    raise ValueError("Weighted-random PlacedFeature placement must be an array in " + feature_id)

        configured["config"] = configuration
        return configured

    def resolve(self, identifier, active=None):
        name = parse_id(identifier)
        if isinstance(name, str):
            self.feature_references.add(name)
        if not name:
            if isinstance(identifier, str) and identifier.startswith("minecraft:"):
                return [(identifier, [])], None
            return [], "not a source-pack feature identifier"
        if name in self.resolution_cache:
            return self.resolution_cache[name], None
        if active is None:
            active = set()
        if name in active:
            return [], "cyclic feature reference"
        if name not in self.documents:
            return [], "referenced feature definition not found"
        active = set(active)
        active.add(name)
        kind, source, path = self.documents[name]
        if kind == "minecraft:search_feature":
            target = source.get("places_feature")
            nested, error = self.resolve(target, active)
            if not nested:
                return [], error or "search_feature child could not be resolved"
            if len(nested) != 1:
                return [], "search_feature requires exactly one configured child feature"
            configured_child, child_modifiers = nested[0]
            if child_modifiers:
                return [], "search_feature child has placement modifiers; only configured features can be searched"
            volume = source.get("search_volume", {})
            if not isinstance(volume, dict):
                return [], "search_feature search_volume must be an object"
            minimum = volume.get("min")
            maximum = volume.get("max")
            if (
                not isinstance(minimum, list) or not isinstance(maximum, list)
                or len(minimum) != 3 or len(maximum) != 3
                or not all(isinstance(value, int) for value in minimum + maximum)
            ):
                return [], "search_feature min/max must be three-integer vectors"
            if any(minimum[index] > maximum[index] for index in range(3)):
                return [], "search_feature min coordinates must not exceed max coordinates"
            axis_map = {
                "+x":"east", "-x":"west",
                "+y":"up", "-y":"down",
                "+z":"south", "-z":"north"
            }
            search_axis = axis_map.get(source.get("search_axis"))
            if not search_axis:
                return [], "unsupported search_feature search_axis"
            try:
                required = int(source.get("required_successes", 1))
            except (TypeError, ValueError):
                return [], "search_feature required_successes must be an integer"
            if required < 1:
                return [], "search_feature required_successes must be positive"
            volume_size = 1
            for index in range(3):
                volume_size *= maximum[index] - minimum[index] + 1
            if required > volume_size:
                return [], "search_feature required_successes exceeds search volume size"

            feature_id = "nbport:" + name
            self.configured[feature_id] = {
                "type":"nbport:search_feature",
                "config":{
                    "feature":configured_child,
                    "min":minimum,
                    "max":maximum,
                    "search_axis":search_axis,
                    "required_successes":required
                }
            }
            self.search_features_converted += 1
            result = [(feature_id, [])]
            self.resolution_cache[name] = result
            return result, None

        if kind == "minecraft:structure_template_feature":
            structure_name = parse_id(source.get("structure_name"))
            if not structure_name:
                return [], "invalid or unsupported structure_name identifier"
            structure_path = RESOURCE / "data/nbport/structures" / (structure_name + ".nbt")
            if not structure_path.is_file():
                return [], "converted Java structure template is missing: " + structure_name

            constraints = source.get("constraints", {})
            if not isinstance(constraints, dict):
                constraints = {}
            intersection = constraints.get("block_intersection", {})
            if not isinstance(intersection, dict):
                intersection = {}
            allowlist = intersection.get("block_allowlist", intersection.get("block_whitelist", []))
            if not isinstance(allowlist, list):
                allowlist = []
            normalized_allowlist = []
            for block in allowlist:
                if isinstance(block, str) and ":" in block:
                    namespace, block_path = block.split(":", 1)
                    if namespace == "sf_biomes":
                        namespace = "nbport"
                    normalized_allowlist.append(namespace + ":" + block_path)

            facing = source.get("facing_direction", "random")
            if facing not in {"north", "south", "east", "west", "random"}:
                return [], "unsupported structure facing_direction: " + str(facing)
            try:
                adjustment_radius = max(0, min(16, int(source.get("adjustment_radius", 0))))
                ground_level = int(source.get("ground_level", 0))
            except (TypeError, ValueError):
                return [], "invalid structure adjustment_radius or ground_level"

            feature_id = "nbport:" + name
            self.configured[feature_id] = {
                "type": "nbport:structure_template",
                "config": {
                    "template": "nbport:" + structure_name,
                    "facing_direction": facing,
                    "adjustment_radius": adjustment_radius,
                    "ground_level": ground_level,
                    "rotate_around_center": bool(source.get("rotate_around_center", False)),
                    "grounded": "grounded" in constraints,
                    "unburied": "unburied" in constraints,
                    "leveled": "leveled" in constraints,
                    "max_steepness": int(constraints.get("leveled", {}).get("max_steepness", 2))
                        if isinstance(constraints.get("leveled", {}), dict) else 2,
                    "block_intersection_enabled": isinstance(constraints.get("block_intersection"), dict),
                    "block_allowlist": normalized_allowlist,
                    "only_check_motion_blocking_blocks": bool(intersection.get("only_check_intersection_for_motion_blocking_blocks", True))
                }
            }
            self.structure_features_converted += 1
            result = [(feature_id, [])]
            self.resolution_cache[name] = result
            return result, None
        if kind == "minecraft:ore_feature":
            size = source.get("count")
            if not isinstance(size, int) or isinstance(size, bool) or size < 1 or size > 256:
                return [], "ore_feature size must be an integer from 1 through 256"
            targets = []
            for rule in source.get("replace_rules", []):
                if not isinstance(rule, dict):
                    return [], "invalid ore_feature replace rule"
                placed_state = block_state(rule.get("places_block"))
                if not placed_state:
                    return [], "unsupported ore_feature placed block state"
                may_replace = rule.get("may_replace", [])
                if not isinstance(may_replace, list) or not may_replace:
                    return [], "ore_feature replace rule has no may_replace blocks"
                for replace_block in may_replace:
                    replace_state = block_state(replace_block)
                    if not replace_state:
                        return [], "unsupported ore_feature may_replace block"
                    if replace_state.get("Properties"):
                        return [], "ore_feature may_replace block-state predicates require a custom RuleTest"
                    targets.append({
                        "target": {
                            "predicate_type":"minecraft:block_match",
                            "block":replace_state["Name"]
                        },
                        "state":placed_state
                    })
            if not targets:
                return [], "ore_feature has no valid replacement targets"
            discard_chance = source.get("discard_chance_on_air_exposure", 0.0)
            if not isinstance(discard_chance, (int,float)) or not 0.0 <= discard_chance <= 1.0:
                return [], "invalid ore_feature discard_chance_on_air_exposure"
            configured = {
                "type": "nbport:large_ore" if size > 64 else "minecraft:ore",
                "config": {
                    "size":size,
                    "discard_chance_on_air_exposure":float(discard_chance),
                    "targets":targets
                }
            }
            feature_id = "nbport:" + name
            self.configured[feature_id] = configured
            result = [(feature_id, [])]
            self.resolution_cache[name] = result
            self.ore_features_converted += 1
            return result, None
        if kind == "minecraft:single_block_feature":
            provider = self.make_state_provider(source.get("places_block"))
            if provider is None:
                return [], "unsupported or missing block state provider"

            def normalize_block_ids(values, label):
                if not isinstance(values, list):
                    raise ValueError(label + " must be an array")
                normalized = []
                for value in values:
                    if not isinstance(value, str):
                        raise ValueError(label + " contains a non-string block id")
                    namespace, block_name = value.split(":", 1) if ":" in value else ("minecraft", value)
                    if namespace == "sf_biomes":
                        namespace = "nbport"
                    if not re.fullmatch(r"[a-z0-9_.-]+", namespace) or not ID.fullmatch(block_name):
                        raise ValueError(label + " has invalid block id: " + value)
                    normalized.append(namespace + ":" + block_name)
                return sorted(set(normalized))

            def normalize_attachment_blocks(values, label):
                if not isinstance(values, list):
                    raise ValueError(label + " must be an array")
                normalized = []
                for value in values:
                    if isinstance(value, str):
                        block_name = value
                        states = {}
                    elif isinstance(value, dict):
                        block_name = value.get("name")
                        source_states = value.get("states", {})
                        if not isinstance(source_states, dict):
                            raise ValueError(label + " block states must be an object")
                        states = {}
                        for state_name, state_value in source_states.items():
                            if not isinstance(state_name, str) or not isinstance(state_value, (str, int, float, bool)):
                                raise ValueError(label + " contains an invalid block-state predicate")
                            key = state_name.split(":")[-1]
                            states[key] = str(state_value).lower() if isinstance(state_value, bool) else str(state_value)
                    else:
                        raise ValueError(label + " entries must be block ids or block-state objects")

                    if not isinstance(block_name, str):
                        raise ValueError(label + " object is missing its block name")
                    namespace, block_path = block_name.split(":", 1) if ":" in block_name else ("minecraft", block_name)
                    if namespace == "sf_biomes":
                        namespace = "nbport"
                    if not re.fullmatch(r"[a-z0-9_.-]+", namespace) or not ID.fullmatch(block_path):
                        raise ValueError(label + " has invalid block id: " + block_name)
                    normalized.append({
                        "block": namespace + ":" + block_path,
                        "states": dict(sorted(states.items()))
                    })
                unique = {
                    json.dumps(entry, sort_keys=True, separators=(",", ":")): entry
                    for entry in normalized
                }
                return [unique[key] for key in sorted(unique)]

            may_replace = source.get("may_replace", [])
            if may_replace is None:
                may_replace = []
            try:
                normalized_replace = normalize_block_ids(may_replace, "single_block_feature may_replace")
            except ValueError as error:
                return [], str(error)

            attachment = source.get("may_attach_to", {})
            if attachment is None:
                attachment = {}
            if not isinstance(attachment, dict):
                return [], "single_block_feature may_attach_to must be an object"
            try:
                minimum_sides = attachment.get("min_sides_must_attach", 0)
                if not isinstance(minimum_sides, int) or isinstance(minimum_sides, bool) or not 0 <= minimum_sides <= 6:
                    raise ValueError("single_block_feature min_sides_must_attach must be an integer from 0 through 6")
                auto_rotate = attachment.get("auto_rotate", False)
                if not isinstance(auto_rotate, bool):
                    raise ValueError("single_block_feature auto_rotate must be a boolean")
                side_blocks = normalize_attachment_blocks(
                    attachment.get("sides", []),
                    "single_block_feature may_attach_to.sides"
                )
                allowed_sides = {"top", "bottom", "north", "south", "east", "west"}
                attach_to = {}
                for side, values in attachment.items():
                    if side in {"min_sides_must_attach", "auto_rotate", "sides"}:
                        continue
                    if side not in allowed_sides:
                        raise ValueError("single_block_feature has unsupported may_attach_to side: " + str(side))
                    attach_to[side] = normalize_attachment_blocks(
                        values,
                        "single_block_feature may_attach_to." + side
                    )
                if minimum_sides > 0 and not attach_to and not side_blocks:
                    raise ValueError("single_block_feature requires attachment sides but none were provided")
                if auto_rotate and not side_blocks:
                    raise ValueError("single_block_feature auto_rotate requires a sides block list")
            except ValueError as error:
                return [], str(error)

            configured = {
                "type": "nbport:single_block",
                "config": {
                    "to_place": provider,
                    "may_replace": normalized_replace,
                    "may_attach_to": attach_to,
                    "side_blocks": side_blocks,
                    "auto_rotate": auto_rotate,
                    "min_sides_must_attach": minimum_sides,
                    "enforce_placement_rules": bool(source.get("enforce_placement_rules", True)),
                    "enforce_survivability_rules": bool(source.get("enforce_survivability_rules", True)),
                    "randomize_rotation": bool(source.get("randomize_rotation", False))
                }
            }
            feature_id = "nbport:" + name
            self.configured[feature_id] = configured
            result = [(feature_id, [])]
            self.resolution_cache[name] = result
            return result, None
        if kind == "minecraft:weighted_random_feature":
            entries = source.get("features", [])
            choices = []
            for entry in entries:
                if not isinstance(entry, list) or len(entry) != 2:
                    return [], "invalid weighted_random_feature entry"
                target, weight = entry
                try:
                    weight = float(weight)
                except (TypeError, ValueError):
                    return [], "non-numeric weighted_random_feature weight"
                if weight <= 0:
                    continue
                nested, error = self.resolve(target, active)
                if len(nested) != 1:
                    return [], error or "weighted feature branch must resolve to one configured child"
                child_feature, child_modifiers = nested[0]
                placement = [
                    {key: value for key, value in modifier.items() if key != "_after_rule"}
                    for modifier in child_modifiers
                ]
                choices.append({
                    "feature": {
                        "feature": child_feature,
                        "placement": placement
                    },
                    "weight": weight
                })
            if not choices:
                return [], "weighted_random_feature has no valid positive-weight entries"
            feature_id = "nbport:" + name
            self.configured[feature_id] = {
                "type": "nbport:weighted_random_feature",
                "config": {"features": choices}
            }
            result = [(feature_id, [])]
            self.resolution_cache[name] = result
            return result, None
        if kind in ("minecraft:scatter_feature", "minecraft:snap_to_surface_feature"):
            target = source.get("feature_to_snap") if kind == "minecraft:snap_to_surface_feature" else source.get("places_feature")
            result, error = self.resolve(target, active)
            if not result:
                return [], error or "nested feature unresolved"
            if kind == "minecraft:search_feature":
                return [], "search feature requires Java environment-scan placement semantics"

            modifiers = []
            if kind == "minecraft:scatter_feature":
                iteration_source = source.get("iterations", 1)
                count, error = self.count_modifier(iteration_source)
                iterations_expression = ""
                if error:
                    if isinstance(iteration_source, str):
                        iterations_expression = iteration_source
                        count = None
                    else:
                        return [], error

                evaluation_order = source.get("coordinate_eval_order", "xzy")
                if not isinstance(evaluation_order, str) or len(evaluation_order) != 3 or set(evaluation_order) != {"x", "y", "z"}:
                    return [], "invalid scatter coordinate_eval_order"

                axes = {}
                for coordinate in ("x", "y", "z"):
                    axis, axis_error = self.bedrock_axis(source.get(coordinate, 0), coordinate)
                    if axis_error:
                        return [], axis_error
                    axes[coordinate] = axis

                chance = source.get("scatter_chance")
                if isinstance(chance, dict):
                    numerator = chance.get("numerator")
                    denominator = chance.get("denominator")
                    if not isinstance(numerator, int) or not isinstance(denominator, int) or denominator <= 0 or numerator < 0 or numerator > denominator:
                        return [], "invalid scatter_chance fraction"
                    chance = numerator / denominator
                elif isinstance(chance, (int, float)):
                    if not 0 <= chance <= 100:
                        return [], "scatter_chance must be between 0 and 100 percent"
                    chance = float(chance) / 100.0
                elif chance is not None:
                    return [], "unsupported Molang scatter_chance expression"

                if isinstance(chance, (int, float)) and chance < 1:
                    modifiers.append({"type": "nbport:random_chance", "chance": float(chance)})

                scatter_modifier = {
                    "type": "nbport:bedrock_scatter",
                    "iterations": count["count"] if count else 1,
                    "coordinate_eval_order": evaluation_order,
                    "x": axes["x"],
                    "y": axes["y"],
                    "z": axes["z"]
                }
                if iterations_expression:
                    scatter_modifier["iterations_expression"] = iterations_expression
                    self.native_molang_scatter_features_converted += 1
                else:
                    self.native_scatter_features_converted += 1
                modifiers.append(scatter_modifier)

            if kind == "minecraft:snap_to_surface_feature":
                surface = source.get("surface", "floor")
                if surface not in {"floor", "ceiling"}:
                    return [], "unsupported snap_to_surface surface: " + str(surface)
                try:
                    max_steps = int(source.get("vertical_search_range", 1))
                except (TypeError, ValueError):
                    return [], "invalid snap_to_surface vertical_search_range"
                if not 1 <= max_steps <= 256:
                    return [], "snap_to_surface vertical_search_range must be between 1 and 256"

                allowed_blocks = source.get("allowed_surface_blocks", [])
                if allowed_blocks is None:
                    allowed_blocks = []
                if not isinstance(allowed_blocks, list):
                    return [], "snap_to_surface allowed_surface_blocks must be an array"
                normalized_blocks = []
                for block in allowed_blocks:
                    if not isinstance(block, str):
                        return [], "invalid snap_to_surface allowed surface block"
                    namespace, block_path = block.split(":", 1) if ":" in block else ("minecraft", block)
                    if namespace == "sf_biomes":
                        namespace = "nbport"
                    if not re.fullmatch(r"[a-z0-9_.-]+", namespace) or not ID.fullmatch(block_path):
                        return [], "invalid snap_to_surface allowed surface block: " + block
                    normalized_blocks.append(namespace + ":" + block_path)

                direction = "down" if surface == "floor" else "up"
                modifiers.append({
                    "_after_rule": True,
                    "type": "nbport:environment_scan",
                    "direction_of_search": direction,
                    "max_steps": max_steps,
                    "target_blocks": sorted(set(normalized_blocks)),
                    "allow_underwater_placement": bool(source.get("allow_underwater_placement", False)),
                    "allow_air_placement": bool(source.get("allow_air_placement", True))
                })
                self.snap_surface_features_converted += 1

            merged_results = []
            for feature, local_modifiers in result:
                before = [modifier for modifier in local_modifiers if not modifier.get("_after_rule")]
                after = [modifier for modifier in local_modifiers if modifier.get("_after_rule")]
                merged_results.append((feature, before + modifiers + after))
            return merged_results, None
        if kind == "minecraft:sequence_feature":
            children = source.get("features", [])
            if not isinstance(children, list) or not children:
                return [], "sequence_feature has no child features"

            sequence_steps = []
            for target in children:
                nested, error = self.resolve(target, active)
                if len(nested) != 1:
                    return [], error or "sequence child must resolve to exactly one configured feature"
                child_feature, child_modifiers = nested[0]
                placement = [
                    {key: value for key, value in modifier.items() if key != "_after_rule"}
                    for modifier in child_modifiers
                ]
                sequence_steps.append({
                    "feature": child_feature,
                    "placement": placement
                })

            feature_id = "nbport:" + name
            self.configured[feature_id] = {
                "type": "nbport:sequence_feature",
                "config": {"steps": sequence_steps}
            }
            result = [(feature_id, [])]
            self.resolution_cache[name] = result
            return result, None

        if kind == "minecraft:aggregate_feature":
            children = []
            for target in source.get("features", []):
                nested, error = self.resolve(target, active)
                if not nested:
                    return [], error or "aggregate child unresolved"
                for child_feature, child_modifiers in nested:
                    placement = [
                        {key: value for key, value in modifier.items() if key != "_after_rule"}
                        for modifier in child_modifiers
                    ]
                    children.append({"feature": child_feature, "placement": placement})
            if not children:
                return [], "aggregate_feature has no valid child features"
            early_out = source.get("early_out", "none")
            if early_out not in {"none", "first_failure", "first_success"}:
                return [], "unsupported aggregate_feature early_out mode: " + str(early_out)
            feature_id = "nbport:" + name
            self.configured[feature_id] = {
                "type": "nbport:aggregate_feature",
                "config": {"features": children, "early_out": early_out}
            }
            result = [(feature_id, [])]
            self.resolution_cache[name] = result
            return result, None
        reason = "unsupported Bedrock feature type " + kind
        self.skipped_features[name] = reason
        return [], reason

    def evaluate_biome_filter(self, expression, tags):
        if isinstance(expression, list):
            results = [self.evaluate_biome_filter(item, tags) for item in expression]
            if any(result is False for result in results):
                return False
            return True if all(result is True for result in results) else None

        if not isinstance(expression, dict):
            return None

        if "test" in expression:
            if expression.get("test") != "has_biome_tag":
                return None
            target = expression.get("value")
            if not isinstance(target, str):
                return None
            operator = expression.get("operator", "==")
            present = target in tags
            if operator == "==":
                return present
            if operator == "!=":
                return not present
            return None

        for key in ("all_of", "any_of", "none_of"):
            if key not in expression:
                continue
            children = expression[key]
            if not isinstance(children, list):
                return None
            results = [self.evaluate_biome_filter(item, tags) for item in children]
            if key == "all_of":
                if any(result is False for result in results):
                    return False
                return True if all(result is True for result in results) else None
            if key == "any_of":
                if any(result is True for result in results):
                    return True
                return False if all(result is False for result in results) else None
            if any(result is True for result in results):
                return False
            return True if all(result is False for result in results) else None

        return None

    def vanilla_biome_tag(self, expression):
        category_tags = {
            "plains": "#minecraft:is_plains",
            "savanna": "#minecraft:is_savanna",
            "forest": "#minecraft:is_forest",
            "river": "#nbport:river_non_frozen",
            "swamp": "#nbport:swamp"
        }
        excluded_tags = {"taiga", "mega_taiga", "mega_taiga_hills", "frozen"}

        def flatten(node):
            if isinstance(node, list):
                result = []
                for child in node:
                    nested = flatten(child)
                    if nested is None:
                        return None
                    result.extend(nested)
                return result
            if not isinstance(node, dict):
                return None
            if "all_of" in node:
                if len(node) != 1 or not isinstance(node["all_of"], list):
                    return None
                return flatten(node["all_of"])
            if node.get("test") != "has_biome_tag":
                return None
            value = node.get("value")
            operator = node.get("operator", "==")
            if not isinstance(value, str) or operator not in {"==", "!="}:
                return None
            return [(operator, value)]

        predicates = flatten(expression)
        if predicates is None:
            return None

        positive = [value for operator, value in predicates if operator == "=="]
        negative = [value for operator, value in predicates if operator == "!="]
        if len(positive) != 1 or positive[0] not in category_tags:
            return None
        if any(value not in excluded_tags and not value.startswith("sf_biomes:") for value in negative):
            return None
        return category_tags[positive[0]]

    def biome_names(self, value):
        if not self.biome_tags:
            return set(), "no source biome tag definitions were loaded"

        found = set()
        for name, tags in self.biome_tags.items():
            matches = self.evaluate_biome_filter(value, tags)
            if matches is None:
                return set(), "unsupported biome_filter expression"
            if matches:
                found.add(name)
        return found, None

    def count_modifier(self, value):
        if isinstance(value, int):
            if value < 0:
                return None, "scatter iterations cannot be negative"
            if value == 0:
                return {"type":"minecraft:count","count":0}, None
            if value == 1:
                return None, None
            return {"type":"minecraft:count","count":value}, None
        if isinstance(value, str):
            random_count = re.fullmatch(r"\s*math\.random_integer\(\s*(\d+)\s*,\s*(\d+)\s*\)\s*", value)
            if not random_count:
                return None, "dynamic Molang iteration expression"
            minimum, maximum = map(int, random_count.groups())
            if minimum < 0 or maximum < minimum:
                return None, "invalid random_integer iteration bounds"
            if minimum == maximum:
                return ({"type":"minecraft:count","count":minimum} if minimum > 1 else None), None
            return {
                "type":"minecraft:count",
                "count":{"type":"minecraft:uniform","min_inclusive":minimum,"max_inclusive":maximum}
            }, None
        return None, "unsupported iteration value"

    def bedrock_axis(self, value, coordinate):
        if isinstance(value, int) and not isinstance(value, bool):
            return {"distribution":"fixed","min":value,"max":value}, None
        if isinstance(value, str):
            random_integer = re.fullmatch(r"\s*math\.random_integer\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*", value)
            if random_integer:
                minimum, maximum = map(int, random_integer.groups())
                if minimum > maximum:
                    return None, f"invalid {coordinate} random_integer bounds"
                return {"distribution":"uniform_inclusive","min":minimum,"max":maximum}, None
            if "heightmap" in value:
                offset_match = re.search(r"heightmap\s*\([^)]*\)\s*([+-]\s*\d+)?\s*$", value)
                offset = int(offset_match.group(1).replace(" ", "")) if offset_match and offset_match.group(1) else 0
                return {"distribution":"heightmap","min":offset,"max":offset}, None
            return None, f"unsupported {coordinate} Molang coordinate expression"
        if isinstance(value, dict):
            distribution = value.get("distribution")
            extent = value.get("extent")
            if distribution not in {"uniform", "gaussian", "inverse_gaussian", "triangle", "fixed_grid", "jittered_grid"}:
                return None, f"unsupported {coordinate} distribution type: {distribution}"
            if not isinstance(extent, list) or len(extent) != 2 or not all(isinstance(item, int) and not isinstance(item, bool) for item in extent):
                return None, f"invalid {coordinate} distribution extent"
            minimum, maximum = extent
            if minimum > maximum:
                return None, f"invalid {coordinate} distribution bounds"
            result = {"distribution":distribution,"min":minimum,"max":maximum}
            if distribution in {"fixed_grid", "jittered_grid"}:
                step = value.get("step_size", 1)
                offset = value.get("grid_offset", 0)
                if not isinstance(step, int) or step < 1 or not isinstance(offset, int):
                    return None, f"invalid {coordinate} grid step_size or grid_offset"
                result["step_size"] = step
                result["grid_offset"] = offset
            return result, None
        return None, f"unsupported {coordinate} coordinate definition"

    def rule_modifiers(self, source):
        distribution = source.get("distribution", {})
        if not isinstance(distribution, dict):
            return None, "feature-rule distribution must be an object"

        iteration_source = distribution.get("iterations", 1)
        count, error = self.count_modifier(iteration_source)
        iterations_expression = ""
        if error:
            if isinstance(iteration_source, str):
                iterations_expression = iteration_source
                count = None
            else:
                return None, error
        iterations = count["count"] if count else 1

        axes = {}
        axis_errors = []
        for coordinate in ("x","y","z"):
            axis, axis_error = self.bedrock_axis(distribution.get(coordinate, 0), coordinate)
            if axis_error:
                axis_errors.append(axis_error)
            else:
                axes[coordinate] = axis

        has_fixed_grid = any(axis.get("distribution") in {"fixed_grid", "jittered_grid"} for axis in axes.values())
        if has_fixed_grid:
            if axis_errors:
                return None, axis_errors[0]
            evaluation_order = distribution.get("coordinate_eval_order", "xzy")
            if not isinstance(evaluation_order, str) or len(evaluation_order) != 3 or set(evaluation_order) != {"x","y","z"}:
                return None, "invalid coordinate_eval_order"
            modifiers = []
            chance = distribution.get("scatter_chance")
            if isinstance(chance, dict):
                numerator = chance.get("numerator")
                denominator = chance.get("denominator")
                if not isinstance(numerator, int) or not isinstance(denominator, int) or denominator <= 0 or numerator < 0 or numerator > denominator:
                    return None, "invalid scatter_chance fraction"
                chance = numerator / denominator
                chance /= 100.0 if chance > 1 else 1.0
            elif isinstance(chance, (int,float)):
                if not 0 <= chance <= 100:
                    return None, "scatter_chance must be between 0 and 100 percent"
                chance = float(chance) / 100.0
            elif chance is not None:
                return None, "unsupported Molang scatter_chance expression"
            if isinstance(chance, (int,float)) and chance < 1:
                modifiers.append({"type":"nbport:random_chance","chance":float(chance)})
            scatter_modifier = {
                "type":"nbport:bedrock_scatter",
                "iterations":iterations,
                "coordinate_eval_order":evaluation_order,
                "x":axes["x"],
                "y":axes["y"],
                "z":axes["z"]
            }
            if iterations_expression:
                scatter_modifier["iterations_expression"] = iterations_expression
            modifiers.append(scatter_modifier)
            self.fixed_grid_rules_converted += 1
            return modifiers, None

        if iterations_expression or any(isinstance(distribution.get(axis), dict) for axis in ("x", "y", "z")):
            if axis_errors:
                return None, axis_errors[0]
            evaluation_order = distribution.get("coordinate_eval_order", "xzy")
            if not isinstance(evaluation_order, str) or len(evaluation_order) != 3 or set(evaluation_order) != {"x", "y", "z"}:
                return None, "invalid coordinate_eval_order"
            if not all(axes[axis]["distribution"] in {"fixed", "uniform", "uniform_inclusive", "gaussian", "inverse_gaussian", "triangle", "jittered_grid", "heightmap"} for axis in ("x", "y", "z")):
                return None, "unsupported axis distribution combination for native Bedrock scatter"
            iterations = count["count"] if count else 1
            modifiers = []
            chance = distribution.get("scatter_chance")
            if isinstance(chance, dict):
                numerator = chance.get("numerator")
                denominator = chance.get("denominator")
                if not isinstance(numerator, int) or not isinstance(denominator, int) or denominator <= 0 or numerator < 0 or numerator > denominator:
                    return None, "invalid scatter_chance fraction"
                chance = numerator / denominator
                chance /= 100.0 if chance > 1 else 1.0
            elif isinstance(chance, (int, float)):
                if not 0 <= chance <= 100:
                    return None, "scatter_chance must be between 0 and 100 percent"
                chance = float(chance) / 100.0
            elif chance is not None:
                return None, "unsupported Molang scatter_chance expression"
            if isinstance(chance, (int, float)) and chance < 1:
                modifiers.append({"type": "nbport:random_chance", "chance": float(chance)})
            scatter_modifier = {
                "type": "nbport:bedrock_scatter",
                "iterations": iterations,
                "coordinate_eval_order": evaluation_order,
                "x": axes["x"],
                "y": axes["y"],
                "z": axes["z"]
            }
            if iterations_expression:
                scatter_modifier["iterations_expression"] = iterations_expression
            modifiers.append(scatter_modifier)
            self.native_axis_scatter_rules_converted += 1
            return modifiers, None

        modifiers = []
        if count:
            modifiers.append(count)
        chance = distribution.get("scatter_chance")
        if isinstance(chance, (int, float)):
            if not 0 <= chance <= 100:
                return None, "scatter_chance must be between 0 and 100 percent"
            if chance < 100:
                modifiers.append({"type":"nbport:random_chance","chance":float(chance) / 100.0})
        x = distribution.get("x", 0)
        z = distribution.get("z", 0)
        if isinstance(x, dict) or isinstance(z, dict):
            if not isinstance(x, dict) or not isinstance(z, dict):
                return None, "feature-rule x/z distributions must both be defined"
            x_extent = x.get("extent")
            z_extent = z.get("extent")
            if x.get("distribution") != "uniform" or z.get("distribution") != "uniform":
                return None, "non-uniform feature-rule x/z distribution"
            if x_extent == [0,15] and z_extent == [0,15]:
                modifiers.append({"type":"minecraft:in_square"})
            elif x_extent == z_extent and isinstance(x_extent, list) and len(x_extent) == 2:
                minimum, maximum = x_extent
                if not all(isinstance(value, int) for value in (minimum, maximum)) or minimum < -16 or maximum > 16 or minimum > maximum:
                    return None, "feature-rule x/z uniform extent is outside Java random_offset bounds"
                if minimum != 0 or maximum != 0:
                    modifiers.append({
                        "type":"minecraft:random_offset",
                        "xz_spread":{"type":"minecraft:uniform","min_inclusive":minimum,"max_inclusive":maximum},
                        "y_spread":0
                    })
            else:
                return None, "feature-rule x/z extent has no exact Java placement equivalent"
        elif isinstance(x, int) and isinstance(z, int) and x == z and -16 <= x <= 16:
            if x != 0:
                modifiers.append({"type":"minecraft:random_offset","xz_spread":x,"y_spread":0})
        elif x not in (None,0) or z not in (None,0):
            return None, "numeric feature-rule x/z offsets cannot share one Java xz provider"
        y = distribution.get("y")
        if isinstance(y, str) and "heightmap" in y:
            modifiers.append({"type":"minecraft:heightmap","heightmap":"WORLD_SURFACE_WG"})
        elif isinstance(y, int) and -16 <= y <= 16:
            if y != 0:
                modifiers.append({"type":"minecraft:random_offset","xz_spread":0,"y_spread":y})
        elif isinstance(y, dict):
            extent = y.get("extent")
            if y.get("distribution") != "uniform" or not isinstance(extent, list) or len(extent) != 2:
                return None, "feature-rule y distribution is not a Java uniform IntProvider"
            minimum, maximum = extent
            if not all(isinstance(value, int) for value in (minimum, maximum)) or minimum < -16 or maximum > 16 or minimum > maximum:
                return None, "feature-rule y uniform extent is outside Java random_offset bounds"
            modifiers.append({
                "type":"minecraft:random_offset",
                "xz_spread":0,
                "y_spread":{"type":"minecraft:uniform","min_inclusive":minimum,"max_inclusive":maximum}
            })
        elif y not in (None, 0):
            return None, "feature-rule y expression needs a Java heightmap/offset translation"
        return modifiers, None

    def placement_step(self, placement_pass):
        if placement_pass == "before_surface_pass":
            return 2
        if placement_pass == "surface_pass":
            return 9
        if placement_pass == "after_surface_pass":
            return 9
        return 9

    def convert_rules(self):
        for path in sorted((BP / "feature_rules").rglob("*.json")):
            try:
                document = read(path)
                source = next((v for k,v in document.items() if k == "minecraft:feature_rules"), None)
                if not isinstance(source, dict):
                    self.skipped_rules.append({"source":path.relative_to(BP).as_posix(),"reason":"unknown rule type"})
                    continue
                description = source.get("description", {})
                rule_name = parse_id(description.get("identifier"))
                relative_source = path.relative_to(BP).as_posix()
                if relative_source.startswith("feature_rules/sapling_grow/"):
                    sapling_feature = parse_id(description.get("places_feature"))
                    if sapling_feature not in self.sapling_feature_ids:
                        self.skipped_rules.append({
                            "source": relative_source,
                            "reason": "sapling growth feature is not declared by a source sapling component"
                        })
                        continue
                    nested, error = self.resolve(description.get("places_feature"))
                    if len(nested) != 1:
                        self.skipped_rules.append({
                            "source": relative_source,
                            "reason": error or "sapling structure feature could not be converted"
                        })
                        continue
                    self.handled_sapling_growth_rules.append({
                        "source": relative_source,
                        "feature": description.get("places_feature")
                    })
                    continue
                if not rule_name:
                    self.skipped_rules.append({"source":path.relative_to(BP).as_posix(),"reason":"invalid rule identifier"})
                    continue
                target = description.get("places_feature")
                resolved, error = self.resolve(target)
                if not resolved:
                    self.skipped_rules.append({"source":path.relative_to(BP).as_posix(),"reason":error})
                    continue
                distribution, error = self.rule_modifiers(source)
                if distribution is None:
                    self.skipped_rules.append({"source":path.relative_to(BP).as_posix(),"reason":error})
                    continue
                filters = source.get("conditions",{}).get("minecraft:biome_filter",{})
                biomes, biome_filter_error = self.biome_names(filters)
                if biome_filter_error:
                    self.skipped_rules.append({"source":path.relative_to(BP).as_posix(),"reason":biome_filter_error})
                    continue
                vanilla_biome_tag = self.vanilla_biome_tag(filters)
                if not biomes and not vanilla_biome_tag:
                    self.skipped_rules.append({"source":path.relative_to(BP).as_posix(),"reason":"biome_filter matches no addon biome and has no supported vanilla biome-tag mapping"})
                    continue
                for index,(configured_id,nested_modifiers) in enumerate(resolved):
                    placed_name = rule_name if len(resolved)==1 else f"{rule_name}_{index}"
                    placed_id = "nbport:" + placed_name
                    before_rule = [
                        {key:value for key,value in modifier.items() if key != "_after_rule"}
                        for modifier in nested_modifiers if not modifier.get("_after_rule")
                    ]
                    after_rule = [
                        {key:value for key,value in modifier.items() if key != "_after_rule"}
                        for modifier in nested_modifiers if modifier.get("_after_rule")
                    ]
                    placement = before_rule + list(distribution)
                    bedrock_scatter = any(m.get("type")=="nbport:bedrock_scatter" for m in placement)
                    if not bedrock_scatter and not any(m.get("type")=="minecraft:in_square" for m in placement):
                        placement.append({"type":"minecraft:in_square"})
                    if not bedrock_scatter and not any(m.get("type")=="minecraft:heightmap" for m in placement):
                        placement.append({"type":"minecraft:heightmap","heightmap":"WORLD_SURFACE_WG"})
                    placement.extend(after_rule)
                    placement.append({"type":"minecraft:biome"})
                    write(FEATURE_ROOT / "placed_feature" / (placed_name + ".json"), {
                        "feature":configured_id,
                        "placement":placement
                    })
                    self.converted_placed += 1
                    step = self.placement_step(source.get("conditions",{}).get("placement_pass"))
                    for biome in biomes:
                        self.biome_features[biome][step].append(placed_id)
                    if vanilla_biome_tag:
                        step_names = [
                            "raw_generation", "lakes", "local_modifications",
                            "underground_structures", "surface_structures", "strongholds",
                            "underground_ores", "underground_decoration", "fluid_springs",
                            "vegetal_decoration", "top_layer_modification"
                        ]
                        modifier_name = placed_name + "_vanilla"
                        write(RESOURCE / "data/nbport/forge/biome_modifier" / (modifier_name + ".json"), {
                            "type": "forge:add_features",
                            "biomes": vanilla_biome_tag,
                            "features": placed_id,
                            "step": step_names[step]
                        })
                        self.vanilla_biome_modifiers += 1
                        self.vanilla_biome_tag_counts[vanilla_biome_tag] += 1
                self.converted_rules += 1
            except Exception as error:
                self.skipped_rules.append({"source":path.relative_to(BP).as_posix(),"reason":str(error)})

    def write_biome_features(self):
        for name, features in self.biome_features.items():
            path = BIOME_ROOT / (name + ".json")
            if path.exists():
                data = read(path)
                data["features"] = features
                write(path, data)

    def write_report(self):
        report = {
            "source_feature_definitions":len(self.documents),
            "source_feature_type_counts":dict(sorted(self.feature_types.items())),
            "source_feature_ids_by_type":{key:sorted(values) for key,values in sorted(self.feature_ids_by_type.items())},
            "source_feature_references_from_rules":len(self.feature_references),
            "referenced_feature_definitions_missing":sorted(self.feature_references - set(self.documents)),
            "source_biomes_with_tags":len(self.biome_tags),
            "source_feature_rules":len(list((BP/"feature_rules").rglob("*.json"))),
            "configured_features":len(self.configured),
            "converted_feature_rules":self.converted_rules,
            "generated_placed_features":self.converted_placed,
            "vanilla_biome_modifiers":self.vanilla_biome_modifiers,
            "vanilla_biome_tag_counts":dict(sorted(self.vanilla_biome_tag_counts.items())),
            "sapling_growth_rules_handled_by_block_component":len(self.handled_sapling_growth_rules),
            "sapling_growth_rules":self.handled_sapling_growth_rules,
            "skipped_source_features":self.skipped_features,
            "skipped_feature_rules":self.skipped_rules,
            "skipped_feature_rule_reason_counts":dict(Counter(entry.get("reason", "unknown") for entry in self.skipped_rules)),
            "skipped_feature_definition_reason_counts":dict(Counter(self.skipped_features.values())),
            "structure_template_features_converted":self.structure_features_converted,
            "fixed_grid_feature_rules_converted":self.fixed_grid_rules_converted,
            "native_axis_scatter_feature_rules_converted":self.native_axis_scatter_rules_converted,
            "native_scatter_features_converted":self.native_scatter_features_converted,
            "native_molang_scatter_features_converted":self.native_molang_scatter_features_converted,
            "ore_features_converted":self.ore_features_converted,
            "large_ore_features_converted":sum(
                1 for value in self.configured.values() if value.get("type") == "nbport:large_ore"
            ),
            "sequence_features_converted":sum(
                1 for value in self.configured.values() if value.get("type") == "nbport:sequence_feature"
            ),
            "snap_surface_features_converted":self.snap_surface_features_converted,
            "search_features_converted":self.search_features_converted,
            "limitations":[
                "Structure-template features now use converted Java NBT templates and a native Forge placement feature.",
                "Search features whose children require their own placement-modifier pipelines are reported as unsupported; direct configured-feature children use a native ordered search wrapper.",
                "Aggregate and weighted-random features execute nested placed-feature pipelines through native Forge wrappers.",
                "Sequence features support fixed one-placement single-block/scatter chains with deterministic offsets; chains requiring runtime-dependent output positions remain unsupported.",
                "Single-block features preserve may_replace, randomized horizontal facing and survival enforcement; Bedrock-specific placement and attachment checks are approximated by Java state survival and still require parity testing.",
                "Source vanilla-biome feature rules are emitted as Forge biome modifiers only for the verified plains, savanna and forest tag patterns; other vanilla tags remain unsupported.",
                "Surface placement pass mapping is a best-effort mapping to Java generation steps and needs exact visual/worldgen validation."
            ]
        }
        write(RESOURCE / "nbport_feature_conversion_report.json", report)

    def run(self):
        self.load()
        self.load_sapling_feature_ids()
        self.load_biome_tags()
        missing_biomes = sorted(BIOME_NAMES - set(self.biome_tags))
        if missing_biomes or self.biome_load_errors:
            details = "; ".join(self.biome_load_errors)
            raise RuntimeError(
                "Could not load all source biome tag definitions. "
                + "Missing: " + ", ".join(missing_biomes)
                + (". " + details if details else "")
            )
        self.convert_rules()
        write(RESOURCE / "data/nbport/tags/worldgen/biome/river_non_frozen.json", {
            "replace": False,
            "values": ["minecraft:river"]
        })
        write(RESOURCE / "data/nbport/tags/worldgen/biome/swamp.json", {
            "replace": False,
            "values": ["minecraft:swamp"]
        })
        for feature_id in sorted(self.configured):
            name = feature_id.split(":",1)[1]
            config = self.inline_configured_feature(feature_id)
            write(FEATURE_ROOT / "configured_feature" / (name + ".json"), config)
        self.write_biome_features()
        self.write_report()
        print(f"Configured features: {len(self.configured)}; converted feature rules: {self.converted_rules}; placed features: {self.converted_placed}; skipped rules: {len(self.skipped_rules)}")


def main():
    FeatureConverter().run()


if __name__ == "__main__":
    main()
