# Naturalist Biomes: Forge 1.20.1 port

Target: Minecraft 1.20.1, Forge 47.4.28, Java 17. TerraBlender 3.0.1.11 is required for compatible Overworld biome insertion.

The Bedrock source packs are retained under `nb_extracted/` as reference data. The Java mod is generated from source definitions; Bedrock JSON is not copied into Java resource locations as though the formats were interchangeable.

## Port scope

Included in the Java port:
- all 26 source biomes and their climate identity;
- custom blocks and their block items;
- standalone items;
- biome terrain, decoration and feature placement;
- custom entities, spawn behavior, loot and interactions;
- textures, models, sounds, particles, animations and other resource-pack content;
- recipes and loot tables.

Explicitly excluded:
- Bedrock `.mcstructure` files;
- Bedrock structure-template placements, structure sets, template pools and structure-only placements.

The structure exclusion does not mean that ordinary trees, ground cover, rocks, flowers or other non-structure biome features are excluded.

## Current implementation state

The branch contains:
- Forge 1.20.1 project configuration and Java 17 build setup;
- a Windows Server 2022 GitHub Actions build workflow;
- a source-driven generator for block and item registrations;
- a biome generator that emits Java biome data, TerraBlender climate mappings and top/mid surface rules.

The generators are an initial conversion layer. They have not yet been validated by a completed Forge build, and the current biome data does not yet include the source vegetation/feature placements or entity spawn tables. The content inventory and remaining work are tracked in [PORT_STATUS.md](PORT_STATUS.md).

## Build

Requirements: Java 17, Python 3.12, Gradle 8.8 and TerraBlender 3.0.1.11 at runtime.

```powershell
python tools/generate_port.py
python tools/generate_biomes.py
gradle build --no-daemon
```

The GitHub Actions build uses Windows Server 2022.
