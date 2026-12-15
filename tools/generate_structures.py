import gzip
import json
import re
import struct
import zlib
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted" / "Naturalist Biomes Add-On BP"
SOURCE_ROOT = BP / "structures"
FEATURE_ROOT = BP / "features"
OUTPUT_ROOT = ROOT / "build" / "generated" / "resources" / "port" / "data" / "nbport" / "structures"
REPORT_ROOT = ROOT / "build" / "generated" / "resources" / "port"
JAVA_DATA_VERSION = 3465
MAX_STRUCTURE_BLOCKS = 8_000_000
VALID_ID = re.compile(r"^[a-z0-9_./-]+$")


class NbtTag:
    __slots__ = ("type", "value")

    def __init__(self, tag_type, value):
        self.type = tag_type
        self.value = value


class LittleEndianNbtReader:
    def __init__(self, data):
        self.data = memoryview(data)
        self.offset = 0

    def take(self, size):
        if size < 0 or self.offset + size > len(self.data):
            raise ValueError(f"NBT ended unexpectedly at byte {self.offset}, requested {size}")
        result = self.data[self.offset:self.offset + size]
        self.offset += size
        return result

    def u8(self):
        return self.take(1)[0]

    def i8(self):
        return struct.unpack("<b", self.take(1))[0]

    def u16(self):
        return struct.unpack("<H", self.take(2))[0]

    def i16(self):
        return struct.unpack("<h", self.take(2))[0]

    def i32(self):
        return struct.unpack("<i", self.take(4))[0]

    def i64(self):
        return struct.unpack("<q", self.take(8))[0]

    def f32(self):
        return struct.unpack("<f", self.take(4))[0]

    def f64(self):
        return struct.unpack("<d", self.take(8))[0]

    def string(self):
        length = self.u16()
        return bytes(self.take(length)).decode("utf-8")

    def payload(self, tag_type, depth=0):
        if depth > 512:
            raise ValueError("NBT nesting exceeds 512 levels")
        if tag_type == 1:
            return NbtTag(tag_type, self.i8())
        if tag_type == 2:
            return NbtTag(tag_type, self.i16())
        if tag_type == 3:
            return NbtTag(tag_type, self.i32())
        if tag_type == 4:
            return NbtTag(tag_type, self.i64())
        if tag_type == 5:
            return NbtTag(tag_type, self.f32())
        if tag_type == 6:
            return NbtTag(tag_type, self.f64())
        if tag_type == 7:
            length = self.i32()
            return NbtTag(tag_type, bytes(self.take(length)))
        if tag_type == 8:
            return NbtTag(tag_type, self.string())
        if tag_type == 9:
            element_type = self.u8()
            length = self.i32()
            if length < 0 or length > MAX_STRUCTURE_BLOCKS * 4:
                raise ValueError(f"Invalid NBT list length: {length}")
            return NbtTag(tag_type, (element_type, [self.payload(element_type, depth + 1) for _ in range(length)]))
        if tag_type == 10:
            values = {}
            while True:
                child_type = self.u8()
                if child_type == 0:
                    break
                if child_type > 12:
                    raise ValueError(f"Invalid NBT tag type: {child_type}")
                name = self.string()
                values[name] = self.payload(child_type, depth + 1)
            return NbtTag(tag_type, values)
        if tag_type == 11:
            length = self.i32()
            if length < 0 or length > MAX_STRUCTURE_BLOCKS:
                raise ValueError(f"Invalid NBT int-array length: {length}")
            return NbtTag(tag_type, [self.i32() for _ in range(length)])
        if tag_type == 12:
            length = self.i32()
            if length < 0 or length > MAX_STRUCTURE_BLOCKS:
                raise ValueError(f"Invalid NBT long-array length: {length}")
            return NbtTag(tag_type, [self.i64() for _ in range(length)])
        raise ValueError(f"Unsupported NBT tag type: {tag_type}")

    def named_root(self):
        tag_type = self.u8()
        if tag_type != 10:
            raise ValueError(f"Expected root compound, got tag type {tag_type}")
        name = self.string()
        return name, self.payload(tag_type)

    def unnamed_compound(self):
        return self.payload(10)


def unwrap(compound, key, default=None):
    tag = compound.get(key) if isinstance(compound, dict) else None
    return tag.value if isinstance(tag, NbtTag) else default


def list_values(tag):
    if not isinstance(tag, NbtTag):
        return []
    if tag.type == 9:
        return tag.value[1]
    if tag.type == 11:
        return [NbtTag(3, value) for value in tag.value]
    if tag.type == 12:
        return [NbtTag(4, value) for value in tag.value]
    return []


def tag_scalar(tag, default=None):
    return tag.value if isinstance(tag, NbtTag) else default


def read_bedrock_structure(path):
    raw = path.read_bytes()
    _, root_tag = LittleEndianNbtReader(raw).named_root()
    if root_tag.type != 10:
        raise ValueError("Bedrock structure root is not a compound")
    root = root_tag.value
    compression = unwrap(root, "compression", 0)
    structure_tag = root.get("structure")
    if compression == 1:
        if not isinstance(structure_tag, NbtTag) or structure_tag.type != 7:
            raise ValueError("Compressed structure has no byte-array structure payload")
        inflated = zlib.decompress(structure_tag.value)
        try:
            _, structure_root = LittleEndianNbtReader(inflated).named_root()
        except Exception:
            structure_root = LittleEndianNbtReader(inflated).unnamed_compound()
        if structure_root.type != 10:
            raise ValueError("Decompressed structure payload is not a compound")
        root = dict(root)
        root["structure"] = NbtTag(10, structure_root.value)
    elif not isinstance(structure_tag, NbtTag) or structure_tag.type != 10:
        raise ValueError("Uncompressed structure tag is not a compound")
    return root


def be_string(value):
    encoded = str(value).encode("utf-8")
    if len(encoded) > 65535:
        raise ValueError("NBT string exceeds 65535 bytes")
    return struct.pack(">H", len(encoded)) + encoded


def be_payload(tag_type, value):
    if tag_type == 1:
        return struct.pack(">b", int(value))
    if tag_type == 2:
        return struct.pack(">h", int(value))
    if tag_type == 3:
        return struct.pack(">i", int(value))
    if tag_type == 4:
        return struct.pack(">q", int(value))
    if tag_type == 5:
        return struct.pack(">f", float(value))
    if tag_type == 6:
        return struct.pack(">d", float(value))
    if tag_type == 7:
        raw = bytes(value)
        return struct.pack(">i", len(raw)) + raw
    if tag_type == 8:
        return be_string(value)
    if tag_type == 9:
        element_type, items = value
        return bytes([element_type]) + struct.pack(">i", len(items)) + b"".join(be_payload(element_type, item) for item in items)
    if tag_type == 10:
        output = bytearray()
        for name, child_type, child_value in value:
            output.append(child_type)
            output.extend(be_string(name))
            output.extend(be_payload(child_type, child_value))
        output.append(0)
        return bytes(output)
    if tag_type == 11:
        return struct.pack(">i", len(value)) + b"".join(struct.pack(">i", int(item)) for item in value)
    if tag_type == 12:
        return struct.pack(">i", len(value)) + b"".join(struct.pack(">q", int(item)) for item in value)
    raise ValueError(f"Unsupported Java NBT tag type: {tag_type}")


def compound_tag(values):
    return [(name, tag_type, value) for name, tag_type, value in values]


def list_tag(element_type, values):
    return (element_type, values)


def java_structure_bytes(size, palette, blocks, entities):
    palette_values = []
    for entry in palette:
        properties = entry.get("Properties", {})
        state_fields = [("Name", 8, entry["Name"])]
        if properties:
            state_fields.append(("Properties", 10, compound_tag([
                (key, 8, value) for key, value in sorted(properties.items())
            ])))
        palette_values.append(compound_tag(state_fields))

    block_values = []
    for block in blocks:
        block_values.append(compound_tag([
            ("pos", 9, list_tag(3, [int(block["pos"][0]), int(block["pos"][1]), int(block["pos"][2])])),
            ("state", 3, int(block["state"]))
        ]))

    entity_values = []
    for entity in entities:
        entity_values.append(entity)

    root = compound_tag([
        ("DataVersion", 3, JAVA_DATA_VERSION),
        ("size", 9, list_tag(3, [int(size[0]), int(size[1]), int(size[2])])),
        ("palette", 9, list_tag(10, palette_values)),
        ("blocks", 9, list_tag(10, block_values)),
        ("entities", 9, list_tag(10, entity_values))
    ])
    raw = bytes([10]) + be_string("") + be_payload(10, root)
    return gzip.compress(raw, compresslevel=9, mtime=0)


def source_block_id(value):
    if not isinstance(value, str) or ":" not in value:
        return None
    namespace, path = value.split(":", 1)
    if not VALID_ID.fullmatch(path):
        return None
    if namespace == "sf_biomes":
        namespace = "nbport"
    if not re.fullmatch(r"[a-z0-9_.-]+", namespace):
        return None
    return namespace + ":" + path


def scalar_to_property(value):
    if isinstance(value, NbtTag):
        if value.type == 1:
            return "true" if value.value != 0 else "false"
        value = value.value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float, str)):
        return str(value).lower() if isinstance(value, bool) else str(value)
    return None


def load_source_block_states():
    result = {}
    for path in sorted((BP / "blocks").rglob("*.block.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        root = document.get("minecraft:block", {})
        identifier = root.get("description", {}).get("identifier", "")
        normalized = source_block_id(identifier)
        if not normalized:
            continue
        description = root.get("description", {})
        components = root.get("components", {})
        leaf_block = any(
            key.startswith("sf_biomes:") and "leaves" in key
            for key in components
        )
        allowed = {}
        for raw_name, specification in description.get("states", {}).items():
            name = raw_name.split(":")[-1]
            if leaf_block and name == "persistent_bit":
                name = "persistent"
            values = specification.get("values") if isinstance(specification, dict) else specification
            if isinstance(values, dict) and "min" in values and "max" in values:
                allowed[name] = set(str(value) for value in range(int(values["min"]), int(values["max"]) + 1))
            elif isinstance(values, list):
                allowed[name] = {scalar_to_property(value) for value in values}
        if leaf_block:
            allowed["distance"] = {str(value) for value in range(1, 8)}
            allowed["persistent"] = {"true", "false"}
        for trait in description.get("traits", {}).values():
            if not isinstance(trait, dict):
                continue
            for raw_name in trait.get("enabled_states", []):
                name = raw_name.split(":")[-1]
                trait_values = {
                    "cardinal_direction": {"north", "south", "east", "west"},
                    "block_face": {"down", "up", "north", "south", "west", "east"},
                    "vertical_half": {"bottom", "top"},
                    "corner": {"none", "inner_left", "inner_right", "outer_left", "outer_right"}
                }.get(name)
                if trait_values:
                    allowed.setdefault(name, trait_values)
                elif name == "cardinal_connections":
                    for direction in ("north", "south", "east", "west"):
                        allowed.setdefault("connection_" + direction, {"true", "false"})
                elif name == "corner_and_cardinal_direction":
                    allowed.setdefault("cardinal_direction", {"north", "south", "east", "west"})
                    allowed.setdefault("corner", {"none", "inner_left", "inner_right", "outer_left", "outer_right"})
        components = root.get("components", {})
        liquid = components.get("minecraft:liquid_detection", {})
        rules = liquid.get("detection_rules", []) if isinstance(liquid, dict) else []
        if any(isinstance(rule, dict) and rule.get("can_contain_liquid") and rule.get("liquid_type", "water") == "water" for rule in rules):
            allowed.setdefault("waterlogged", {"true", "false"})
        result[normalized] = allowed
    return result


def structure_relative_id(path):
    relative = path.relative_to(SOURCE_ROOT)
    if not relative.parts:
        return None
    namespace = relative.parts[0]
    if namespace != "sf_biomes":
        return None
    name = relative.as_posix().split("/", 1)[1].removesuffix(".mcstructure")
    if not VALID_ID.fullmatch(name):
        return None
    return "nbport:" + name


def normalize_palette_entry(entry, state_allowlist, report):
    original_name = unwrap(entry, "name", "")
    block_id = source_block_id(original_name)
    if not block_id:
        report["invalid_block_ids"] += 1
        return None
    source_states = unwrap(entry, "states", {})
    properties = {}
    if isinstance(source_states, dict):
        for raw_key, raw_value in source_states.items():
            name = raw_key.split(":")[-1]
            if name == "persistent_bit" and "distance" in state_allowlist.get(block_id, {}) and "persistent" in state_allowlist.get(block_id, {}):
                name = "persistent"
            value = scalar_to_property(raw_value)
            if value is None:
                report["unsupported_state_values"] += 1
                continue
            allowed = state_allowlist.get(block_id)
            if allowed is not None and name in allowed and value not in allowed[name]:
                report["invalid_state_values"] += 1
                continue
            if allowed is not None and name not in allowed:
                report["unknown_state_properties"] += 1
                report[f"unknown_state_property::{block_id}::{name}"] += 1
                continue
            properties[name] = value
    return {"Name": block_id, "Properties": properties}


def read_index_layers(structure):
    raw_layers = unwrap(structure, "block_indices", [])
    layers = []
    for layer in list_values(NbtTag(9, (0, raw_layers)) if isinstance(raw_layers, list) else structure.get("block_indices")):
        if isinstance(layer, NbtTag):
            if layer.type == 9:
                layers.append([int(tag.value) for tag in layer.value[1]])
            elif layer.type == 11:
                layers.append([int(value) for value in layer.value])
            else:
                layers.append([])
        else:
            layers.append([])
    if not layers and isinstance(raw_layers, list):
        for layer in raw_layers:
            if isinstance(layer, NbtTag) and layer.type == 9:
                layers.append([int(tag.value) for tag in layer.value[1]])
    return layers


def block_entity_for_index(position_data, index):
    if not isinstance(position_data, dict):
        return None
    entry = position_data.get(str(index))
    if not isinstance(entry, NbtTag) or entry.type != 10:
        return None
    data = unwrap(entry.value, "block_entity_data")
    return data if isinstance(data, NbtTag) and data.type == 10 else None


def convert_structure(path, state_allowlist, report):
    root = read_bedrock_structure(path)
    size_values = [int(tag.value) for tag in list_values(root.get("size"))]
    if len(size_values) != 3:
        raise ValueError(f"Invalid structure size: {size_values}")
    sx, sy, sz = size_values
    volume = sx * sy * sz
    if min(sx, sy, sz) <= 0 or volume > MAX_STRUCTURE_BLOCKS:
        raise ValueError(f"Invalid structure dimensions {size_values} (volume {volume})")

    structure = unwrap(root, "structure", {})
    if not isinstance(structure, dict):
        raise ValueError("Structure data is not a compound")
    palette_root = unwrap(structure, "palette", {})
    if not isinstance(palette_root, dict):
        raise ValueError("Structure has no palette compound")
    palette_compound = unwrap(palette_root, "default")
    if not isinstance(palette_compound, dict):
        palette_compound = next((tag.value for tag in palette_root.values() if isinstance(tag, NbtTag) and tag.type == 10), None)
    if not isinstance(palette_compound, dict):
        raise ValueError("Structure has no default palette")
    raw_palette = list_values(palette_compound.get("block_palette"))
    if not raw_palette:
        raise ValueError("Structure block palette is empty")

    local_report = Counter()
    palette = []
    palette_lookup = {}
    normalized_raw_palette = {}
    for raw_index, raw_entry in enumerate(raw_palette):
        if raw_entry.type != 10:
            continue
        entry = normalize_palette_entry(raw_entry.value, state_allowlist, local_report)
        if entry is None:
            continue
        key = (entry["Name"], tuple(sorted(entry["Properties"].items())))
        if key not in palette_lookup:
            palette_lookup[key] = len(palette)
            palette.append(entry)
        normalized_raw_palette[raw_index] = entry
    if not palette:
        raise ValueError("No usable block palette entries")

    index_layers = read_index_layers(structure)
    if not index_layers:
        raise ValueError("Structure has no block index layer")
    if len(index_layers[0]) != volume:
        raise ValueError(f"Primary layer has {len(index_layers[0])} entries, expected {volume}")
    if len(index_layers) > 1 and len(index_layers[1]) != volume:
        raise ValueError(f"Secondary layer has {len(index_layers[1])} entries, expected {volume}")

    remapped = {}
    for raw_index, entry in normalized_raw_palette.items():
        key = (entry["Name"], tuple(sorted(entry["Properties"].items())))
        remapped[raw_index] = palette_lookup[key]

    def index_to_pos(index):
        x = index // (sy * sz)
        remainder = index % (sy * sz)
        y = remainder // sz
        z = remainder % sz
        return [x, y, z]

    raw_blocks = {}
    for index, palette_index in enumerate(index_layers[0]):
        if palette_index < 0:
            continue
        if palette_index not in remapped:
            local_report["unmapped_primary_blocks"] += 1
            continue
        raw_blocks[index] = remapped[palette_index]

    if len(index_layers) > 1:
        for index, palette_index in enumerate(index_layers[1]):
            if palette_index < 0:
                continue
            if palette_index not in remapped:
                local_report["unmapped_secondary_blocks"] += 1
                continue
            secondary_state_index = remapped[palette_index]
            if index not in raw_blocks:
                raw_blocks[index] = secondary_state_index
                continue
            primary_index = raw_blocks[index]
            primary = palette[primary_index]
            secondary = palette[secondary_state_index]
            local_report[f"secondary_layer_pair::{primary['Name']}::{secondary['Name']}"] += 1
            if secondary["Name"] == "minecraft:water":
                if primary["Name"] in {"minecraft:seagrass", "minecraft:kelp"}:
                    local_report["implicit_water_layers"] += 1
                    continue

                properties = dict(primary["Properties"])
                source_properties = state_allowlist.get(primary["Name"], set())
                java_waterloggable = {
                    "minecraft:amethyst_cluster",
                    "minecraft:large_amethyst_bud",
                    "minecraft:medium_amethyst_bud",
                    "minecraft:small_amethyst_bud",
                    "minecraft:mossy_cobblestone_stairs"
                }
                if "waterlogged" in source_properties or primary["Name"] in java_waterloggable:
                    properties["waterlogged"] = "true"
                    key = (primary["Name"], tuple(sorted(properties.items())))
                    if key not in palette_lookup:
                        palette_lookup[key] = len(palette)
                        palette.append({"Name": primary["Name"], "Properties": properties})
                    raw_blocks[index] = palette_lookup[key]
                    local_report["waterlogged_blocks_merged"] += 1
                else:
                    local_report["unrepresentable_secondary_layers"] += 1
            else:
                local_report["unrepresentable_secondary_layers"] += 1

    blocks = []
    position_data = unwrap(palette_compound, "block_position_data", {})
    for index, state_index in sorted(raw_blocks.items()):
        position = index_to_pos(index)
        block = {"pos": position, "state": state_index}
        block_entity = block_entity_for_index(position_data, index)
        if block_entity is not None:
            local_report["block_entity_payloads"] += 1
            # Bedrock block-entity payloads are not Java block-entity NBT.
            # They are deliberately not attached to prevent invalid Java template data.
        blocks.append(block)

    entities = []
    raw_entities = list_values(structure.get("entities"))
    world_origin = [int(tag.value) for tag in list_values(root.get("structure_world_origin"))]
    if len(world_origin) != 3:
        world_origin = [0, 0, 0]

    def encode_payload(tag):
        if tag.type == 9:
            element_type, values = tag.value
            return (element_type, [encode_payload(value) for value in values])
        if tag.type == 10:
            return compound_tag([
                (name, child.type, encode_payload(child))
                for name, child in tag.value.items()
            ])
        return tag.value

    for raw_entity in raw_entities:
        if raw_entity.type != 10:
            continue
        entity = raw_entity.value
        identifier = unwrap(entity, "identifier")
        source_pos_values = list_values(entity.get("Pos"))
        if not isinstance(identifier, str) or len(source_pos_values) < 3:
            local_report["unsupported_entities"] += 1
            continue
        entity_id = source_block_id(identifier)
        if not entity_id:
            local_report["unsupported_entities"] += 1
            continue
        relative = [float(source_pos_values[i].value) - world_origin[i] for i in range(3)]
        block_pos = [int(value // 1) for value in relative]
        copied_fields = []
        for key, tag in entity.items():
            if key in {"UniqueID", "identifier", "Pos"}:
                continue
            copied_fields.append((key, tag.type, encode_payload(tag)))
        copied_fields.extend([
            ("id", 8, entity_id),
            ("Pos", 9, (6, relative))
        ])
        entities.append(compound_tag([
            ("pos", 9, list_tag(6, relative)),
            ("blockPos", 9, list_tag(3, block_pos)),
            ("nbt", 10, compound_tag(copied_fields))
        ]))
        local_report["converted_entities"] += 1

    report.update(local_report)
    report["source_blocks"] += volume
    report["placed_blocks"] += len(blocks)
    report["total_palette_entries"] += len(palette)
    return size_values, palette, blocks, entities


def main():
    if not SOURCE_ROOT.exists():
        raise SystemExit(f"Missing Bedrock structure source directory: {SOURCE_ROOT}")

    state_allowlist = load_source_block_states()
    report = Counter()
    converted_ids = set()
    failures = []
    destination_ids = {}

    for path in sorted(SOURCE_ROOT.rglob("*.mcstructure")):
        structure_id = structure_relative_id(path)
        if not structure_id:
            failures.append({"source": path.relative_to(BP).as_posix(), "reason": "unsupported structure namespace or path"})
            continue
        relative_name = structure_id.split(":", 1)[1]
        output = OUTPUT_ROOT / (relative_name + ".nbt")
        try:
            size, palette, blocks, entities = convert_structure(path, state_allowlist, report)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(java_structure_bytes(size, palette, blocks, entities))
            report["converted_structures"] += 1
            converted_ids.add(structure_id)
            destination_ids.setdefault(structure_id, []).append(path.relative_to(SOURCE_ROOT).as_posix())
            report["output_bytes"] += output.stat().st_size
        except Exception as error:
            failures.append({"source": path.relative_to(BP).as_posix(), "reason": str(error)})

    references = []
    missing_references = []
    for path in sorted(FEATURE_ROOT.rglob("*.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        source = document.get("minecraft:structure_template_feature")
        if not isinstance(source, dict):
            continue
        structure_name = source.get("structure_name")
        normalized = source_block_id(structure_name)
        if normalized:
            references.append(normalized)
            if normalized not in converted_ids:
                missing_references.append({
                    "feature": path.relative_to(BP).as_posix(),
                    "structure_name": normalized
                })
        else:
            missing_references.append({
                "feature": path.relative_to(BP).as_posix(),
                "structure_name": structure_name
            })

    collisions = {key: values for key, values in destination_ids.items() if len(values) > 1}
    report_document = {
        "source_structure_files": len(list(SOURCE_ROOT.rglob("*.mcstructure"))),
        "converted_structures": int(report.get("converted_structures", 0)),
        "failed_structures": len(failures),
        "source_structure_template_features": len(references),
        "unique_structure_references": len(set(references)),
        "missing_structure_references": missing_references,
        "duplicate_structure_ids": collisions,
        "source_block_volume": int(report.get("source_blocks", 0)),
        "converted_block_count": int(report.get("placed_blocks", 0)),
        "total_palette_entries": int(report.get("total_palette_entries", 0)),
        "converted_structure_entities": int(report.get("converted_entities", 0)),
        "unsupported_structure_entities": int(report.get("unsupported_entities", 0)),
        "unrepresentable_secondary_layers": int(report.get("unrepresentable_secondary_layers", 0)),
        "waterlogged_blocks_merged": int(report.get("waterlogged_blocks_merged", 0)),
        "implicit_water_layers": int(report.get("implicit_water_layers", 0)),
        "bedrock_block_entity_payloads_not_converted": int(report.get("block_entity_payloads", 0)),
        "invalid_source_block_ids": int(report.get("invalid_block_ids", 0)),
        "unknown_source_state_properties": int(report.get("unknown_state_properties", 0)),
        "unknown_source_state_property_examples": [
            {
                "block": key.split("::", 2)[1],
                "property": key.split("::", 2)[2],
                "occurrences": count
            }
            for key, count in sorted(
                ((key, value) for key, value in report.items() if key.startswith("unknown_state_property::")),
                key=lambda item: (-item[1], item[0])
            )[:50]
        ],
        "secondary_layer_pair_examples": [
            {
                "primary": key.split("::", 2)[1],
                "secondary": key.split("::", 2)[2],
                "occurrences": count
            }
            for key, count in sorted(
                ((key, value) for key, value in report.items() if key.startswith("secondary_layer_pair::")),
                key=lambda item: (-item[1], item[0])
            )[:50]
        ],
        "invalid_source_state_values": int(report.get("invalid_state_values", 0)),
        "unsupported_state_values": int(report.get("unsupported_state_values", 0)),
        "unmapped_primary_blocks": int(report.get("unmapped_primary_blocks", 0)),
        "unmapped_secondary_blocks": int(report.get("unmapped_secondary_blocks", 0)),
        "output_bytes": int(report.get("output_bytes", 0)),
        "failures": failures,
        "limitations": [
            "Bedrock block-entity payloads are inventoried but not copied because their NBT schemas are not Java block-entity schemas.",
            "Co-located secondary-layer blocks are merged when they represent waterlogging; other unsupported overlaps are reported.",
            "Structure feature constraints, adjustment radius, rotation and ground-level placement are handled by the runtime Forge feature."
        ]
    }
    REPORT_ROOT.mkdir(parents=True, exist_ok=True)
    (REPORT_ROOT / "nbport_structure_conversion_report.json").write_text(
        json.dumps(report_document, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )
    print(
        f"Converted {report_document['converted_structures']} / {report_document['source_structure_files']} Bedrock structures; "
        f"{report_document['converted_block_count']} placed blocks; "
        f"{report_document['failed_structures']} conversion failures; "
        f"{len(missing_references)} unresolved feature references."
    )
    if failures or missing_references or collisions:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
