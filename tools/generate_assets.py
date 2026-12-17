import json, math, re
from pathlib import Path

from port_scope import is_excluded_non_mob_item, is_excluded_sound_event, is_excluded_texture_path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted" / "Naturalist Biomes Add-On BP"
RP = ROOT / "nb_extracted" / "Naturalist Biomes Add-On RP"
OUT = ROOT / "build/generated/resources/port"
JAVA = ROOT / "build/generated/sources/port/java/dev/xine/nbport/client"


def read(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rid(value):
    if not isinstance(value, str) or not value:
        return None
    namespace, path = value.split(":", 1) if ":" in value else ("nbport", value)
    namespace = "nbport" if namespace == "sf_biomes" else namespace
    if not re.fullmatch(r"[a-z0-9_.-]+", namespace) or not re.fullmatch(r"[a-z0-9_./-]+", path):
        return None
    return namespace + ":" + path


def normalize_sound_event_id(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Sound event identifier must be a non-empty string")
    namespace, separator, path = value.partition(":")
    if not separator:
        namespace, path = "nbport", namespace
    if namespace == "sf_biomes":
        namespace = "nbport"
    path = path.lower()
    if not re.fullmatch(r"[a-z0-9_.-]+", namespace):
        raise ValueError("Invalid sound event namespace: " + value)
    if not re.fullmatch(r"[a-z0-9_./-]+", path):
        raise ValueError("Invalid sound event path: " + value)
    return namespace + ":" + path


def aliases():
    result = {}
    for atlas_name in ("terrain_texture.json", "item_texture.json"):
        atlas_path = RP / "textures" / atlas_name
        if not atlas_path.exists():
            continue
        for key, data in read(atlas_path).get("texture_data", {}).items():
            raw = data.get("textures") if isinstance(data, dict) else data
            values = raw if isinstance(raw, list) else [raw]
            if isinstance(raw, dict):
                values = raw.get("variations", raw.get("textures", []))
            if values:
                value = values[0]
                path = value if isinstance(value, str) else value.get("path")
                if path:
                    result[key] = path.removeprefix("textures/").removesuffix(".png")
    return result


def texture(alias, table):
    if alias in table:
        path = table[alias]
        if path == "blocks/mushroom_block_inside":
            return "minecraft:block/mushroom_stem"
        return "nbport:" + path
    if isinstance(alias, str) and alias.startswith("textures/"):
        return "nbport:" + alias.removeprefix("textures/").removesuffix(".png")
    return "minecraft:block/stone"


def block_docs():
    result = {}
    for path in sorted((BP / "blocks").rglob("*.block.json")):
        doc = read(path).get("minecraft:block", {})
        key = rid(doc.get("description", {}).get("identifier"))
        if key and key.startswith("nbport:"):
            result.setdefault(key.split(":", 1)[1], doc)
    return result


def item_docs(blocks):
    result = {}
    for path in sorted((BP / "items").rglob("*.item.json")):
        doc = read(path).get("minecraft:item", {})
        key = rid(doc.get("description", {}).get("identifier"))
        if key and key.startswith("nbport:"):
            name = key.split(":", 1)[1]
            if name not in blocks and not is_excluded_non_mob_item(name):
                result.setdefault(name, doc)
    return result


def build_geometry_index():
    index = {}
    for path in (RP / "models/blocks").rglob("*.geo.json"):
        try:
            geometry = read(path).get("minecraft:geometry", [])
            for entry in geometry:
                identifier = entry.get("description", {}).get("identifier")
                if identifier:
                    index[identifier] = (path, geometry)
        except (ValueError, TypeError):
            continue
    return index


def find_geo(identifier, geometry_index):
    if isinstance(identifier, dict):
        identifier = identifier.get("identifier", "")
    if not isinstance(identifier, str):
        return None
    return geometry_index.get(identifier)


def geom_model(name, block, table, geometry_index):
    component = block.get("components", {})
    geo_id = component.get("minecraft:geometry")
    found = find_geo(geo_id, geometry_index)
    materials = component.get("minecraft:material_instances", {})
    base_alias = materials.get("*", {}).get("texture") if isinstance(materials.get("*"), dict) else None
    base_texture = texture(base_alias, table)
    if not found:
        return None, "geometry_not_found"
    path, geometries = found
    if len(geometries) != 1:
        return None, "multiple_geometry_variants"
    geo = geometries[0]
    desc = geo.get("description", {})
    width = int(desc.get("texture_width", 16))
    height = int(desc.get("texture_height", 16))
    elements = []
    unsupported = []
    for bone in geo.get("bones", []):
        bone_rotation = bone.get("rotation", [0, 0, 0])
        if any(abs(float(v)) > 0.0001 for v in bone_rotation):
            unsupported.append("rotated_bone:" + bone.get("name", "unnamed"))
            continue
        if bone.get("parent"):
            unsupported.append("hierarchical_bone:" + bone.get("name", "unnamed"))
            continue
        for cube in bone.get("cubes", []):
            if cube.get("rotation"):
                unsupported.append("rotated_cube:" + bone.get("name", "unnamed"))
                continue
            origin = cube.get("origin", [0, 0, 0])
            size = cube.get("size", [0, 0, 0])
            start = [float(origin[0]) + 8, float(origin[1]), float(origin[2]) + 8]
            end = [start[i] + float(size[i]) for i in range(3)]
            for axis in range(3):
                if abs(end[axis] - start[axis]) < 0.001:
                    end[axis] = start[axis] + 0.001
            uv = cube.get("uv", {})
            faces = {}
            if isinstance(uv, dict):
                for face, face_uv in uv.items():
                    if not isinstance(face_uv, dict):
                        continue
                    uv_start = face_uv.get("uv", [0, 0])
                    uv_size = face_uv.get("uv_size", [0, 0])
                    u2 = float(uv_start[0]) + float(uv_size[0])
                    v2 = float(uv_start[1]) + float(uv_size[1])
                    faces[face] = {
                        "uv": [min(float(uv_start[0]), u2), min(float(uv_start[1]), v2),
                               max(float(uv_start[0]), u2), max(float(uv_start[1]), v2)],
                        "texture": "#0"
                    }
            if not faces:
                continue
            elements.append({"from": start, "to": end, "faces": faces})
    if not elements:
        return None, "no_convertible_cubes"
    if unsupported:
        return None, "unsupported_geometry:" + ",".join(unsupported[:5])
    model = {
        "textures": {"0": base_texture, "particle": base_texture},
        "elements": elements
    }
    return model, None


def state_values(specification):
    if isinstance(specification, list):
        return specification
    if isinstance(specification, dict):
        values = specification.get("values")
        if isinstance(values, list):
            return values
        if isinstance(values, dict) and "min" in values and "max" in values:
            minimum, maximum = int(values["min"]), int(values["max"])
            if maximum - minimum <= 64:
                return list(range(minimum, maximum + 1))
    return []


def source_state_space(block):
    description = block.get("description", {})
    result = {}
    for key, specification in description.get("states", {}).items():
        values = state_values(specification)
        if values:
            result[key.split(":")[-1]] = values
    for trait in description.get("traits", {}).values():
        if not isinstance(trait, dict):
            continue
        for state_name in trait.get("enabled_states", []):
            name = state_name.split(":")[-1]
            if name in result:
                continue
            if name == "cardinal_direction":
                result[name] = ["north", "east", "south", "west"]
            elif name == "block_face":
                result[name] = ["down", "up", "north", "south", "west", "east"]
            elif name == "vertical_half":
                result[name] = ["bottom", "top"]
    liquid_detection = block.get("components", {}).get("minecraft:liquid_detection", {})
    detection_rules = liquid_detection.get("detection_rules", []) if isinstance(liquid_detection, dict) else []
    if any(
        isinstance(rule, dict)
        and rule.get("can_contain_liquid") is True
        and rule.get("liquid_type", "water") == "water"
        for rule in detection_rules
    ):
        result.setdefault("waterlogged", [False, True])
    return result


def merge_dict(base, overlay):
    result = dict(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_dict(result[key], value)
        else:
            result[key] = value
    return result


def tokenize_condition(condition):
    pattern = re.compile(
        r"\s*(q\.block_state\(['\"][^'\"]+['\"]\)|&&|\|\||==|!=|>=|<=|[()!<>]|-?\d+(?:\.\d+)?|true|false|'[^']*'|\"[^\"]*\")",
        re.IGNORECASE
    )
    tokens = []
    offset = 0
    while offset < len(condition):
        match = pattern.match(condition, offset)
        if not match:
            if condition[offset:].strip() == "":
                break
            return None
        tokens.append(match.group(1))
        offset = match.end()
    return tokens


class ConditionParser:
    def __init__(self, tokens, states):
        self.tokens = tokens
        self.states = states
        self.index = 0

    def peek(self):
        return self.tokens[self.index] if self.index < len(self.tokens) else None

    def take(self):
        token = self.peek()
        if token is not None:
            self.index += 1
        return token

    def parse(self):
        value = self.parse_or()
        if self.index != len(self.tokens):
            raise ValueError("Unexpected token")
        return bool(value)

    def parse_or(self):
        value = self.parse_and()
        while self.peek() == "||":
            self.take()
            right = self.parse_and()
            value = bool(value) or bool(right)
        return value

    def parse_and(self):
        value = self.parse_not()
        while self.peek() == "&&":
            self.take()
            right = self.parse_not()
            value = bool(value) and bool(right)
        return value

    def parse_not(self):
        if self.peek() == "!":
            self.take()
            return not bool(self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_primary()
        operator = self.peek()
        if operator not in ("==", "!=", ">", "<", ">=", "<="):
            return left
        self.take()
        right = self.parse_primary()
        if isinstance(left, (int, float)) and isinstance(right, str):
            try:
                right = float(right)
            except ValueError:
                pass
        if isinstance(right, (int, float)) and isinstance(left, str):
            try:
                left = float(left)
            except ValueError:
                pass
        if operator == "==":
            return left == right
        if operator == "!=":
            return left != right
        if operator == ">":
            return left > right
        if operator == "<":
            return left < right
        if operator == ">=":
            return left >= right
        return left <= right

    def parse_primary(self):
        token = self.take()
        if token is None:
            raise ValueError("Missing expression")
        if token == "(":
            value = self.parse_or()
            if self.take() != ")":
                raise ValueError("Missing closing parenthesis")
            return value
        if token.lower() == "true":
            return True
        if token.lower() == "false":
            return False
        if token.startswith("q.block_state"):
            match = re.search(r"q\.block_state\(['\"]([^'\"]+)['\"]\)", token)
            if not match:
                raise ValueError("Invalid block state token")
            key = match.group(1).split(":")[-1]
            if key not in self.states:
                raise ValueError("Unknown block state " + key)
            return self.states[key]
        if token.startswith("'") or token.startswith('"'):
            return token[1:-1]
        try:
            return float(token) if "." in token else int(token)
        except ValueError as error:
            raise ValueError("Unsupported token " + token) from error


def permutation_matches(condition, states):
    if not isinstance(condition, str):
        return None
    tokens = tokenize_condition(condition)
    if tokens is None:
        return None
    try:
        return ConditionParser(tokens, states).parse()
    except (ValueError, TypeError):
        return None


def make_block_model(name, block, table, geometry_index):
    components = block.get("components", {})
    mats = components.get("minecraft:material_instances", {})
    faces = {}
    methods = set()
    for face, data in mats.items():
        if isinstance(data, dict):
            faces[face] = texture(data.get("texture"), table)
            if data.get("render_method"):
                methods.add(data["render_method"])
    fallback = faces.get("*") or next(iter(faces.values()), "minecraft:block/stone")
    geometry = components.get("minecraft:geometry")
    model, reason = geom_model(name, block, table, geometry_index) if geometry else (None, "no_custom_geometry")
    if model is None:
        geometry_text = str(geometry).lower()
        if "cross" in geometry_text or any(x in name for x in ("flower", "grass", "fern", "tuft", "mushroom", "vine", "petunia", "bluebell", "cattail", "anemone", "clover")):
            model = {"parent": "minecraft:block/cross", "textures": {"cross": fallback}}
        elif set(faces).issubset({"*"}):
            model = {"parent": "minecraft:block/cube_all", "textures": {"all": fallback}}
        else:
            model = {"parent": "minecraft:block/cube", "textures": {
                "down": faces.get("down", fallback), "up": faces.get("up", fallback),
                "north": faces.get("north", fallback), "south": faces.get("south", fallback),
                "east": faces.get("east", fallback), "west": faces.get("west", fallback),
                "particle": faces.get("particle", fallback)
            }}
    rotation = components.get("minecraft:transformation", {}).get("rotation", [0, 0, 0])
    if not isinstance(rotation, list) or len(rotation) != 3:
        rotation = [0, 0, 0]
    return model, methods, reason, rotation


def state_variant_model(name, block, table, geometry_index, states):
    variant_block = dict(block)
    components = dict(block.get("components", {}))
    for permutation in block.get("permutations", []):
        result = permutation_matches(permutation.get("condition"), states)
        if result is True:
            components = merge_dict(components, permutation.get("components", {}))
    variant_block["components"] = components
    return make_block_model(name, variant_block, table, geometry_index)


def rotation_variant(rotation):
    if any(not isinstance(value, (int, float)) or value % 90 != 0 for value in rotation):
        return None
    x, y, z = (int(value) % 360 for value in rotation)
    if z != 0:
        return None
    return {"x": x, "y": y, "uvlock": True} if x or y else {}


def write_texture_atlas():
    atlas_root = OUT / "assets/minecraft/atlases"
    write(atlas_root / "blocks.json", {
        "sources": [
            {
                "type": "minecraft:directory",
                "source": "sf/biomes/blocks",
                "prefix": "sf/biomes/blocks/"
            },
            {
                "type": "minecraft:directory",
                "source": "sf/biomes/items",
                "prefix": "sf/biomes/items/"
            },
            {
                "type": "minecraft:single",
                "resource": "nbport:sf/biomes/blank",
                "sprite": "nbport:sf/biomes/blank"
            }
        ]
    })
    write(atlas_root / "particles.json", {
        "sources": [
            {
                "type": "minecraft:directory",
                "source": "sf/biomes/particle",
                "prefix": "sf/biomes/particle/"
            }
        ]
    })

    legacy_atlas = OUT / "assets/nbport/atlases/blocks.json"
    if legacy_atlas.is_file():
        legacy_atlas.unlink()
    try:
        legacy_atlas.parent.rmdir()
    except OSError:
        pass


def write_block_and_item_models(table, geometry_index):
    blocks = block_docs()
    items = item_docs(blocks)
    render_layers = {"cutout": [], "translucent": []}
    geometry_report = {}
    permutation_report = {}
    for name, block in blocks.items():
        description = block.get("description", {})
        state_space = source_state_space(block)
        combinations = 1
        for values in state_space.values():
            combinations *= len(values)
        if combinations > 512:
            permutation_report[name] = f"state combination limit exceeded: {combinations}"
            state_space = {}
        variants = {}
        all_methods = set()
        base_model, base_methods, base_reason, base_rotation = make_block_model(name, block, table, geometry_index)
        all_methods.update(base_methods)
        if base_reason not in (None, "no_custom_geometry"):
            geometry_report[name] = base_reason
        if state_space:
            keys = list(state_space.keys())
            value_groups = [state_space[key] for key in keys]
            from itertools import product
            for values in product(*value_groups):
                state_values_map = dict(zip(keys, values))
                state_model, methods, reason, rotation = state_variant_model(name, block, table, geometry_index, state_values_map)
                all_methods.update(methods)
                if reason not in (None, "no_custom_geometry"):
                    geometry_report.setdefault(name, reason)
                model_suffix = "__" + "__".join(
                    re.sub(r"[^a-zA-Z0-9_-]", "_", str(value).lower()) for value in values
                )
                model_name = name + model_suffix
                write(OUT / "assets/nbport/models/block" / (model_name + ".json"), state_model)
                state_key = ",".join(f"{key}={str(value).lower()}" for key, value in state_values_map.items())
                state_variant = {"model": "nbport:block/" + model_name}
                transformed = rotation_variant(rotation)
                if transformed:
                    state_variant.update(transformed)
                variants[state_key] = state_variant
            blockstate = {"variants": variants}
        elif state_space == {} and description.get("states"):
            blockstate = {"variants": {"": {"model": "nbport:block/" + name}}}
        elif description.get("traits"):
            blockstate = {"variants": {"": {"model": "nbport:block/" + name}}}
        else:
            transformed = rotation_variant(base_rotation)
            state_variant = {"model": "nbport:block/" + name}
            if transformed:
                state_variant.update(transformed)
            blockstate = {"variants": {"": state_variant}}
        write(OUT / "assets/nbport/blockstates" / (name + ".json"), blockstate)
        write(OUT / "assets/nbport/models/block" / (name + ".json"), base_model)
        write(OUT / "assets/nbport/models/item" / (name + ".json"), {"parent": "nbport:block/" + name})
        if "blend" in all_methods:
            render_layers["translucent"].append(name)
        elif all_methods.intersection({"alpha_test", "alpha_test_single_sided", "alpha_test_to_opaque"}):
            render_layers["cutout"].append(name)
    for name, item in items.items():
        component = item.get("components", {})
        placer = component.get("minecraft:block_placer", {})
        target = rid(placer.get("block")) if isinstance(placer, dict) else None
        if target:
            model = {"parent": "nbport:block/" + target.split(":")[-1]}
        else:
            icon = component.get("minecraft:icon", {})
            if isinstance(icon, str):
                alias = icon
            elif isinstance(icon, dict):
                textures = icon.get("textures", {})
                alias = icon.get("texture") or (textures.get("default") if isinstance(textures, dict) else None)
            else:
                alias = None
            model = {"parent": "minecraft:item/generated", "textures": {"layer0": texture(alias or name, table)}}
        write(OUT / "assets/nbport/models/item" / (name + ".json"), model)
    return len(blocks), len(items), render_layers, geometry_report, permutation_report


def write_render_layers(layers):
    lines = [
        "package dev.xine.nbport.client;",
        "import dev.xine.nbport.NBPort;",
        "import dev.xine.nbport.registry.GeneratedContent;",
        "import net.minecraft.client.renderer.ItemBlockRenderTypes;",
        "import net.minecraft.client.renderer.RenderType;",
        "import net.minecraftforge.api.distmarker.Dist;",
        "import net.minecraftforge.eventbus.api.SubscribeEvent;",
        "import net.minecraftforge.fml.common.Mod;",
        "import net.minecraftforge.fml.event.lifecycle.FMLClientSetupEvent;",
        "@Mod.EventBusSubscriber(modid = NBPort.MOD_ID, bus = Mod.EventBusSubscriber.Bus.MOD, value = Dist.CLIENT)",
        "public final class GeneratedRenderLayers {",
        "    private GeneratedRenderLayers() {}",
        "    @SubscribeEvent",
        "    public static void onClientSetup(FMLClientSetupEvent event) {",
        "        event.enqueueWork(() -> {"
    ]
    for name in layers["cutout"]:
        lines.append(f'            ItemBlockRenderTypes.setRenderLayer(GeneratedContent.getBlock("sf_biomes:{name}"), RenderType.cutout());')
    for name in layers["translucent"]:
        lines.append(f'            ItemBlockRenderTypes.setRenderLayer(GeneratedContent.getBlock("sf_biomes:{name}"), RenderType.translucent());')
    lines.extend(["        });", "    }", "}", ""])
    JAVA.mkdir(parents=True, exist_ok=True)
    (JAVA / "GeneratedRenderLayers.java").write_text("\n".join(lines), encoding="utf-8")



def write_sound_registry(definitions):
    event_ids = sorted(
        key.split(":", 1)[1]
        for key, value in definitions.items()
        if key.startswith("nbport:") and value.get("sounds")
    )
    java_root = ROOT / "build/generated/sources/port/java/dev/xine/nbport/registry"
    java_root.mkdir(parents=True, exist_ok=True)
    lines = [
        "package dev.xine.nbport.registry;",
        "",
        "import dev.xine.nbport.NBPort;",
        "import net.minecraft.resources.ResourceLocation;",
        "import net.minecraft.sounds.SoundEvent;",
        "import net.minecraftforge.eventbus.api.IEventBus;",
        "import net.minecraftforge.registries.DeferredRegister;",
        "import net.minecraftforge.registries.ForgeRegistries;",
        "import net.minecraftforge.registries.RegistryObject;",
        "import java.util.LinkedHashMap;",
        "import java.util.Map;",
        "import java.util.Locale;",
        "",
        "public final class GeneratedNaturalistSounds {",
        "    private static final DeferredRegister<SoundEvent> SOUND_EVENTS = DeferredRegister.create(ForgeRegistries.SOUND_EVENTS, NBPort.MOD_ID);",
        "    private static final Map<String, RegistryObject<SoundEvent>> EVENTS = new LinkedHashMap<>();",
        "",
        "    static {"
    ]
    for path in event_ids:
        event_id = "nbport:" + path
        lines.append(
            "        EVENTS.put(" + json.dumps(event_id) +
            ", SOUND_EVENTS.register(" + json.dumps(path) +
            ", () -> SoundEvent.createVariableRangeEvent(new ResourceLocation(NBPort.MOD_ID, " +
            json.dumps(path) + "))));"
        )
    lines += [
        "    }",
        "",
        "    public static void register(IEventBus modBus) { SOUND_EVENTS.register(modBus); }",
        "    public static RegistryObject<SoundEvent> get(String id) { return id == null ? null : EVENTS.get(id.toLowerCase(Locale.ROOT)); }",
        "    private GeneratedNaturalistSounds() {}",
        "}"
    ]
    (java_root / "GeneratedNaturalistSounds.java").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(event_ids)


def write_sounds():
    definitions = read(RP / "sounds/sound_definitions.json").get("sound_definitions", {})
    available = {p.relative_to(RP / "sounds").as_posix().removesuffix(".ogg") for p in (RP / "sounds").rglob("*.ogg")}
    result, missing = {}, []
    for key, definition in definitions.items():
        if is_excluded_sound_event(key):
            continue
        normalized_key = normalize_sound_event_id(key)
        namespace, path = normalized_key.split(":", 1)
        sounds = []
        for entry in definition.get("sounds", []):
            data = entry if isinstance(entry, dict) else {"name": entry}
            file = str(data.get("name", "")).removeprefix("sounds/").removesuffix(".ogg")
            if file not in available:
                missing.append(key + " -> " + file)
                continue

            pitch_value = data.get("pitch")
            if isinstance(pitch_value, list):
                pitch_variants = pitch_value
                if not pitch_variants or any(
                    isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(float(value)) or float(value) <= 0
                    for value in pitch_variants
                ):
                    missing.append(key + " -> invalid pitch array")
                    continue
            else:
                pitch_variants = [pitch_value]

            for pitch in pitch_variants:
                ref = {"name": "nbport:" + file}
                for attr in ("volume", "weight", "stream"):
                    if attr in data:
                        ref[attr] = data[attr]
                selected_pitch = pitch if isinstance(pitch_value, list) else pitch_value
                if selected_pitch is not None:
                    ref["pitch"] = selected_pitch
                sounds.append(ref)
        if sounds:
            category = definition.get("category", "neutral")
            category = {"ui":"master", "block":"block", "player":"player"}.get(category, category)
            event_key = namespace + ":" + path
            if event_key in result:
                raise ValueError("Duplicate sound event after resource ID normalization: " + event_key)
            result[event_key] = {"category": category, "sounds": sounds}
    sound_json = {
        event.split(":", 1)[1]: definition
        for event, definition in result.items()
        if event.startswith("nbport:")
    }
    write(OUT / "assets/nbport/sounds.json", sound_json)
    registered_sounds = write_sound_registry(result)
    return len(result), sum(len(v["sounds"]) for v in result.values()), missing, registered_sounds


def write_language():
    result = {}
    for path in (RP / "texts/en_US.lang", BP / "texts/en_US.lang"):
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if not line or line.lstrip().startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if key.startswith("tile.sf_biomes.") and key.endswith(".name"):
                key = "block.nbport." + key[len("tile.sf_biomes."):-len(".name")]
            elif key.startswith("item.sf_biomes:"):
                key = "item.nbport." + key[len("item.sf_biomes:"):]
            elif key.startswith("entity.sf_biomes:"):
                key = "entity.nbport." + key[len("entity.sf_biomes:"):]
            elif key.startswith("biome.sf_biomes."):
                key = "biome.nbport." + key[len("biome.sf_biomes."):]
            elif key.startswith("block.sf_biomes:"):
                key = "block.nbport." + key[len("block.sf_biomes:"):]
            if key.startswith("item.nbport.") and is_excluded_non_mob_item(key[len("item.nbport."):]):
                continue
            if not key.startswith("itemGroup.name."):
                result[key] = value.strip()
    result["itemGroup.nbport"] = "Naturalist Biomes"
    write(OUT / "assets/nbport/lang/en_us.json", result)
    return len(result)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    geometry_index = build_geometry_index()
    blocks, items, layers, geometry, permutations = write_block_and_item_models(aliases(), geometry_index)
    write_texture_atlas()
    write_render_layers(layers)
    sounds, refs, missing, registered_sounds = write_sounds()
    lang = write_language()
    report = {
        "block_models": blocks, "standalone_item_models": items,
        "texture_atlas_sources": ["sf/biomes/blocks", "sf/biomes/items"],
        "sound_events": sounds, "registered_sound_events": registered_sounds, "sound_references": refs,
        "missing_sound_references": missing, "language_entries": lang,
        "render_layers": {k: len(v) for k, v in layers.items()},
        "geometry_fallbacks": geometry,
        "permutation_fallbacks": permutations,
        "note": "First pass. Unsupported Bedrock geometry features are explicitly listed; they require Java-native implementation."
    }
    write(OUT / "nbport_asset_conversion_report.json", report)
    print(f"Generated {blocks} block models, {items} item models, {sounds} sound events ({registered_sounds} registered), {lang} language entries.")
    print(f"Custom geometry fallbacks: {len(geometry)}; missing sound references: {len(missing)}.")


if __name__ == "__main__":
    main()
