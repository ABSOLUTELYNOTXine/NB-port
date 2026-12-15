import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "nb_extracted/Naturalist Biomes Add-On BP"
OUT = ROOT / "build/generated/resources/port/data/nbport/recipes"


def read(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def item_id(value):
    if not isinstance(value, str):
        return None
    if ":" not in value:
        return value
    ns, path = value.split(":", 1)
    return "nbport:" + path if ns == "sf_biomes" else value


def ingredient(value):
    if isinstance(value, str):
        return {"item": item_id(value)}
    if isinstance(value, dict):
        if "item" in value:
            return {"item": item_id(value["item"])}
        if "tag" in value:
            return {"tag": value["tag"]}
    if isinstance(value, list):
        converted = [ingredient(v) for v in value]
        return {"items": [v["item"] for v in converted if v and "item" in v]} if converted else None
    return None


def convert(path):
    document = read(path)
    pair = next(((k, v) for k, v in document.items() if k.startswith("minecraft:recipe_") and isinstance(v, dict)), None)
    if not pair:
        return None, "unknown recipe type"
    kind, source = pair
    ident = source.get("description", {}).get("identifier", path.stem)
    namespace, name = ident.split(":", 1) if ":" in ident else ("sf_biomes", ident)
    if namespace != "sf_biomes" or not re.fullmatch(r"[a-z0-9_./-]+", name):
        return None, "unsupported namespace or identifier"
    result_source = source.get("result", {})
    if not isinstance(result_source, dict) or "item" not in result_source:
        return None, "missing result item"
    result = {"item": item_id(result_source["item"])}
    count = int(result_source.get("count", 1))
    if count != 1:
        result["count"] = count
    tags = source.get("tags", [])
    if kind == "minecraft:recipe_shaped":
        pattern = [row for row in source.get("pattern", []) if row]
        key = {symbol: ingredient(value) for symbol, value in source.get("key", {}).items()}
        key = {symbol: value for symbol, value in key.items() if value}
        if not pattern or not key:
            return None, "empty pattern or ingredient map"
        if "stonecutter" in tags:
            used = {c for row in pattern for c in row if c != " "}
            values = {json.dumps(key[c], sort_keys=True) for c in used if c in key}
            if len(values) != 1:
                return None, "unsupported multi-ingredient stonecutter recipe"
            return {"type":"minecraft:stonecutting","ingredient":json.loads(next(iter(values))),"result":result["item"],"count":count}, None
        return {"type":"minecraft:crafting_shaped","pattern":pattern,"key":key,"result":result}, None
    if kind == "minecraft:recipe_shapeless":
        ingredients = [ingredient(v) for v in source.get("ingredients", [])]
        ingredients = [v for v in ingredients if v]
        if not ingredients:
            return None, "empty ingredient list"
        if "stonecutter" in tags:
            if len(ingredients) != 1:
                return None, "unsupported multi-ingredient stonecutter recipe"
            return {"type":"minecraft:stonecutting","ingredient":ingredients[0],"result":result["item"],"count":count}, None
        return {"type":"minecraft:crafting_shapeless","ingredients":ingredients,"result":result}, None
    if kind == "minecraft:recipe_furnace":
        ingredient_value = ingredient(source.get("input", source.get("ingredient")))
        if not ingredient_value:
            return None, "unsupported furnace ingredient"
        return {"type":"minecraft:smelting","ingredient":ingredient_value,"result":result["item"],"experience":source.get("experience",0.1),"cookingtime":source.get("cookingtime",200)}, None
    return None, "unsupported recipe type " + kind


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    converted, skipped = 0, []
    for path in sorted((BP / "recipes").rglob("*.recipe.json")):
        data, reason = convert(path)
        if data is None:
            skipped.append({"source":path.relative_to(BP).as_posix(),"reason":reason})
            continue
        identifier = path.relative_to(BP / "recipes").as_posix().removesuffix(".recipe.json")
        output = OUT / (identifier + ".json")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
        converted += 1
    report = {"converted":converted,"skipped_count":len(skipped),"skipped":skipped}
    report_path = ROOT / "build/generated/resources/port/nbport_recipe_conversion_report.json"
    report_path.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(f"Recipes converted: {converted}; manual translation required: {len(skipped)}")


if __name__ == "__main__":
    main()
