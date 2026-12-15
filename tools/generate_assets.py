import json, re
from pathlib import Path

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
        return "nbport:" + table[alias]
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
            if name not in blocks:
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


def merge_dict(base, overlay):
    result = dict(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_dict(result[key], value)
        else:
            result[key] = value
    return result


def permutation_matches(condition, property_id, state_value):
    if not isinstance(condition, str):
        return False
    references = re.findall(r"q\.block_state\(['\"]([^'\"]+)['\"]\)", condition)
    if not references or any(reference.split(":")[-1] != property_id for reference in references):
        return False
    if "&&" in condition or "||" in condition:
        return False
    expected = re.search(r"==\s*(true|false|-?\d+|'[^']*'|\"[^\"]*\")", condition)
    if expected:
        literal = expected.group(1).strip("'\"")
        actual = str(state_value).lower() if isinstance(state_value, bool) else str(state_value)
        return literal.lower() == actual.lower()
    negated = re.search(r"!\s*q\.block_state\(['\"][^'\"]+['\"]\)", condition)
    direct = re.fullmatch(r"\s*q\.block_state\(['\"][^'\"]+['\"]\)\s*", condition)
    if negated and isinstance(state_value, bool):
        return not state_value
    if direct and isinstance(state_value, bool):
        return state_value
    return False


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
        if "cross" in str(geometry).lower() or any(x in name for x in ("flower", "grass", "fern", "tuft", "mushroom", "vine", "petunia", "bluebell", "cattail", "anemone", "clover")):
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
    return model, methods, reason


def write_block_and_item_models(table, geometry_index):
    blocks = block_docs()
    items = item_docs(blocks)
    render_layers = {"cutout": [], "translucent": []}
    geometry_report = {}
    for name, block in blocks.items():
        base_model, base_methods, base_reason = make_block_model(name, block, table, geometry_index)
        if base_reason not in (None, "no_custom_geometry"):
            geometry_report[name] = base_reason
        all_methods = set(base_methods)
        description = block.get("description", {})
        states = description.get("states", {})
        stateful_trait = any(
            trait.get("enabled_states")
            for trait in description.get("traits", {}).values()
            if isinstance(trait, dict)
        )
        model_variants = {}
        if len(states) == 1:
            source_property, specification = next(iter(states.items()))
            property_name = source_property.split(":")[-1]
            values = state_values(specification)
            if values:
                for value in values:
                    state_components = dict(block.get("components", {}))
                    for permutation in block.get("permutations", []):
                        if permutation_matches(permutation.get("condition"), property_name, value):
                            state_components = merge_dict(state_components, permutation.get("components", {}))
                    state_block = dict(block)
                    state_block["components"] = state_components
                    model, methods, reason = make_block_model(name, state_block, table, geometry_index)
                    all_methods.update(methods)
                    variant = re.sub(r"[^a-zA-Z0-9_-]", "_", str(value).lower())
                    model_name = f"{name}__{variant}"
                    write(OUT / "assets/nbport/models/block" / (model_name + ".json"), model)
                    model_variants[f"{property_name}={str(value).lower()}"] = {"model": "nbport:block/" + model_name}
                if model_variants:
                    blockstate = {"variants": model_variants}
                else:
                    blockstate = {"multipart": [{"apply": {"model": "nbport:block/" + name}}]}
            else:
                blockstate = {"multipart": [{"apply": {"model": "nbport:block/" + name}}]}
        elif states or stateful_trait:
            blockstate = {"multipart": [{"apply": {"model": "nbport:block/" + name}}]}
        else:
            blockstate = {"variants": {"": {"model": "nbport:block/" + name}}}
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
    return len(blocks), len(items), render_layers, geometry_report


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


def write_sounds():
    definitions = read(RP / "sounds/sound_definitions.json").get("sound_definitions", {})
    available = {p.relative_to(RP / "sounds").as_posix().removesuffix(".ogg") for p in (RP / "sounds").rglob("*.ogg")}
    result, missing = {}, []
    for key, definition in definitions.items():
        namespace, path = key.split(":", 1) if ":" in key else ("nbport", key)
        namespace = "nbport" if namespace == "sf_biomes" else namespace
        sounds = []
        for entry in definition.get("sounds", []):
            data = entry if isinstance(entry, dict) else {"name": entry}
            file = str(data.get("name", "")).removeprefix("sounds/").removesuffix(".ogg")
            if file not in available:
                missing.append(key + " -> " + file)
                continue
            ref = {"name": "nbport:" + file}
            for attr in ("volume", "pitch", "weight", "stream"):
                if attr in data:
                    ref[attr] = data[attr]
            sounds.append(ref)
        if sounds:
            category = definition.get("category", "neutral")
            category = {"ui":"master", "block":"block", "player":"player"}.get(category, category)
            result[namespace + ":" + path] = {"category": category, "sounds": sounds}
    write(OUT / "assets/nbport/sounds.json", result)
    return len(result), sum(len(v["sounds"]) for v in result.values()), missing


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
            if not key.startswith("itemGroup.name."):
                result[key] = value.strip()
    result["itemGroup.nbport"] = "Naturalist Biomes"
    write(OUT / "assets/nbport/lang/en_us.json", result)
    return len(result)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    geometry_index = build_geometry_index()
    blocks, items, layers, geometry = write_block_and_item_models(aliases(), geometry_index)
    write_render_layers(layers)
    sounds, refs, missing = write_sounds()
    lang = write_language()
    report = {
        "block_models": blocks, "standalone_item_models": items,
        "sound_events": sounds, "sound_references": refs,
        "missing_sound_references": missing, "language_entries": lang,
        "render_layers": {k: len(v) for k, v in layers.items()},
        "geometry_fallbacks": geometry,
        "note": "First pass. Unsupported Bedrock geometry features are explicitly listed; they require Java-native implementation."
    }
    write(OUT / "nbport_asset_conversion_report.json", report)
    print(f"Generated {blocks} block models, {items} item models, {sounds} sound events, {lang} language entries.")
    print(f"Custom geometry fallbacks: {len(geometry)}; missing sound references: {len(missing)}.")


if __name__ == "__main__":
    main()
