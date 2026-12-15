import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted" / "Naturalist Biomes Add-On BP"
OUTPUT = ROOT / "build" / "generated" / "sources" / "port" / "java" / "dev" / "xine" / "nbport" / "registry" / "GeneratedContent.java"
VALID_ID = re.compile(r"^[a-z0-9_./-]+$")


def read_json(path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def resource_id(document):
    description = document.get("minecraft:block", document.get("minecraft:item", {})).get("description", {})
    identifier = description.get("identifier", "")
    if ":" not in identifier:
        return None
    namespace, path = identifier.split(":", 1)
    if namespace != "sf_biomes" or not VALID_ID.fullmatch(path):
        return None
    return path


def component_value(components, key, field, default):
    value = components.get(key, {})
    if isinstance(value, dict):
        value = value.get(field, default)
    if isinstance(value, (int, float)):
        return float(value)
    return default


def block_shape(components, key, default):
    value = components.get(key, default)
    if value is False:
        return "Shapes.empty()"
    if value is True or value is None:
        return "Shapes.block()"
    if not isinstance(value, dict):
        return "Shapes.block()"
    origin = value.get("origin", [-8, 0, -8])
    size = value.get("size", [16, 16, 16])
    coords = [
        (float(origin[0]) + 8.0) / 16.0,
        float(origin[1]) / 16.0,
        (float(origin[2]) + 8.0) / 16.0,
        (float(origin[0]) + float(size[0]) + 8.0) / 16.0,
        (float(origin[1]) + float(size[1])) / 16.0,
        (float(origin[2]) + float(size[2]) + 8.0) / 16.0
    ]
    for index in (3,4,5):
        if coords[index] <= coords[index-3]:
            coords[index] = coords[index-3] + 0.001
    return "Shapes.box(" + ", ".join(f"{v:.5f}D" for v in coords) + ")"


def block_definition(path):
    document = read_json(path)
    root = document.get("minecraft:block", {})
    identifier = resource_id(document)
    if not identifier:
        return None
    components = root.get("components", {})
    mining = components.get("minecraft:destructible_by_mining", {})
    explosion = components.get("minecraft:destructible_by_explosion", {})
    if mining is False:
        hardness = -1.0
    else:
        hardness = component_value(components, "minecraft:destructible_by_mining", "seconds_to_destroy", 1.5)
    resistance = component_value(components, "minecraft:destructible_by_explosion", "explosion_resistance", 6.0)
    light = component_value(components, "minecraft:light_emission", "emission", 0)
    friction = component_value(components, "minecraft:friction", "value", 0.6)
    speed = component_value(components, "minecraft:movement_modifier", "value", 1.0)
    jump = component_value(components, "minecraft:jump_modifier", "value", 1.0)
    random_ticks = "minecraft:random_ticking" in components or "minecraft:tick" in components
    tags = set(components)
    requires_tool = any(tag in tags for tag in (
        "tag:minecraft:is_pickaxe_item_destructible",
        "tag:minecraft:is_axe_item_destructible",
        "tag:minecraft:is_shovel_item_destructible"
    ))
    material = components.get("minecraft:material_instances", {})
    no_occlusion = any(
        isinstance(entry, dict) and entry.get("render_method") in {"blend", "alpha_test", "alpha_test_single_sided"}
        for entry in material.values()
    )
    return {
        "id": identifier,
        "hardness": max(-1.0, min(hardness, 100.0)),
        "resistance": max(0.0, min(resistance, 3600000.0)),
        "light": max(0, min(int(light), 15)),
        "friction": max(0.0, min(friction, 1.0)),
        "speed": max(0.01, min(speed, 10.0)),
        "jump": max(0.01, min(jump, 10.0)),
        "random_ticks": random_ticks,
        "requires_tool": requires_tool,
        "no_occlusion": no_occlusion,
        "collision": block_shape(components, "minecraft:collision_box", True),
        "outline": block_shape(components, "minecraft:selection_box", True)
    }


def item_definition(path):
    document = read_json(path)
    identifier = resource_id(document)
    if not identifier:
        return None
    root = document.get("minecraft:item", {})
    components = root.get("components", {})
    stack = components.get("minecraft:max_stack_size", 64)
    if isinstance(stack, dict):
        stack = stack.get("value", 64)
    try:
        stack = int(stack)
    except (TypeError, ValueError):
        stack = 64
    max_damage = components.get("minecraft:durability", {})
    if isinstance(max_damage, dict):
        max_damage = max_damage.get("max_durability", 0)
    else:
        max_damage = 0
    try:
        max_damage = int(max_damage)
    except (TypeError, ValueError):
        max_damage = 0
    return {"id": identifier, "stack": max(1, min(stack, 99)), "max_damage": max(0, max_damage)}


def java_float(value):
    return f"{value:.4f}F"


def generate():
    block_files = sorted((BP / "blocks").rglob("*.block.json"))
    item_files = sorted((BP / "items").rglob("*.item.json"))
    blocks_by_id = {}
    for path in block_files:
        entry = block_definition(path)
        if entry:
            blocks_by_id.setdefault(entry["id"], entry)
    standalone_items = {}
    for path in item_files:
        entry = item_definition(path)
        if entry and entry["id"] not in blocks_by_id:
            standalone_items.setdefault(entry["id"], entry)

    lines = [
        "package dev.xine.nbport.registry;",
        "",
        "import java.util.LinkedHashMap;",
        "import java.util.Map;",
        "import net.minecraft.core.registries.BuiltInRegistries;",
        "import net.minecraft.resources.ResourceLocation;",
        "import net.minecraft.world.item.BlockItem;",
        "import net.minecraft.world.item.Item;",
        "import net.minecraft.world.level.block.Block;",
        "import net.minecraft.world.level.block.state.BlockBehaviour;",
        "import net.minecraft.world.phys.shapes.Shapes;",
        "import net.minecraft.world.phys.shapes.VoxelShape;",
        "import net.minecraftforge.eventbus.api.IEventBus;",
        "import net.minecraftforge.registries.DeferredRegister;",
        "import net.minecraftforge.registries.ForgeRegistries;",
        "import net.minecraftforge.registries.RegistryObject;",
        "import dev.xine.nbport.NBPort;",
        "import dev.xine.nbport.block.PortShapeBlock;",
        "",
        "public final class GeneratedContent {",
        "    private static final DeferredRegister<Block> BLOCKS = DeferredRegister.create(ForgeRegistries.BLOCKS, NBPort.MOD_ID);",
        "    private static final DeferredRegister<Item> ITEMS = DeferredRegister.create(ForgeRegistries.ITEMS, NBPort.MOD_ID);",
        "    private static final Map<String, RegistryObject<Block>> BLOCKS_BY_ID = new LinkedHashMap<>();",
        "",
        "    static {"
    ]
    for entry in blocks_by_id.values():
        lines.append(
            "        registerBlock("
            f"\"{entry['id']}\", {java_float(entry['hardness'])}, {java_float(entry['resistance'])}, "
            f"{entry['light']}, {java_float(entry['friction'])}, {java_float(entry['speed'])}, "
            f"{java_float(entry['jump'])}, {str(entry['random_ticks']).lower()}, "
            f"{str(entry['requires_tool']).lower()}, {str(entry['no_occlusion']).lower()}, "
            f"{entry['collision']}, {entry['outline']});"
        )
    for entry in standalone_items.values():
        properties = f"new Item.Properties().stacksTo({entry['stack']})"
        if entry["max_damage"] > 0:
            properties = f"new Item.Properties().durability({entry['max_damage']})"
        lines.append(f"        ITEMS.register(\"{entry['id']}\", () -> new Item({properties}));")

    lines.extend([
        "    }",
        "",
        "    private GeneratedContent() {}",
        "",
        "    private static void registerBlock(String id, float hardness, float resistance, int light, float friction, float speed, float jump, boolean randomTicks, boolean requiresTool, boolean noOcclusion, VoxelShape collision, VoxelShape outline) {",
        "        BlockBehaviour.Properties properties = BlockBehaviour.Properties.of().strength(hardness, resistance).friction(friction).speedFactor(speed).jumpFactor(jump);",
        "        if (light > 0) properties.lightLevel(state -> light);",
        "        if (randomTicks) properties.randomTicks();",
        "        if (requiresTool) properties.requiresCorrectToolForDrops();",
        "        if (noOcclusion) properties.noOcclusion();",
        "        RegistryObject<Block> block = BLOCKS.register(id, () -> new PortShapeBlock(properties, collision, outline));",
        "        BLOCKS_BY_ID.put(id, block);",
        "        ITEMS.register(id, () -> new BlockItem(block.get(), new Item.Properties()));",
        "    }",
        "",
        "    public static Block getBlock(String sourceId) {",
        "        String id = sourceId;",
        "        int separator = sourceId.indexOf(':');",
        "        String namespace = separator >= 0 ? sourceId.substring(0, separator) : NBPort.MOD_ID;",
        "        if (separator >= 0) id = sourceId.substring(separator + 1);",
        "        if (namespace.equals(\"sf_biomes\") || namespace.equals(NBPort.MOD_ID)) {",
        "            RegistryObject<Block> block = BLOCKS_BY_ID.get(id);",
        "            if (block != null) return block.get();",
        "        }",
        "        return BuiltInRegistries.BLOCK.get(new ResourceLocation(namespace, id));",
        "    }",
        "",
        "    public static void register(IEventBus modBus) {",
        "        BLOCKS.register(modBus);",
        "        ITEMS.register(modBus);",
        "    }",
        "",
        "    public static int blockCount() { return BLOCKS_BY_ID.size(); }",
        "    public static int itemCount() { return ITEMS.getEntries().size(); }",
        "}",
        ""
    ])
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {len(blocks_by_id)} block registrations and {len(standalone_items)} standalone items.")


if __name__ == "__main__":
    generate()
