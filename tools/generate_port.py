import hashlib
import json
import re
from pathlib import Path

from port_scope import is_excluded_non_mob_item

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted" / "Naturalist Biomes Add-On BP"
OUTPUT = ROOT / "build/generated/sources/port/java/dev/xine/nbport/registry/GeneratedContent.java"
VALID_ID = re.compile(r"^[a-z0-9_./-]+$")


def read_json(path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def java_string(value):
    return json.dumps(str(value))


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
    for index in (3, 4, 5):
        if coords[index] <= coords[index - 3]:
            coords[index] = coords[index - 3] + 0.001
    return "Shapes.box(" + ", ".join(f"{value:.5f}D" for value in coords) + ")"


def parse_state(name, specification, enum_types):
    property_name = name.split(":")[-1]
    if isinstance(specification, dict) and "values" in specification:
        values = specification["values"]
        if isinstance(values, dict) and "min" in values and "max" in values:
            return f"IntegerProperty.create({java_string(property_name)}, {int(values['min'])}, {int(values['max'])})"
        specification = values
    if not isinstance(specification, list) or not specification:
        return None
    if all(isinstance(value, bool) for value in specification):
        return f"BooleanProperty.create({java_string(property_name)})"
    if all(isinstance(value, int) and not isinstance(value, bool) for value in specification):
        ordered = sorted(set(specification))
        if ordered == list(range(ordered[0], ordered[-1] + 1)):
            return f"IntegerProperty.create({java_string(property_name)}, {ordered[0]}, {ordered[-1]})"
        return None
    if all(isinstance(value, str) for value in specification):
        values = list(dict.fromkeys(specification))
        digest = hashlib.sha1("\0".join(values).encode("utf-8")).hexdigest()[:10]
        enum_name = "PortState_" + digest
        enum_types[enum_name] = values
        return f"EnumProperty.create({java_string(property_name)}, {enum_name}.class)"
    return None


def is_source_leaves(components):
    return any(
        key.startswith("sf_biomes:") and "leaves" in key
        for key in components
    )


def source_states(root, enum_types):
    description = root.get("description", {})
    components = root.get("components", {})
    leaf_block = is_source_leaves(components)
    states = {}
    for name, spec in description.get("states", {}).items():
        property_name = name.split(":")[-1]
        if leaf_block and property_name in {"persistent_bit", "distance"}:
            continue
        expression = parse_state(name, spec, enum_types)
        if expression:
            states[property_name] = expression
    liquid_detection = components.get("minecraft:liquid_detection", {})
    rules = liquid_detection.get("detection_rules", []) if isinstance(liquid_detection, dict) else []
    if not leaf_block and any(
        isinstance(rule, dict) and rule.get("can_contain_liquid") and rule.get("liquid_type", "water") == "water"
        for rule in rules
    ):
        states["waterlogged"] = 'BooleanProperty.create("waterlogged")'
    for trait in description.get("traits", {}).values():
        if not isinstance(trait, dict):
            continue
        for state_name in trait.get("enabled_states", []):
            key = state_name.split(":")[-1]
            if key in states:
                continue
            if key == "cardinal_direction":
                states[key] = 'DirectionProperty.create("cardinal_direction", Direction.Plane.HORIZONTAL)'
            elif key == "cardinal_connections":
                for direction in ("north", "south", "east", "west"):
                    property_name = "connection_" + direction
                    states[property_name] = f'BooleanProperty.create("{property_name}")'
            elif key == "corner_and_cardinal_direction":
                states["cardinal_direction"] = 'DirectionProperty.create("cardinal_direction", Direction.Plane.HORIZONTAL)'
                values = ["none", "inner_left", "inner_right", "outer_left", "outer_right"]
                digest = hashlib.sha1("\0".join(values).encode("utf-8")).hexdigest()[:10]
                enum_name = "PortState_" + digest
                enum_types[enum_name] = values
                states["corner"] = f'EnumProperty.create("corner", {enum_name}.class)'
            elif key == "block_face":
                states[key] = 'DirectionProperty.create("block_face")'
            elif key == "vertical_half":
                values = ["bottom", "top"]
                digest = hashlib.sha1("\0".join(values).encode("utf-8")).hexdigest()[:10]
                enum_name = "PortState_" + digest
                enum_types[enum_name] = values
                states[key] = f'EnumProperty.create("vertical_half", {enum_name}.class)'
    return states


def sapling_component(components):
    source = components.get("sf_biomes:sapling")
    if source is None:
        return None
    if not isinstance(source, dict):
        raise ValueError("sf_biomes:sapling component must be an object")

    grid_size = source.get("grid_size", [1, 1])
    if (
        not isinstance(grid_size, list) or len(grid_size) != 2
        or not all(isinstance(value, int) and not isinstance(value, bool) and value > 0 for value in grid_size)
    ):
        raise ValueError("sf_biomes:sapling grid_size must be two positive integers")

    raw_features = source.get("place_features", [])
    if not isinstance(raw_features, list) or not raw_features:
        raise ValueError("sf_biomes:sapling place_features must be a non-empty array")

    variants = []
    for index, raw_feature in enumerate(raw_features):
        if not isinstance(raw_feature, str):
            raise ValueError(f"sf_biomes:sapling place_features[{index}] must be a JSON string")
        try:
            feature = json.loads(raw_feature)
        except json.JSONDecodeError as error:
            raise ValueError(f"sf_biomes:sapling place_features[{index}] is invalid JSON: {error}") from error

        feature_id = feature.get("id")
        structure_id = feature.get("structureId")
        if not isinstance(feature_id, str) or not isinstance(structure_id, str):
            raise ValueError(f"sf_biomes:sapling place_features[{index}] is missing id or structureId")

        def normalize_source_id(value, label):
            namespace, path = value.split(":", 1) if ":" in value else ("sf_biomes", value)
            if namespace != "sf_biomes" or not VALID_ID.fullmatch(path):
                raise ValueError(f"sf_biomes:sapling {label} has an unsupported identifier: {value}")
            return path

        feature_path = normalize_source_id(feature_id, "feature id")
        structure_path = normalize_source_id(structure_id, "structure id")
        offsets = []
        for axis in ("offsetX", "offsetY", "offsetZ"):
            value = feature.get(axis, 0)
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"sf_biomes:sapling {axis} must be an integer")
            offsets.append(value)

        variant_grid = feature.get("gridSize", grid_size)
        if (
            not isinstance(variant_grid, list) or len(variant_grid) != 2
            or not all(isinstance(value, int) and not isinstance(value, bool) and value > 0 for value in variant_grid)
        ):
            raise ValueError(f"sf_biomes:sapling place_features[{index}] gridSize must be two positive integers")

        variants.append({
            "feature_id": feature_path,
            "structure_id": structure_path,
            "offset_x": offsets[0],
            "offset_y": offsets[1],
            "offset_z": offsets[2],
            "grid_width": variant_grid[0],
            "grid_depth": variant_grid[1]
        })

    return {
        "grid_width": grid_size[0],
        "grid_depth": grid_size[1],
        "variants": variants
    }


def block_definition(path, enum_types):
    document = read_json(path)
    root = document.get("minecraft:block", {})
    identifier = resource_id(document)
    if not identifier:
        return None
    components = root.get("components", {})
    mining = components.get("minecraft:destructible_by_mining", {})
    hardness = -1.0 if mining is False else component_value(components, "minecraft:destructible_by_mining", "seconds_to_destroy", 1.5)
    resistance = component_value(components, "minecraft:destructible_by_explosion", "explosion_resistance", 6.0)
    light = component_value(components, "minecraft:light_emission", "emission", 0)
    friction = component_value(components, "minecraft:friction", "value", 0.6)
    speed = component_value(components, "minecraft:movement_modifier", "value", 1.0)
    jump = component_value(components, "minecraft:jump_modifier", "value", 1.0)
    sapling = sapling_component(components)
    random_ticks = "minecraft:random_ticking" in components or sapling is not None
    light_dampening = components.get("minecraft:light_dampening")
    if not isinstance(light_dampening, (int, float)):
        light_dampening = None
    else:
        light_dampening = max(0, min(int(light_dampening), 15))
    liquid_detection = components.get("minecraft:liquid_detection", {})
    detection_rules = liquid_detection.get("detection_rules", []) if isinstance(liquid_detection, dict) else []
    breaks_on_liquid = any(isinstance(rule, dict) and rule.get("on_liquid_touches") == "broken" for rule in detection_rules)
    flammable = components.get("minecraft:flammable", {})
    if not isinstance(flammable, dict):
        flammable = {}
    flammability = max(0, min(int(flammable.get("destroy_chance_modifier", 0) or 0), 300))
    fire_spread_speed = max(0, min(int(flammable.get("catch_chance_modifier", 0) or 0), 300))
    redstone_component = components.get("minecraft:redstone_conductivity")
    redstone_conductor = None
    if isinstance(redstone_component, dict) and isinstance(redstone_component.get("redstone_conductor"), bool):
        redstone_conductor = redstone_component["redstone_conductor"]
    movable = components.get("minecraft:movable", {})
    movement_type = movable.get("movement_type") if isinstance(movable, dict) else None
    push_reactions = {
        "pushable": "NORMAL",
        "popped": "DESTROY",
        "immovable": "BLOCK",
        "push_only": "PUSH_ONLY",
        "pass_through": "IGNORE"
    }
    push_reaction = push_reactions.get(movement_type)
    tags = set(components)
    requires_tool = any("is_" + tool + "_item_destructible" in tag for tag in tags for tool in ("pickaxe", "axe", "shovel", "hoe", "shears"))
    material = components.get("minecraft:material_instances", {})
    no_occlusion = any(
        isinstance(entry, dict) and entry.get("render_method") in {"blend", "alpha_test", "alpha_test_single_sided", "alpha_test_to_opaque"}
        for entry in material.values()
    )
    leaf_block = is_source_leaves(components)
    states = source_states(root, enum_types)
    return {
        "id": identifier,
        "leaves": leaf_block,
        "hardness": max(-1.0, min(hardness, 100.0)),
        "resistance": max(0.0, min(resistance, 3600000.0)),
        "light": max(0, min(int(light), 15)),
        "friction": max(0.0, min(friction, 1.0)),
        "speed": max(0.01, min(speed, 10.0)),
        "jump": max(0.01, min(jump, 10.0)),
        "random_ticks": random_ticks,
        "light_dampening": light_dampening,
        "breaks_on_liquid": breaks_on_liquid,
        "flammability": flammability,
        "fire_spread_speed": fire_spread_speed,
        "redstone_conductor": redstone_conductor,
        "push_reaction": push_reaction,
        "requires_tool": requires_tool,
        "no_occlusion": no_occlusion,
        "collision": block_shape(components, "minecraft:collision_box", True),
        "outline": block_shape(components, "minecraft:selection_box", True),
        "states": states,
        "sapling": sapling
    }


def item_definition(path):
    document = read_json(path)
    identifier = resource_id(document)
    if not identifier:
        return None
    components = document.get("minecraft:item", {}).get("components", {})
    stack = components.get("minecraft:max_stack_size", 64)
    if isinstance(stack, dict):
        stack = stack.get("value", 64)
    try:
        stack = int(stack)
    except (TypeError, ValueError):
        stack = 64
    damage = components.get("minecraft:durability", {})
    if isinstance(damage, dict):
        damage = damage.get("max_durability", 0)
    else:
        damage = 0
    try:
        damage = int(damage)
    except (TypeError, ValueError):
        damage = 0
    return {"id": identifier, "stack": max(1, min(stack, 99)), "max_damage": max(0, damage)}


def emit_enum(enum_name, values):
    lines = [f"    private enum {enum_name} implements StringRepresentable {{"]
    constants = []
    used = set()
    for index, value in enumerate(values):
        token = re.sub(r"[^A-Z0-9_]", "_", value.upper())
        if not token or token[0].isdigit():
            token = "VALUE_" + token
        base = token
        suffix = 2
        while token in used:
            token = f"{base}_{suffix}"
            suffix += 1
        used.add(token)
        constants.append(f"        {token}({java_string(value)})")
    lines.extend([",\n".join(constants) + ";", "        private final String serializedName;",
                  f"        {enum_name}(String serializedName) {{ this.serializedName = serializedName; }}",
                  "        @Override public String getSerializedName() { return this.serializedName; }",
                  "    }"])
    return lines


def generate():
    enum_types = {}
    blocks_by_id = {}
    for path in sorted((BP / "blocks").rglob("*.block.json")):
        entry = block_definition(path, enum_types)
        if entry:
            blocks_by_id.setdefault(entry["id"], entry)

    standalone_items = {}
    block_item_options = {}
    for path in sorted((BP / "items").rglob("*.item.json")):
        entry = item_definition(path)
        if not entry:
            continue
        if entry["id"] in blocks_by_id:
            block_item_options.setdefault(entry["id"], entry)
        elif not is_excluded_non_mob_item(entry["id"]):
            standalone_items.setdefault(entry["id"], entry)

    lines = [
        "package dev.xine.nbport.registry;",
        "",
        "import java.util.LinkedHashMap;",
        "import java.util.List;",
        "import java.util.Map;",
        "import java.util.function.Supplier;",
        "import net.minecraft.core.Direction;",
        "import net.minecraft.core.registries.Registries;",
        "import net.minecraft.network.chat.Component;",
        "import net.minecraft.world.item.CreativeModeTab;",
        "import net.minecraft.world.item.ItemStack;",
        "import net.minecraft.world.item.Items;",
        "import net.minecraft.core.registries.BuiltInRegistries;",
        "import net.minecraft.resources.ResourceLocation;",
        "import net.minecraft.util.StringRepresentable;",
        "import net.minecraft.world.item.BlockItem;",
        "import net.minecraft.world.item.Item;",
        "import net.minecraft.world.level.block.Block;",
        "import net.minecraft.world.level.block.state.BlockBehaviour;",
        "import net.minecraft.world.level.block.state.StateDefinition;",
        "import net.minecraft.world.level.block.state.BlockState;",
        "import net.minecraft.world.level.block.state.properties.BooleanProperty;",
        "import net.minecraft.world.level.block.state.properties.DirectionProperty;",
        "import net.minecraft.world.level.block.state.properties.EnumProperty;",
        "import net.minecraft.world.level.block.state.properties.IntegerProperty;",
        "import net.minecraft.world.level.block.state.properties.Property;",
        "import net.minecraft.world.level.material.PushReaction;",
        "import net.minecraft.world.phys.shapes.Shapes;",
        "import net.minecraft.world.phys.shapes.VoxelShape;",
        "import net.minecraftforge.eventbus.api.IEventBus;",
        "import net.minecraftforge.registries.DeferredRegister;",
        "import net.minecraftforge.registries.ForgeRegistries;",
        "import net.minecraftforge.registries.RegistryObject;",
        "import dev.xine.nbport.NBPort;",
        "import dev.xine.nbport.block.PortShapeBlock;",
        "import dev.xine.nbport.block.PortLeavesBlock;",
        "import dev.xine.nbport.block.PortSaplingBlock;",
        "",
        "public final class GeneratedContent {",
        "    private static final DeferredRegister<Block> BLOCKS = DeferredRegister.create(ForgeRegistries.BLOCKS, NBPort.MOD_ID);",
        "    private static final DeferredRegister<Item> ITEMS = DeferredRegister.create(ForgeRegistries.ITEMS, NBPort.MOD_ID);",
        "    private static final DeferredRegister<CreativeModeTab> TABS = DeferredRegister.create(Registries.CREATIVE_MODE_TAB, NBPort.MOD_ID);",
        "    private static final Map<String, RegistryObject<Block>> BLOCKS_BY_ID = new LinkedHashMap<>();",
        "    private static final RegistryObject<CreativeModeTab> CONTENT_TAB = TABS.register(\"content\", () -> CreativeModeTab.builder()",
        "        .title(Component.translatable(\"itemGroup.nbport\"))",
        "        .icon(() -> new ItemStack(Items.APPLE))",
        "        .displayItems((parameters, output) -> {",
        "            ITEMS.getEntries().forEach(entry -> output.accept(entry.get()));",
        "            GeneratedNaturalistEntities.ITEMS.getEntries().forEach(entry -> output.accept(entry.get()));",
        "        })",
        "        .build());",
        ""
    ]
    for enum_name, values in enum_types.items():
        lines.extend(emit_enum(enum_name, values))
        lines.append("")

    state_classes = {}
    for index, entry in enumerate(blocks_by_id.values()):
        if not entry["states"] and not entry["leaves"] and not entry["sapling"]:
            continue
        class_name = f"GeneratedStateBlock_{index}"
        property_fields = {}
        for state_index, (state_name, expression) in enumerate(entry["states"].items()):
            field_name = f"STATE_{index}_{state_index}"
            property_fields[state_name] = field_name
            lines.append(f"    private static final Property<?> {field_name} = {expression};")

        if entry["sapling"]:
            if "growth_stage" not in property_fields:
                raise ValueError(f"Sapling {entry['id']} has no growth_stage block state")
            base_class = "PortSaplingBlock"
            sapling = entry["sapling"]
            constructor = [
                f"        private {class_name}(BlockBehaviour.Properties properties, VoxelShape collision, VoxelShape outline, int flammability, int fireSpreadSpeed, int lightDampening, boolean breaksOnLiquid) {{",
                f"            super(properties, collision, outline, flammability, fireSpreadSpeed, lightDampening, breaksOnLiquid, new ResourceLocation(NBPort.MOD_ID, {java_string(entry['id'])}), {sapling['grid_width']}, {sapling['grid_depth']}, List.of("
            ]
            for variant_index, variant in enumerate(sapling["variants"]):
                suffix = "," if variant_index < len(sapling["variants"]) - 1 else ""
                constructor.append(
                    f"                new PortSaplingBlock.GrowthVariant(new ResourceLocation(NBPort.MOD_ID, {java_string(variant['feature_id'])}), "
                    f"new ResourceLocation(NBPort.MOD_ID, {java_string(variant['structure_id'])}), "
                    f"{variant['offset_x']}, {variant['offset_y']}, {variant['offset_z']}, "
                    f"{variant['grid_width']}, {variant['grid_depth']}){suffix}"
                )
            constructor.extend([
                f"            ), (IntegerProperty) {property_fields['growth_stage']});",
                "        }"
            ])
        else:
            base_class = "PortLeavesBlock" if entry["leaves"] else "PortShapeBlock"
            constructor = [
                f"        private {class_name}(BlockBehaviour.Properties properties, VoxelShape collision, VoxelShape outline, int flammability, int fireSpreadSpeed, int lightDampening, boolean breaksOnLiquid) {{",
                "            super(properties, collision, outline, flammability, fireSpreadSpeed, lightDampening, breaksOnLiquid);",
                "        }"
            ]

        state_definition = (
            f"            builder.add({', '.join(property_fields.values())});"
            if property_fields else ""
        )
        lines.extend([
            f"    private static final class {class_name} extends {base_class} {{",
            *constructor,
            "        @Override protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {",
            "            super.createBlockStateDefinition(builder);",
            state_definition,
            "        }",
            "    }",
            ""
        ])
        state_classes[index] = {"class_name": class_name, "property_fields": property_fields}

    lines.extend(["    static {"])
    for index, entry in enumerate(blocks_by_id.values()):
        local = f"properties_{index}"
        lines.append(
            f"        BlockBehaviour.Properties {local} = BlockBehaviour.Properties.of()"
            f".strength({entry['hardness']:.4f}F, {entry['resistance']:.4f}F)"
            f".friction({entry['friction']:.4f}F).speedFactor({entry['speed']:.4f}F).jumpFactor({entry['jump']:.4f}F);"
        )
        if entry["light"] > 0:
            lines.append(f"        {local}.lightLevel(state -> {entry['light']});")
        if entry["random_ticks"]:
            lines.append(f"        {local}.randomTicks();")
        if entry["requires_tool"]:
            lines.append(f"        {local}.requiresCorrectToolForDrops();")
        if entry["no_occlusion"]:
            lines.append(f"        {local}.noOcclusion();")
        if entry["redstone_conductor"] is not None:
            lines.append(f"        {local}.isRedstoneConductor((state, level, pos) -> {str(entry['redstone_conductor']).lower()});")
        if entry["push_reaction"] is not None:
            lines.append(f"        {local}.pushReaction(PushReaction.{entry['push_reaction']});")
        block_item_stack = block_item_options.get(entry["id"], {}).get("stack", 64)
        if entry["states"] or entry["leaves"] or entry["sapling"]:
            class_name = state_classes[index]["class_name"]
            lines.append(
                f"        registerStatefulBlock(\"{entry['id']}\", () -> new {class_name}({local},"
                f" {entry['collision']}, {entry['outline']}, {entry['flammability']}, {entry['fire_spread_speed']}, {entry['light_dampening'] if entry['light_dampening'] is not None else 0}, {str(entry['breaks_on_liquid']).lower()}), {block_item_stack});"
            )
        else:
            lines.append(
                f"        registerBlock(\"{entry['id']}\", {local}, {entry['collision']}, {entry['outline']},"
                f" {entry['flammability']}, {entry['fire_spread_speed']}, {entry['light_dampening'] if entry['light_dampening'] is not None else 0}, {str(entry['breaks_on_liquid']).lower()}, {block_item_stack});"
            )
    custom_bucket_ids = {
        "coelacanth_bucket",
        "silverside_bucket",
        "bucket_jelly",
        "bucket_jelly_small",
        "bucket_jelly_large"
    }
    for entry in standalone_items.values():
        if entry["id"] in custom_bucket_ids:
            continue
        properties = f"new Item.Properties().stacksTo({entry['stack']})"
        if entry["max_damage"] > 0:
            properties = f"new Item.Properties().durability({entry['max_damage']})"
        lines.append(f"        ITEMS.register(\"{entry['id']}\", () -> new Item({properties}));")
    lines.extend([
        "    }",
        "",
        "    private GeneratedContent() {}",
        "",
        "    private static void registerBlock(String id, BlockBehaviour.Properties properties, VoxelShape collision, VoxelShape outline, int flammability, int fireSpreadSpeed, int lightDampening, boolean breaksOnLiquid, int itemStackSize) {",
        "        RegistryObject<Block> block = BLOCKS.register(id, () -> new PortShapeBlock(properties, collision, outline, flammability, fireSpreadSpeed, lightDampening, breaksOnLiquid));",
        "        BLOCKS_BY_ID.put(id, block);",
        "        ITEMS.register(id, () -> new BlockItem(block.get(), new Item.Properties().stacksTo(itemStackSize)));",
        "    }",
        "",
        "    private static void registerStatefulBlock(String id, Supplier<Block> blockFactory, int itemStackSize) {",
        "        RegistryObject<Block> block = BLOCKS.register(id, blockFactory);",
        "        BLOCKS_BY_ID.put(id, block);",
        "        ITEMS.register(id, () -> new BlockItem(block.get(), new Item.Properties().stacksTo(itemStackSize)));",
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
        "    public static void register(IEventBus modBus) { BLOCKS.register(modBus); ITEMS.register(modBus); TABS.register(modBus); }",
        "    public static int blockCount() { return BLOCKS_BY_ID.size(); }",
        "}",
        ""
    ])
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {len(blocks_by_id)} block registrations ({sum(len(v['states']) > 0 for v in blocks_by_id.values())} stateful) and {len(standalone_items)} standalone items.")
    print(f"Generated {len(enum_types)} source-backed state enums.")


if __name__ == "__main__":
    generate()
