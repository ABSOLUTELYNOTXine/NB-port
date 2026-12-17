# Dodo Bird Port

A standalone Forge 1.20.1 port of the Naturalist Biomes Dodo Bird.

Only the Dodo Bird is included: Forge entity registration, source-driven basic AI, adult and baby geometry, textures, GeckoLib animations, sounds, a spawn egg, and a feather loot table. All other mobs, biomes, blocks, world-generation systems, books, tools, and unrelated resources are removed.

## Environment

- Minecraft 1.20.1
- Forge 47.4.28
- Java 17
- GeckoLib 4.8.6

## Build

```powershell
gradle build --no-daemon
```

The build normalizes the original Dodo animation file for GeckoLib before packaging.
