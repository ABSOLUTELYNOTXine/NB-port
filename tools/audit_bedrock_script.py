import json, re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "nb_extracted/Naturalist Biomes Add-On BP/scripts/main.js"
OUTPUT = ROOT / "build/generated/resources/port/nbport_script_api_audit.json"


def main():
    source = SOURCE.read_text(encoding="utf-8-sig")
    events = Counter(
        match.group(2)
        for match in re.finditer(r"(?:world|system)\d*\.(?:beforeEvents|afterEvents)\.([A-Za-z0-9_]+)\.subscribe", source)
    )
    # Event subscriptions are captured separately with their event namespace.
    event_details = Counter(
        match.group(1) + "." + match.group(2)
        for match in re.finditer(r"(?:world|system)\d*\.(beforeEvents|afterEvents)\.([A-Za-z0-9_]+)\.subscribe", source)
    )
    function_names = sorted(set(
        match.group(1)
        for match in re.finditer(r"(?:^|[;\n])(?:async\s+)?function\s+([A-Za-z0-9_$]+)", source, re.M)
    ))
    module_imports = sorted(set(match.group(1) for match in re.finditer(r"from\s+['\"]([^'\"]+)['\"]", source)))
    schedulers = {
        "runInterval": len(re.findall(r"\.runInterval\s*\(", source)),
        "runTimeout": len(re.findall(r"\.runTimeout\s*\(", source)),
        "runJob": len(re.findall(r"\.runJob\s*\(", source)),
        "run": len(re.findall(r"\.run\s*\(", source))
    }
    feature_tokens = [
        "rift", "wisteria", "binocular", "guide", "spawner", "woodpecker",
        "dragonfly", "ink", "pancake", "crocodile", "jelly", "salamander",
        "sea_lion", "tumbleweed", "moth", "dodo", "buffalo", "wooly_rhino",
        "geyser", "hot_spring", "leaves", "firefly", "volcano", "fountain"
    ]
    feature_mentions = {
        token: len(re.findall(re.escape(token), source, re.IGNORECASE))
        for token in feature_tokens
    }
    report = {
        "source_file": "nb_extracted/Naturalist Biomes Add-On BP/scripts/main.js",
        "source_bytes_utf8": len(source.encode("utf-8")),
        "line_count": len(source.splitlines()),
        "named_function_count": len(function_names),
        "function_names": function_names,
        "modules": module_imports,
        "event_subscription_count": sum(event_details.values()),
        "event_subscriptions": dict(sorted(event_details.items())),
        "scheduler_calls": schedulers,
        "script_api_port_status": "NOT_PORTED",
        "behavior_groups_detected_by_source_symbols": feature_mentions,
        "required_java_replacements": [
            "world/system event subscribers -> Forge event bus listeners",
            "system.run/runInterval/runTimeout/runJob -> server tick scheduler and managed tick handlers",
            "@minecraft/server-ui forms -> Java screens, menus, commands or interaction flows",
            "dynamic block permutations and custom components -> Java BlockState and block/entity classes",
            "entity state/events and spawn behavior -> Java entity goals, attributes, interactions and lifecycle hooks",
            "player camera/fade/freeze/teleport sequences -> client packets, screens and server-side state handlers",
            "Bedrock custom commands and script-event routing -> Forge commands and typed internal events"
        ],
        "limitation": "This report is an inventory only. It does not claim any Bedrock Script API behavior has been ported."
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Bedrock script inventory: {report['named_function_count']} functions, {report['event_subscription_count']} event subscriptions.")


if __name__ == "__main__":
    main()
