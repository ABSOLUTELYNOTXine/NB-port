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


def number_component(components, key, field, default):
    value = components.get(key, {})
    if isinstance(value, dict):
        result = value.get(field, default)
        try:
            return float(result)
        except (TypeError, ValueError):
            return default
    return default


def block_definition(path):
    document = read_json(path)
    root = document.get("minecraft:block", {})
    identifier = resource_id(document)
    if not identifier:
        return None

    components = root.get("components", {})
    hardness = number_component(components, "minecraft:destructible_by_mining", "seconds_to_destroy", 1.5)
    resistance = number_component(components, "minecraft:destructible_by_explosion", "explosion_resistance", 6.0)
    light = number_component(components, "minecraft:light_emission", "emission", 0)
    collision = components.get("minecraft:collision_box", True)
    no_collision = collision is False
    material = components.get("minecraft:material_instances", {})
    no_occlusion = any(
        isinstance(entry, dict) and entry.get("render_method") in {"blend", "alpha_test"}
        for entry in material.values()
    )
    return {
        "id": identifier,
        "hardness": max(0.0, min(hardness, 100.0)),
        "resistance": max(0.0, min(resistance, 3600000.0)),
        "light": max(0, min(int(light), 15)),
        "no_collision": no_collision,
        "no_occlusion": no_occlusion,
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
    return {"id": identifier, "stack": max(1, min(stack, 99))}


def java_float(value):
    return f"{value:.3f}F"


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
        "import net.minecraftforge.eventbus.api.IEventBus;",
        "import net.minecraftforge.registries.DeferredRegister;",
        "import net.minecraftforge.registries.ForgeRegistries;",
        "import net.minecraftforge.registries.RegistryObject;",
        "import dev.xine.nbport.NBPort;",
        "",
        "public final class GeneratedContent {",
        "    private static final DeferredRegister<Block> BLOCKS = DeferredRegister.create(ForgeRegistries.BLOCKS, NBPort.MOD_ID);",
        "    private static final DeferredRegister<Item> ITEMS = DeferredRegister.create(ForgeRegistries.ITEMS, NBPort.MOD_ID);",
        "    private static final Map<String, RegistryObject<Block>> BLOCKS_BY_ID = new LinkedHashMap<>();",
        "",
        "    static {"
    ]

    for entry in blocks_by_id.values():
        props = (
            f"registerBlock(\"{entry['id']}\", {java_float(entry['hardness'])}, "
            f"{java_float(entry['resistance'])}, {entry['light']}, "
            f"{str(entry['no_collision']).lower()}, {str(entry['no_occlusion']).lower()});"
        )
        lines.append("        " + props)

    for entry in standalone_items.values():
        lines.append(
            f"        ITEMS.register(\"{entry['id']}\", () -> new Item(new Item.Properties().stacksTo({entry['stack']})));"
        )

    lines.extend([
        "    }",
        "",
        "    private GeneratedContent() {",
        "    }",
        "",
        "    private static void registerBlock(String id, float hardness, float resistance, int light, boolean noCollision, boolean noOcclusion) {",
        "        BlockBehaviour.Properties properties = BlockBehaviour.Properties.of().strength(hardness, resistance);",
        "        if (light > 0) {",
        "            properties.lightLevel(state -> light);",
        "        }",
        "        if (noCollision) {",
        "            properties.noCollission();",
        "        }",
        "        if (noOcclusion) {",
        "            properties.noOcclusion();",
        "        }",
        "        RegistryObject<Block> block = BLOCKS.register(id, () -> new Block(properties));",
        "        BLOCKS_BY_ID.put(id, block);",
        "        ITEMS.register(id, () -> new BlockItem(block.get(), new Item.Properties()));",
        "    }",
        "",
        "    public static Block getBlock(String sourceId) {",
        "        String id = sourceId;",
        "        int separator = sourceId.indexOf(':');",
        "        String namespace = separator >= 0 ? sourceId.substring(0, separator) : NBPort.MOD_ID;",
        "        if (separator >= 0) {",
        "            id = sourceId.substring(separator + 1);",
        "        }",
        "        if (namespace.equals(\"sf_biomes\")) {",
        "            RegistryObject<Block> block = BLOCKS_BY_ID.get(id);",
        "            if (block != null) {",
        "                return block.get();",
        "            }",
        "        }",
        "        return BuiltInRegistries.BLOCK.get(new ResourceLocation(namespace, id));",
        "    }",
        "",
        "    public static void register(IEventBus modBus) {",
        "        BLOCKS.register(modBus);",
        "        ITEMS.register(modBus);",
        "    }",
        "",
        "    public static int blockCount() {",
        "        return BLOCKS_BY_ID.size();",
        "    }",
        "}",
        ""
    ])

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {len(blocks_by_id)} block registrations and {len(standalone_items)} standalone item registrations.")
    print("Bedrock structures are intentionally excluded from the Java port.")


if __name__ == "__main__":
    generate()
