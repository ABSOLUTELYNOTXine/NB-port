import json
import re
import sys
from pathlib import Path


def normalize_value(value):
    if isinstance(value, dict):
        return {key: normalize_value(child) for key, child in value.items()}
    if isinstance(value, list):
        return [normalize_value(child) for child in value]
    if not isinstance(value, str):
        return value
    expression = value.replace("Math.", "math.")
    expression = re.sub(r"\bq\.", "query.", expression)
    expression = expression.replace("variable.walk_phase", "(query.anim_time * 1.2)")
    expression = expression.replace("v.swim_intensity", "1.0")
    expression = expression.replace("v.smooth_speed", "4.0")
    return expression


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: normalize_turtle_animation.py INPUT OUTPUT")
    source = Path(sys.argv[1])
    destination = Path(sys.argv[2])
    document = json.loads(source.read_text(encoding="utf-8-sig"))
    animations = document.get("animations", {})
    animations.pop("animation.sf_biomes.leatherback_sea_turtle.tilt", None)
    document["animations"] = normalize_value(animations)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
