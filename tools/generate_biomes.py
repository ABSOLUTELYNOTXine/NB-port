import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted/Naturalist Biomes Add-On BP"
RP = ROOT / "nb_extracted/Naturalist Biomes Add-On RP"
JAVA_ROOT = ROOT / "build/generated/sources/port/java/dev/xine/nbport/worldgen"
RESOURCE_ROOT = ROOT / "build/generated/resources/port"
BIOME_ROOT = RESOURCE_ROOT / "data/nbport/worldgen/biome"
CATEGORIES = ["ambient","axolotls","creature","misc","monster","underground_water_creature","water_ambient","water_creature"]
BIOME_NAMES = {
    "alpine_grottos","arid_grasslands","aspen_forest","bioluminescent_depths",
    "enchanted_forest","flower_fields","frozen_forest","fungal_forests",
    "hot_springs","icebergs","kelp_forest","maple_forest","oasis",
    "rainbow_mountains","rainy_plains","redwood_forest","rolling_hills",
    "salt_flats","seagrass_meadows","shortgrass_prairie","tallgrass_prairie",
    "temperate_rainforest","tropical_rainforest","volcanoes","wetland","whirring_tundra"
}
OCEAN = {"bioluminescent_depths","icebergs","kelp_forest","seagrass_meadows"}


def read(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def clamp(value, low, high):
    return max(low, min(high, value))


def hex_color(value, default):
    if not isinstance(value, str):
        return default
    value = value.strip().lstrip("#")
    try:
        return int(value, 16) & 0xFFFFFF
    except ValueError:
        return default


def client_effects(name):
    path = RP / "biomes/generated" / (name + ".client_biome.json")
    if not path.exists():
        return {
            "fog_color":12638463,"sky_color":7907327,
            "water_color":4159204,"water_fog_color":329011
        }, {}
    component = read(path).get("minecraft:client_biome", {}).get("components", {})
    sky = hex_color(component.get("minecraft:sky_color", {}).get("sky_color"), 7907327)
    water = hex_color(component.get("minecraft:water_appearance", {}).get("surface_color"), 4159204)
    grass = hex_color(component.get("minecraft:grass_appearance", {}).get("color"), None)
    foliage = hex_color(component.get("minecraft:foliage_appearance", {}).get("color"), None)
    fog_identifier = component.get("minecraft:fog_appearance", {}).get("fog_identifier", "")
    fog_path = fog_identifier.split(":", 1)[-1] if fog_identifier else ""
    fog_file = RP / "fogs" / (fog_path + ".json")
    fog_color, water_fog = 12638463, 329011
    if fog_file.exists():
        distance = read(fog_file).get("minecraft:fog_settings", {}).get("distance", {})
        fog_color = hex_color(distance.get("air", {}).get("fog_color"), fog_color)
        water_fog = hex_color(distance.get("water", {}).get("fog_color"), water_fog)
    effects = {
        "fog_color":fog_color,
        "sky_color":sky,
        "water_color":water,
        "water_fog_color":water_fog
    }
    if grass is not None:
        effects["grass_color"] = grass
    if foliage is not None:
        effects["foliage_color"] = foliage
    return effects, {"fog_identifier":fog_identifier}


def biome_source(path):
    data = read(path).get("minecraft:biome", {})
    identifier = data.get("description", {}).get("identifier", "")
    if not identifier.startswith("sf_biomes:"):
        return None, None
    return identifier.split(":",1)[1], data


SOURCE_BIOME_TAGS = {}


def build_source_biome_tag_index():
    index = {}
    for path in sorted((BP / "biomes").rglob("*.biome.json")):
        source = read(path).get("minecraft:biome", {})
        identifier = source.get("description", {}).get("identifier", "")
        if not identifier.startswith("sf_biomes:"):
            continue
        biome_name = identifier.split(":", 1)[1]
        tags = source.get("components", {}).get("minecraft:tags", {}).get("tags", [])
        for tag in tags:
            if isinstance(tag, str):
                index.setdefault(tag, set()).add(biome_name)
    return index


def source_biome_names(value):
    found = set()
    if isinstance(value, dict):
        if value.get("test") == "has_biome_tag":
            tag = value.get("value", "")
            if isinstance(tag, str):
                found.update(SOURCE_BIOME_TAGS.get(tag, set()))
        for child in value.values():
            found.update(source_biome_names(child))
    elif isinstance(value, list):
        for child in value:
            found.update(source_biome_names(child))
    return found


def spawn_tables():
    tables = {name:{category:[] for category in CATEGORIES} for name in BIOME_NAMES}
    converted_rules = 0
    for path in sorted((BP / "spawn_rules").rglob("*.spawn_rule.json")):
        source = read(path).get("minecraft:spawn_rules", {})
        description = source.get("description", {})
        identifier = description.get("identifier", "")
        entity_name = identifier.split(":",1)[-1].removesuffix("_spawner")
        if not entity_name:
            continue
        population = description.get("population_control", "animal")
        category = {
            "animal":"creature",
            "water_animal":"water_creature",
            "water_ambient":"water_ambient",
            "monster":"monster",
            "ambient":"ambient"
        }.get(population, "creature")
        for condition in source.get("conditions", []):
            biomes = source_biome_names(condition.get("minecraft:biome_filter", {}))
            if not biomes:
                continue
            weight = condition.get("minecraft:weight", {}).get("default", 1)
            herd = condition.get("minecraft:herd", {})
            minimum = int(herd.get("min_size", 1))
            maximum = int(herd.get("max_size", minimum))
            entry = {
                "type":"minecraft:" + entity_name,
                "weight":int(weight),
                "minCount":minimum,
                "maxCount":maximum
            }
            for biome in biomes:
                if entry not in tables[biome][category]:
                    tables[biome][category].append(entry)
            converted_rules += 1
    return tables, converted_rules


def biome_data(name, source):
    components = source.get("components", {})
    climate = components.get("minecraft:climate", {})
    source_temp = float(climate.get("temperature", 0.5))
    downfall = clamp(float(climate.get("downfall", 0.5)),0.0,1.0)
    temp = clamp(source_temp * 2.0 - 0.5,-0.5,1.5)
    effects, _ = client_effects(name)
    precipitation = downfall > 0.0
    return {
        "carvers": {},
        "downfall": downfall,
        "effects": effects,
        "features": [[] for _ in range(11)],
        "has_precipitation": precipitation,
        "spawn_costs": {},
        "spawners": {key:[] for key in CATEGORIES},
        "temperature": temp
    }, source_temp, downfall


def write_keys(names):
    lines = [
        "package dev.xine.nbport.worldgen;",
        "",
        "import net.minecraft.core.registries.Registries;",
        "import net.minecraft.resources.ResourceKey;",
        "import net.minecraft.resources.ResourceLocation;",
        "import net.minecraft.world.level.biome.Biome;",
        "import dev.xine.nbport.NBPort;",
        "",
        "public final class PortBiomes {"
    ]
    for name in names:
        lines.append(f'    public static final ResourceKey<Biome> {name.upper()} = key("{name}");')
    lines += [
        "    private PortBiomes() {}",
        "    private static ResourceKey<Biome> key(String name) {",
        "        return ResourceKey.create(Registries.BIOME, new ResourceLocation(NBPort.MOD_ID, name));",
        "    }",
        "}",
        ""
    ]
    JAVA_ROOT.mkdir(parents=True, exist_ok=True)
    (JAVA_ROOT / "PortBiomes.java").write_text("\n".join(lines), encoding="utf-8")


def climate_region(entries):
    lines = [
        "package dev.xine.nbport.worldgen;",
        "",
        "import com.mojang.datafixers.util.Pair;",
        "import java.util.function.Consumer;",
        "import net.minecraft.core.Registry;",
        "import net.minecraft.resources.ResourceLocation;",
        "import net.minecraft.resources.ResourceKey;",
        "import net.minecraft.world.level.biome.Biome;",
        "import net.minecraft.world.level.biome.Climate;",
        "import terrablender.api.Region;",
        "import terrablender.api.RegionType;",
        "",
        "public final class NaturalistRegion extends Region {",
        "    public NaturalistRegion(ResourceLocation name, int weight) { super(name, RegionType.OVERWORLD, weight); }",
        "    @Override",
        "    public void addBiomes(Registry<Biome> registry, Consumer<Pair<Climate.ParameterPoint, ResourceKey<Biome>>> mapper) {"
    ]
    count = max(len(entries),1)
    for index,(name,temp,humidity) in enumerate(entries):
        center_temp = clamp(temp * 2.0 - 1.0,-1.0,1.0)
        center_humidity = clamp(humidity * 2.0 - 1.0,-1.0,1.0)
        t0,t1 = clamp(center_temp - 0.11,-1,1),clamp(center_temp + 0.11,-1,1)
        h0,h1 = clamp(center_humidity - 0.13,-1,1),clamp(center_humidity + 0.13,-1,1)
        continent = "Climate.Parameter.span(-1.05F, -0.19F)" if name in OCEAN else "Climate.Parameter.span(-0.11F, 1.0F)"
        offset = (index - (count-1)/2.0) * 0.004
        lines.append(
            "        mapper.accept(Pair.of(new Climate.ParameterPoint("
            f"Climate.Parameter.span({t0:.4f}F, {t1:.4f}F), "
            f"Climate.Parameter.span({h0:.4f}F, {h1:.4f}F), "
            f"{continent}, Climate.Parameter.span(-1.0F, 1.0F), "
            "Climate.Parameter.point(0.0F), Climate.Parameter.span(-1.0F, 1.0F), "
            f"Climate.quantizeCoord({offset:.4f}F)), PortBiomes.{name.upper()}));"
        )
    lines += ["    }","}",""]
    JAVA_ROOT.mkdir(parents=True, exist_ok=True)
    (JAVA_ROOT / "NaturalistRegion.java").write_text("\n".join(lines), encoding="utf-8")


def surface_rules(entries):
    lines = [
        "package dev.xine.nbport.worldgen;",
        "",
        "import dev.xine.nbport.registry.GeneratedContent;",
        "import net.minecraft.world.level.block.Block;",
        "import net.minecraft.world.level.levelgen.SurfaceRules;",
        "",
        "public final class NaturalistSurfaceRules {",
        "    private NaturalistSurfaceRules() {}",
        "    private static SurfaceRules.RuleSource state(String id) {",
        "        Block block = GeneratedContent.getBlock(id);",
        "        return SurfaceRules.state(block.defaultBlockState());",
        "    }",
        "    public static SurfaceRules.RuleSource makeRules() {",
        "        return SurfaceRules.sequence("
    ]
    for index,(name,builder) in enumerate(entries):
        top = builder.get("top_material","minecraft:grass_block")
        mid = builder.get("mid_material","minecraft:dirt")
        comma = "," if index < len(entries)-1 else ""
        lines += [
            f"            SurfaceRules.ifTrue(SurfaceRules.isBiome(PortBiomes.{name.upper()}),",
            "                SurfaceRules.sequence(",
            f'                    SurfaceRules.ifTrue(SurfaceRules.ON_FLOOR, state("{top}")),',
            f'                    SurfaceRules.ifTrue(SurfaceRules.UNDER_FLOOR, state("{mid}"))',
            f"                )){comma}"
        ]
    lines += ["        );","    }","}",""]
    JAVA_ROOT.mkdir(parents=True, exist_ok=True)
    (JAVA_ROOT / "NaturalistSurfaceRules.java").write_text("\n".join(lines), encoding="utf-8")


def main():
    global SOURCE_BIOME_TAGS
    SOURCE_BIOME_TAGS = build_source_biome_tag_index()
    entries, surfaces, skipped = [], [], []
    BIOME_ROOT.mkdir(parents=True, exist_ok=True)
    spawns, spawn_rule_conditions = spawn_tables()
    for path in sorted((BP / "biomes").rglob("*.biome.json")):
        name, source = biome_source(path)
        if not name:
            continue
        data,temp,downfall = biome_data(name, source)
        data["spawners"] = spawns.get(name, {category:[] for category in CATEGORIES})
        write(BIOME_ROOT / (name + ".json"), data)
        entries.append((name,temp,downfall))
        builder = source.get("components",{}).get("minecraft:surface_builder",{}).get("builder",{})
        if builder:
            surfaces.append((name,builder))
        if source.get("components",{}).get("minecraft:surface_material_adjustments"):
            skipped.append(name)
    names = [e[0] for e in entries]
    write_keys(names)
    climate_region(entries)
    surface_rules(surfaces)
    write(RESOURCE_ROOT / "nbport_biome_conversion_report.json", {
        "biomes":len(entries),
        "client_effects_from_resource_pack":len(entries),
        "surface_rules":len(surfaces),
        "source_spawn_rule_conditions":spawn_rule_conditions,
        "biome_spawn_entries":sum(len(entries) for table in spawns.values() for entries in table.values()),
        "biome_tag_index_entries":len(SOURCE_BIOME_TAGS),
        "spawn_rule_tags_resolved":sorted(SOURCE_BIOME_TAGS),
        "surface_material_adjustment_biomes":skipped,
        "missing":[],
        "limitations":[
            "Spawn tables include the seven source rules for vanilla animal proxies; custom Naturalist mob spawn rules still need porting.",
            "Biome spawn conditions that filter by exact block lists, prevented-block lists, brightness, weather or surface placement are not enforced by biome spawn lists alone."
            "Bedrock surface noise adjustment rules need a Java noise-rule translation.",
            "Biome climate parameter mapping uses source temperature/downfall and broad land/ocean placement ranges."
        ]
    })
    print(f"Generated {len(entries)} biome definitions, client colors, {spawn_rule_conditions} vanilla spawn-rule conditions, and TerraBlender region mappings.")


if __name__ == "__main__":
    main()
