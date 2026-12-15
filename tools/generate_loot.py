import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted/Naturalist Biomes Add-On BP"
OUT = ROOT / "build/generated/resources/port/data/nbport/loot_tables"


def read(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def item_id(value):
    if not isinstance(value, str) or not value:
        return None
    if ":" not in value:
        return value
    ns, path = value.split(":", 1)
    return "nbport:" + path if ns == "sf_biomes" else value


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
        return {"function":"minecraft:set_count","count":number_provider(value.get("count",1))}
    if kind == "looting_enchant":
        return {"function":"minecraft:enchanted_count_increase","amount":number_provider(value.get("count",1)),"limit":0}
    if kind == "furnace_smelt":
        return {"function":"minecraft:furnace_smelt"}
    return None


def entry(value):
    if not isinstance(value, dict):
        return None
    kind = value.get("type","item")
    if kind == "item":
        name = item_id(value.get("name"))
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


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    converted, skipped = 0, []
    for path in sorted((BP / "loot_tables").rglob("*.json")):
        try:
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
            # Keep the table namespace, but move the source's blocks/entities folders to Java conventions.
            rel = path.relative_to(BP / "loot_tables").as_posix()
            rel = rel.removesuffix(".loot.json").removesuffix(".json")
            if "/blocks/" in rel:
                rel = "blocks/" + rel.rsplit("/blocks/",1)[1]
                table_type = "minecraft:block"
            elif "/entities/" in rel:
                rel = "entities/" + rel.rsplit("/entities/",1)[1]
                table_type = "minecraft:entity"
            elif rel.startswith("blocks/"):
                table_type = "minecraft:block"
            elif rel.startswith("entities/"):
                table_type = "minecraft:entity"
            else:
                table_type = "minecraft:generic"
            out_path = OUT / (rel + ".json")
            out_path.parent.mkdir(parents=True,exist_ok=True)
            out_path.write_text(json.dumps({"type":table_type,"pools":pools},indent=2)+"\n",encoding="utf-8")
            converted += 1
        except Exception as error:
            skipped.append({"source":path.relative_to(BP).as_posix(),"reason":str(error)})
    report = {"converted":converted,"skipped_count":len(skipped),"skipped":skipped}
    report_path = ROOT / "build/generated/resources/port/nbport_loot_conversion_report.json"
    report_path.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(f"Loot tables converted: {converted}; manual translation required: {len(skipped)}")


if __name__ == "__main__":
    main()
