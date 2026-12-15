import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted/Naturalist Biomes Add-On BP"
OUT = ROOT / "build/generated/resources/port/data"
NAMESPACE = "nbport"

KNOWN_BLOCK_TAGS = {
    "minecraft:is_pickaxe_item_destructible": "minecraft:mineable/pickaxe",
    "minecraft:is_axe_item_destructible": "minecraft:mineable/axe",
    "minecraft:is_shovel_item_destructible": "minecraft:mineable/shovel",
    "minecraft:is_hoe_item_destructible": "minecraft:mineable/hoe",
    "minecraft:log": "minecraft:logs",
    "minecraft:logs": "minecraft:logs",
    "minecraft:leaves": "minecraft:leaves"
}


def read(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def parse_tag(key):
    if not isinstance(key, str) or not key.startswith("tag:"):
        return None
    value = key[4:]
    if ":" in value:
        namespace, path = value.split(":", 1)
    else:
        namespace, path = NAMESPACE, value
    if namespace == "sf_biomes":
        namespace = NAMESPACE
    if not namespace or not path:
        return None
    return namespace, path


def main():
    block_tags = defaultdict(set)
    item_tags = defaultdict(set)
    unsupported = []
    scanned = 0
    for path in sorted((BP / "blocks").rglob("*.block.json")):
        scanned += 1
        try:
            document = read(path).get("minecraft:block", {})
        except Exception as error:
            unsupported.append({"source":path.relative_to(BP).as_posix(),"reason":"invalid JSON: "+str(error)})
            continue
        identifier = document.get("description", {}).get("identifier", "")
        if not isinstance(identifier, str) or ":" not in identifier:
            continue
        namespace, block_name = identifier.split(":", 1)
        if namespace != "sf_biomes":
            continue
        block_id = "nbport:" + block_name
        components = document.get("components", {})
        for key in components:
            parsed = parse_tag(key)
            if not parsed:
                continue
            tag_namespace, tag_path = parsed
            mapped = KNOWN_BLOCK_TAGS.get(f"{tag_namespace}:{tag_path}")
            if mapped:
                target_namespace, target_path = mapped.split(":", 1)
            else:
                target_namespace, target_path = tag_namespace, tag_path
            block_tags[(target_namespace,target_path)].add(block_id)
        for permutation in document.get("permutations", []):
            for key in permutation.get("components", {}):
                parsed = parse_tag(key)
                if parsed:
                    unsupported.append({
                        "source":path.relative_to(BP).as_posix(),
                        "reason":"state-dependent tag not emitted unconditionally: "+key
                    })
    written = 0
    for (namespace, tag_path), values in sorted(block_tags.items()):
        output = OUT / namespace / "tags" / "blocks" / (tag_path + ".json")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({
            "replace":False,
            "values":sorted(values)
        },indent=2)+"\n",encoding="utf-8")
        written += 1
    report = {
        "source_block_definitions_scanned":scanned,
        "generated_block_tags":written,
        "tag_memberships":sum(len(values) for values in block_tags.values()),
        "external_and_custom_namespaces_preserved":sorted({namespace for namespace,_ in block_tags if namespace not in ("minecraft",NAMESPACE)}),
        "state_dependent_tags_skipped":unsupported
    }
    report_path = ROOT / "build/generated/resources/port/nbport_tag_conversion_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(f"Generated {written} block tags with {report['tag_memberships']} memberships.")


if __name__ == "__main__":
    main()
