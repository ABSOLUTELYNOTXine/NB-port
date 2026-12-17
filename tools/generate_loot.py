import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted/Naturalist Biomes Add-On BP"
OUT = ROOT / "build/generated/resources/port/data/nbport/loot_tables"
JAVA_ITEM_ALIASES = {
    "minecraft:muttonRaw": "minecraft:mutton"
}
BEDROCK_WOOL_COLORS = (
    "white",
    "orange",
    "magenta",
    "light_blue",
    "yellow",
    "lime",
    "pink",
    "gray",
    "light_gray",
    "cyan",
    "purple",
    "blue",
    "brown",
    "green",
    "red",
    "black"
)


def read(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def item_id(value):
    if not isinstance(value, str) or not value:
        return None
    if ":" not in value:
        return value
    ns, path = value.split(":", 1)
    normalized = "nbport:" + path if ns == "sf_biomes" else value
    return JAVA_ITEM_ALIASES.get(normalized, normalized)


def number_provider(value):
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, dict) and "min" in value and "max" in value:
        return {"type":"minecraft:uniform","min":value["min"],"max":value["max"]}
    return 1


def condition(value):
    if not isinstance(value, dict):
        return None
    kind = value.get("condition")
    if kind == "random_chance":
        return {"condition":"minecraft:random_chance","chance":value.get("chance",0)}
    if kind == "killed_by_player":
        return {"condition":"minecraft:killed_by_player"}
    if kind == "entity_properties" and value.get("entity") == "this":
        properties = value.get("properties", {})
        if "on_fire" in properties:
            return {"condition":"minecraft:entity_properties","entity":"this","predicate":{"flags":{"is_on_fire":bool(properties["on_fire"])}}}
    return None


def function(value):
    if not isinstance(value, dict):
        return None
    kind = value.get("function")
    if kind == "set_count":
        result = {"function":"minecraft:set_count","count":number_provider(value.get("count",1))}
    elif kind == "looting_enchant":
        result = {
            "function":"minecraft:looting_enchant",
            "count":number_provider(value.get("count",1)),
            "limit":value.get("limit",0)
        }
    elif kind == "furnace_smelt":
        result = {"function":"minecraft:furnace_smelt"}
    else:
        return None

    conditions = [c for c in (condition(x) for x in value.get("conditions",[])) if c]
    if conditions:
        result["conditions"] = conditions
    return result


def entry(value):
    if not isinstance(value, dict):
        return None
    kind = value.get("type","item")
    if kind == "item":
        source_name = value.get("name")
        name = item_id(source_name)
        if source_name == "minecraft:wool":
            metadata = next(
                (
                    component.get("data")
                    for component in value.get("functions", [])
                    if isinstance(component, dict) and component.get("function") == "set_data"
                ),
                0
            )
            if isinstance(metadata, bool) or not isinstance(metadata, int) or not 0 <= metadata < len(BEDROCK_WOOL_COLORS):
                raise ValueError("Unsupported legacy Bedrock wool data value: " + repr(metadata))
            name = "minecraft:" + BEDROCK_WOOL_COLORS[metadata] + "_wool"
        if not name:
            return None
        result = {"type":"minecraft:item","name":name}
        if "weight" in value:
            result["weight"] = value["weight"]
        if "quality" in value:
            result["quality"] = value["quality"]
        functions = [f for f in (function(x) for x in value.get("functions",[])) if f]
        conditions = [c for c in (condition(x) for x in value.get("conditions",[])) if c]
        if functions:
            result["functions"] = functions
        if conditions:
            result["conditions"] = conditions
        return result
    if kind == "empty":
        return {"type":"minecraft:empty","weight":value.get("weight",1)}
    return None


def collect_referenced_tables():
    referenced = set()
    for folder, pattern in (("blocks", "*.block.json"), ("entities", "*.behavior.json")):
        for definition_path in sorted((BP / folder).rglob(pattern)):
            try:
                if folder == "blocks":
                    components = read(definition_path).get("minecraft:block", {}).get("components", {})
                    loot_reference = components.get("minecraft:loot")
                    if isinstance(loot_reference, str):
                        referenced.add(loot_reference.removeprefix("loot_tables/"))
                    for permutation in read(definition_path).get("minecraft:block", {}).get("permutations", []):
                        reference = permutation.get("components", {}).get("minecraft:loot")
                        if isinstance(reference, str):
                            referenced.add(reference.removeprefix("loot_tables/"))
                else:
                    entity = read(definition_path).get("minecraft:entity", {})
                    references = []
                    root_loot = entity.get("components", {}).get("minecraft:loot")
                    if isinstance(root_loot, dict):
                        references.append(root_loot.get("table"))
                    for group in entity.get("component_groups", {}).values():
                        loot = group.get("minecraft:loot")
                        if isinstance(loot, dict):
                            references.append(loot.get("table"))
                    for reference in references:
                        if isinstance(reference, str):
                            referenced.add(reference.removeprefix("loot_tables/"))
            except Exception:
                continue
    return referenced


def java_table_path(source_path, is_referenced):
    rel = source_path.relative_to(BP / "loot_tables").as_posix()
    if rel.startswith("sf/biomes/"):
        rel = rel[len("sf/biomes/"):]
    rel = rel.removesuffix(".loot.json").removesuffix(".json")
    return rel + ".json"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    referenced = collect_referenced_tables()
    converted, skipped, written = 0, [], {}
    source_paths = sorted((BP / "loot_tables").rglob("*.json"))
    for path in source_paths:
        try:
            source_relative = path.relative_to(BP / "loot_tables").as_posix()
            if source_relative not in referenced:
                skipped.append({
                    "source":path.relative_to(BP).as_posix(),
                    "reason":"unreferenced source table; retained in the original Behavior Pack archive and excluded from the runtime datapack"
                })
                continue

            source = read(path)
            pools = []
            for pool in source.get("pools", []):
                entries = [e for e in (entry(x) for x in pool.get("entries",[])) if e]
                if not entries:
                    continue
                out = {"rolls":number_provider(pool.get("rolls",1)),"entries":entries}
                conditions = [c for c in (condition(x) for x in pool.get("conditions",[])) if c]
                if conditions:
                    out["conditions"] = conditions
                pools.append(out)
            if not pools:
                skipped.append({"source":path.relative_to(BP).as_posix(),"reason":"no supported loot entries"})
                continue
            rel = java_table_path(path, True)
            if rel.startswith("blocks/"):
                table_type = "minecraft:block"
            elif rel.startswith("entities/"):
                table_type = "minecraft:entity"
            else:
                table_type = "minecraft:generic"
            out_path = OUT / rel
            if out_path in written:
                skipped.append({"source":source_relative,"reason":"output path collision with " + written[out_path]})
                continue
            out_path.parent.mkdir(parents=True,exist_ok=True)
            out_path.write_text(json.dumps({"type":table_type,"pools":pools},indent=2)+"\n",encoding="utf-8")
            written[out_path] = source_relative
            converted += 1
        except Exception as error:
            skipped.append({"source":path.relative_to(BP).as_posix(),"reason":str(error)})
    unreferenced_count = sum(
        1 for path in source_paths
        if path.relative_to(BP / "loot_tables").as_posix() not in referenced
    )
    report = {
        "source_tables":len(source_paths),
        "referenced_source_tables":len(referenced),
        "converted_runtime_tables":converted,
        "unreferenced_tables_excluded_from_runtime":unreferenced_count,
        "legacy_tables_preserved_in_source_archive":unreferenced_count,
        "skipped_count":len(skipped),
        "skipped":skipped
    }
    report_path = ROOT / "build/generated/resources/port/nbport_loot_conversion_report.json"
    report_path.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(f"Loot tables converted: {converted}; manual translation required: {len(skipped)}")


if __name__ == "__main__":
    main()
