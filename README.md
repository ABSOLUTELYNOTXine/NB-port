# Naturalist Biomes: Forge 1.20.1 port

Target: Minecraft Java 1.20.1, Forge 47.4.28, Java 17, TerraBlender 3.0.0.167.

Bedrock BP/RP sources remain in `nb_extracted/` as a reference archive. The Java port converts source definitions and reuses original PNG/OGG assets. Bedrock formats are not copied as if Java understood them natively.

Bedrock `.mcstructure` assets and their `structure_template_feature` placements are part of the port. The build converts the original little-endian Bedrock NBT into compressed Java structure NBT and routes structure placement through a native Forge world-generation feature. The source BP/RP archive remains available for verification.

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


## Runtime dependency

Install GeckoLib Forge 1.20.1 version 4.8.6 on both the client and server. The Naturalist mob model and animation runtime uses GeckoLib; this mod does not bundle the library.

