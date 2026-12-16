import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted" / "Naturalist Biomes Add-On BP"
OUT = ROOT / "build" / "generated" / "resources" / "port"
SOURCE_OUT = ROOT / "build" / "generated" / "sources" / "port" / "java" / "dev" / "xine" / "nbport" / "registry"


def read_json(path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def extract_js_value(source, variable):
    marker = "var " + variable + " ="
    start = source.find(marker)
    if start < 0:
        raise ValueError("Missing source JavaScript variable: " + variable)
    start += len(marker)
    while start < len(source) and source[start].isspace():
        start += 1
    if start >= len(source) or source[start] not in "[{":
        raise ValueError("Unexpected JavaScript literal for " + variable)
    opening = source[start]
    closing = "]" if opening == "[" else "}"
    depth = 0
    in_string = False
    escaped = False
    quote = ""
    end = -1
    for index in range(start, len(source)):
        char = source[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                in_string = False
            continue
        if char in "\"'":
            in_string = True
            quote = char
            continue
        if char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                end = index + 1
                break
    if end < 0:
        raise ValueError("Unterminated JavaScript literal for " + variable)
    literal = source[start:end]
    literal = re.sub(r'([{,]\s*)([A-Za-z_$][A-Za-z0-9_$]*)(\s*:)', r'\1"\2"\3', literal)
    literal = re.sub(r",\s*([}\]])", r"\1", literal)
    try:
        return json.loads(literal)
    except json.JSONDecodeError as error:
        raise ValueError(f"Cannot parse {variable} source data: {error}") from error


def java_string(value):
    return json.dumps(str(value), ensure_ascii=False)


def java_set(values):
    return "Set.of(" + ", ".join(java_string(value) for value in values) + ")"


def java_map_of_sets(mapping):
    if not mapping:
        return "Map.of()"
    entries = []
    for key, value in sorted(mapping.items()):
        entries.append("Map.entry(" + java_string(key) + ", " + java_set(value) + ")")
    return "Map.ofEntries(" + ", ".join(entries) + ")"


def normalize_id(value):
    if not isinstance(value, str):
        return ""
    namespace, separator, path = value.partition(":")
    if not separator:
        return value
    return ("nbport:" if namespace == "sf_biomes" else namespace + ":") + path


def main():
    entity_report = read_json(OUT / "data/nbport/nbport_entity_conversion_report.json")
    converted = set(entity_report.get("entity_ids", []))
    source = (BP / "scripts" / "main.js").read_text(encoding="utf-8-sig")
    templates = extract_js_value(source, "BIOMES_MOB_TEMPLATES")
    mob_config = extract_js_value(source, "SPAWNER_MOBS")
    global_config = extract_js_value(source, "SPAWNER_GLOBAL")
    placement_config = extract_js_value(source, "SPAWNER_PLACEMENT")
    environments = extract_js_value(source, "SPAWNER_ENVIRONMENTS")
    categories = extract_js_value(source, "SPAWNER_CATEGORIES")

    rules = []
    for template in templates:
        entity_id = template.get("entityId", "").split(":")[-1]
        if entity_id not in converted:
            continue
        config = mob_config.get(entity_id, {})
        if config.get("enabled") is False:
            continue
        rules.append({
            "id": entity_id,
            "category": template.get("category", "plains_land"),
            "weight": int(config.get("weight", template.get("weight", 1))),
            "density": int(template.get("density", 1)),
            "min_radius": int(template.get("minRadius", 24)),
            "max_radius": int(template.get("maxRadius", 48)),
            "min_light": int(template.get("minLight", 0)),
            "max_light": int(template.get("maxLight", 15)),
            "min_y": int(template.get("minY", -64)),
            "max_y": int(template.get("maxY", 320)),
            "allowed_blocks": [normalize_id(value) for value in template.get("allowedBlockIds", [])],
            "allowed_biomes": [normalize_id(value) for value in template.get("allowedBiomes", [])],
            "herd_min": int(template.get("herdMin", 1)),
            "herd_max": int(template.get("herdMax", 1)),
            "aquatic": bool(template.get("aquatic", False)),
            "placement": template.get("placement", "surface")
        })

    mob_blacklists = {
        name: [normalize_id(value) for value in config.get("blockBlacklist", [])]
        for name, config in mob_config.items()
        if config.get("blockBlacklist")
    }
    mob_allowlists = {
        name: [normalize_id(value) for value in config.get("blockAllowlist", [])]
        for name, config in mob_config.items()
        if config.get("blockAllowlist")
    }
    report = {
        "mob_blacklists": mob_blacklists,
        "mob_allowlists": mob_allowlists,
        "source_template_count": len(templates),
        "converted_spawn_rules": len(rules),
        "managed_entity_ids": [rule["id"] for rule in rules],
        "global": global_config,
        "placement": placement_config,
        "environments": environments,
        "categories": categories,
        "rules": rules
    }
    report_path = OUT / "nbport_spawn_conversion_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    lines = [
        "package dev.xine.nbport.registry;",
        "",
        "import java.util.List;",
        "import java.util.Map;",
        "import java.util.Set;",
        "",
        "public final class GeneratedNaturalistSpawns {",
        "    public record Rule(String id, String category, int weight, int density, int minRadius, int maxRadius, int minLight, int maxLight, int minY, int maxY, List<String> allowedBlocks, List<String> allowedBiomes, int herdMin, int herdMax, boolean aquatic, String placement) {}",
        "    public static final boolean ENABLED = " + ("true" if global_config.get("enabled", True) else "false") + ";",
        "    public static final int INTERVAL_TICKS = " + str(int(global_config.get("intervalTicks", 80))) + ";",
        "    public static final int VICINITY_CAP = " + str(int(global_config.get("vicinityCap", 70))) + ";",
        "    public static final boolean ENFORCE_HEIGHT_FILTER = " + str(bool(placement_config.get("enforceHeightFilter", True))).lower() + ";",
        "    public static final boolean ENFORCE_BRIGHTNESS_FILTER = " + str(bool(placement_config.get("enforceBrightnessFilter", True))).lower() + ";",
        "    public static final boolean ENFORCE_PLACEMENT_RULE = " + str(bool(placement_config.get("enforcePlacementRule", True))).lower() + ";",
        "    public static final boolean ENFORCE_BLOCK_BLACKLIST = " + str(bool(placement_config.get("enforceBlockBlacklist", True))).lower() + ";",
        "    public static final String LIGHT_DETECTION_MODE = " + json.dumps(str(placement_config.get("lightDetectionMode", "probe"))) + ";",
        "    public static final List<Rule> RULES = List.of("
    ]
    for index, rule in enumerate(rules):
        values = [
            java_string(rule["id"]),
            java_string(rule["category"]),
            str(rule["weight"]),
            str(rule["density"]),
            str(rule["min_radius"]),
            str(rule["max_radius"]),
            str(rule["min_light"]),
            str(rule["max_light"]),
            str(rule["min_y"]),
            str(rule["max_y"]),
            "List.of(" + ", ".join(java_string(v) for v in rule["allowed_blocks"]) + ")",
            "List.of(" + ", ".join(java_string(v) for v in rule["allowed_biomes"]) + ")",
            str(rule["herd_min"]),
            str(rule["herd_max"]),
            str(rule["aquatic"]).lower(),
            java_string(rule["placement"])
        ]
        suffix = "," if index + 1 < len(rules) else ""
        lines.append("        new Rule(" + ", ".join(values) + ")" + suffix)
    lines += [
        "    );",
        "    public static final Map<String, Set<String>> MOB_BLACKLIST = " + java_map_of_sets({name: values for name, values in mob_blacklists.items()}) + ";",
        "    public static final Map<String, Set<String>> MOB_ALLOWLIST = " + java_map_of_sets({name: values for name, values in mob_allowlists.items()}) + ";",
        "    public static final Map<String, Set<String>> ENVIRONMENT_BLACKLIST = " + java_map_of_sets({
            name: data.get("blockBlacklist", []) for name, data in environments.items()
        }) + ";",
        "    public static final Map<String, Set<String>> CATEGORY_BLACKLIST = " + java_map_of_sets({
            name: data.get("blockBlacklist", []) for name, data in categories.items()
        }) + ";",
        "    public static final Map<String, Set<String>> CATEGORY_ALLOWLIST = " + java_map_of_sets({
            name: data.get("blockAllowlist", []) for name, data in categories.items()
        }) + ";",
        "    private GeneratedNaturalistSpawns() {}",
        "}"
    ]
    SOURCE_OUT.mkdir(parents=True, exist_ok=True)
    (SOURCE_OUT / "GeneratedNaturalistSpawns.java").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated {len(rules)} source-backed Naturalist spawn rules from {len(templates)} templates.")


if __name__ == "__main__":
    main()
