# Naturalist Biomes: Forge 1.20.1 port

Target: Minecraft 1.20.1, Forge 47.4.28, Java 17.

The Bedrock source packs are retained under `nb_extracted/` as the reference implementation. The Java mod is built from the source definitions rather than treating Bedrock JSON as Java-compatible data.

## Port scope

Included in the Java port:
- the 26 source biomes and their climate/surface identity;
- custom blocks and block items;
- standalone items and recipes;
- biome vegetation, terrain decoration and feature placement;
- entities, spawn behavior, loot and interactions;
- textures, models, sounds, particles and other resource-pack content.

Explicitly excluded:
- Bedrock `.mcstructure` files and structure-only placements. These remain in the source archive but are not included in the Java mod.

## Current implementation state

The Forge project skeleton, Windows build workflow and source-driven block/item registry generator are in place. The first registry pass maps Bedrock mining resistance, explosion resistance, light emission and collision/render flags into Forge block properties. This is a baseline conversion layer, not a claim that all gameplay behavior or visual models have been ported.

## Build

Requirements: Java 17, Python 3.12 and Gradle 8.8.

```powershell
python tools/generate_port.py
gradle build --no-daemon
```

The build runs on Windows Server 2022 in GitHub Actions.
