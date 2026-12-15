import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted" / "Naturalist Biomes Add-On BP"
JAVA_ROOT = ROOT / "build" / "generated" / "sources" / "port" / "java" / "dev" / "xine" / "nbport" / "worldgen"
RESOURCE_ROOT = ROOT / "build" / "generated" / "resources" / "port"
BIOME_ROOT = RESOURCE_ROOT / "data" / "nbport" / "worldgen" / "biome"

SPAWNER_CATEGORIES = [
    "ambient",
    "axolotls",
    "creature",
    "misc",
    "monster",
    "underground_water_creature",
    "water_ambient",
    "water_creature",
]

OCEAN_BIOMES = {"bioluminescent_depths", "icebergs", "kelp_forest", "seagrass_meadows"}
MOUNTAIN_BIOMES = {"alpine_grottos", "rainbow_mountains", "rolling_hills", "volcanoes", "whirring_tundra"}


def read_json(path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def climate_point(value):
    return clamp(value * 2.0 - 1.0, -1.0, 1.0)


def create_biome_data(source, name):
    climate = source.get("components", {}).get("minecraft:climate", {})
    temperature = float(climate.get("temperature", 0.5))
    downfall = float(climate.get("downfall", 0.5))
    java_temperature = clamp(temperature * 2.0 - 0.5, -0.5, 1.5)
    biome = {
        "carvers": {},
        "downfall": clamp(downfall, 0.0, 1.0),
        "effects": {
            "fog_color": 12638463,
            "sky_color": 7907327,
            "water_color": 4159204,
            "water_fog_color": 329011
        },
        "features": [],
        "has_precipitation": downfall > 0.0,
        "spawn_costs": {},
        "spawners": {category: [] for category in SPAWNER_CATEGORIES},
        "temperature": java_temperature
    }
    return biome, temperature, downfall


def biome_identifier(source):
    description = source.get("description", {})
    identifier = description.get("identifier", "")
    if ":" not in identifier:
        return None
    namespace, name = identifier.split(":", 1)
    if namespace != "sf_biomes" or not name.replace("_", "").isalnum():
        return None
    return name


def write_biome_keys(names):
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
        lines.append(f"    public static final ResourceKey<Biome> {name.upper()} = key(\"{name}\");")
    lines.extend([
        "",
        "    private PortBiomes() {",
        "    }",
        "",
        "    private static ResourceKey<Biome> key(String name) {",
        "        return ResourceKey.create(Registries.BIOME, new ResourceLocation(NBPort.MOD_ID, name));",
        "    }",
        "}",
        ""
    ])
    JAVA_ROOT.mkdir(parents=True, exist_ok=True)
    (JAVA_ROOT / "PortBiomes.java").write_text("\n".join(lines), encoding="utf-8")


def write_region(entries):
    lines = [
        "package dev.xine.nbport.worldgen;",
        "",
        "import com.mojang.datafixers.util.Pair;",
        "import java.util.function.Consumer;",
        "import net.minecraft.core.Registry;",
        "import net.minecraft.resources.ResourceLocation;",
        "import net.minecraft.world.level.biome.Biome;",
        "import net.minecraft.world.level.biome.Climate;",
        "import terrablender.api.ParameterUtils.ParameterPointListBuilder;",
        "import terrablender.api.Region;",
        "import terrablender.api.RegionType;",
        "",
        "public final class NaturalistRegion extends Region {",
        "    public NaturalistRegion(ResourceLocation name, int weight) {",
        "        super(name, RegionType.OVERWORLD, weight);",
        "    }",
        "",
        "    @Override",
        "    public void addBiomes(Registry<Biome> registry, Consumer<Pair<Climate.ParameterPoint, net.minecraft.resources.ResourceKey<Biome>>> mapper) {"
    ]

    count = len(entries)
    for index, entry in enumerate(entries):
        name, temperature, downfall = entry
        temp = climate_point(temperature)
        humidity = climate_point(downfall)
        temp_min = clamp(temp - 0.10, -1.0, 1.0)
        temp_max = clamp(temp + 0.10, -1.0, 1.0)
        humidity_min = clamp(humidity - 0.12, -1.0, 1.0)
        humidity_max = clamp(humidity + 0.12, -1.0, 1.0)
        if name in OCEAN_BIOMES:
            continentalness = "Climate.Parameter.span(-1.05F, -0.19F)"
        else:
            continentalness = "Climate.Parameter.span(-0.11F, 1.0F)"
        erosion = "Climate.Parameter.span(-1.0F, 1.0F)"
        offset = ((index - (count - 1) / 2.0) * 0.003)
        point = (
            "new ParameterPointListBuilder()"
            f".temperature(Climate.Parameter.span({temp_min:.4f}F, {temp_max:.4f}F))"
            f".humidity(Climate.Parameter.span({humidity_min:.4f}F, {humidity_max:.4f}F))"
            f".continentalness({continentalness})"
            f".erosion({erosion})"
            ".depth(Climate.Parameter.point(0.0F))"
            ".weirdness(Climate.Parameter.span(-1.0F, 1.0F))"
            f".offset({offset:.4f}F)"
            ".build()"
        )
        lines.append(f"        {point}.forEach(point -> mapper.accept(Pair.of(point, PortBiomes.{name.upper()})));")

    lines.extend([
        "    }",
        "}",
        ""
    ])
    (JAVA_ROOT / "NaturalistRegion.java").write_text("\n".join(lines), encoding="utf-8")


def write_surface_rules(entries):
    lines = [
        "package dev.xine.nbport.worldgen;",
        "",
        "import dev.xine.nbport.registry.GeneratedContent;",
        "import net.minecraft.world.level.block.Block;",
        "import net.minecraft.world.level.levelgen.SurfaceRules;",
        "",
        "public final class NaturalistSurfaceRules {",
        "    private NaturalistSurfaceRules() {",
        "    }",
        "",
        "    private static SurfaceRules.RuleSource state(String id) {",
        "        Block block = GeneratedContent.getBlock(id);",
        "        return SurfaceRules.state(block.defaultBlockState());",
        "    }",
        "",
        "    public static SurfaceRules.RuleSource makeRules() {",
        "        return SurfaceRules.sequence("
    ]
    for index, entry in enumerate(entries):
        name, builder = entry
        top = builder.get("top_material", "minecraft:grass_block")
        middle = builder.get("mid_material", "minecraft:dirt")
        lines.extend([
            f"            SurfaceRules.ifTrue(SurfaceRules.isBiome(PortBiomes.{name.upper()}), SurfaceRules.sequence(",
            f"                SurfaceRules.ifTrue(SurfaceRules.ON_FLOOR, state(\"{top}\")),",
            f"                SurfaceRules.ifTrue(SurfaceRules.UNDER_FLOOR, state(\"{middle}\"))",
            f"            )){',' if index < len(entries) - 1 else ''}"
        ])
    lines.extend([
        "        );",
        "    }",
        "}",
        ""
    ])
    (JAVA_ROOT / "NaturalistSurfaceRules.java").write_text("\n".join(lines), encoding="utf-8")


def generate():
    entries = []
    surface_entries = []
    BIOME_ROOT.mkdir(parents=True, exist_ok=True)

    for path in sorted((BP / "biomes").rglob("*.biome.json")):
        document = read_json(path)
        source = document.get("minecraft:biome", {})
        name = biome_identifier(source)
        if not name:
            continue

        data, temperature, downfall = create_biome_data(source, name)
        output = BIOME_ROOT / f"{name}.json"
        output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        entries.append((name, temperature, downfall))

        builder = source.get("components", {}).get("minecraft:surface_builder", {}).get("builder", {})
        if builder:
            surface_entries.append((name, builder))

    names = [entry[0] for entry in entries]
    write_biome_keys(names)
    write_region(entries)
    write_surface_rules(surface_entries)
    print(f"Generated {len(entries)} Java biome definitions and TerraBlender region mappings.")


if __name__ == "__main__":
    generate()
