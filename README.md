# Naturalist Biomes: Forge 1.20.1 port

Target: Minecraft Java 1.20.1, Forge 47.4.28, Java 17, TerraBlender 3.0.0.167.

Bedrock BP/RP sources remain in `nb_extracted/` as a reference archive. The Java port converts source definitions and reuses original PNG/OGG assets. Bedrock formats are not copied as if Java understood them natively.

Bedrock `.mcstructure` assets and structure-only placements are excluded by request. All ordinary biome vegetation and natural world decoration remain in scope.

## Build
```powershell
python tools/generate_port.py
python tools/generate_biomes.py
python tools/generate_assets.py
python tools/generate_recipes.py
python tools/generate_loot.py
python tools/generate_structures.py
python tools/generate_features.py
python tools/generate_tags.py
python tools/generate_entities.py
python tools/audit_bedrock_script.py
python tools/validate_port.py
gradle build --no-daemon
```

See [PORT_STATUS.md](PORT_STATUS.md) for the source inventory, converted systems and remaining parity work. Conversion reports are generated under `build/generated/resources/port`.
