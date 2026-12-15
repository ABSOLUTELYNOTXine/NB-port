# Port status and source inventory

Source: `nb_extracted/Naturalist Biomes Add-On BP` and `nb_extracted/Naturalist Biomes Add-On RP`.

## Behavior pack inventory

| Category | Source files | Port status |
|---|---:|---|
| Biomes | 26 | Initial Java biome data, TerraBlender region and surface rules generated; vegetation/spawns still pending |
| Blocks | 615 | Registration generator added; detailed block-state, model and interaction parity pending |
| Entities | 40 | Not ported |
| Feature rules | 477 | Not ported |
| Features | 2,904 | Not ported; structure-template-only placements are excluded |
| Items | 500 | Registration generator added; active item behaviors pending |
| Loot tables | 587 | Not ported |
| Recipes | 2,236 | Not ported |
| Spawn rules | 7 | Not ported |
| Structure assets | 967 `.mcstructure` files | Excluded by request |
| Structure worldgen data | 115 files | Excluded by request |

## Resource pack inventory

| Category | Source files | Port status |
|---|---:|---|
| Animation controllers | 24 | Not ported |
| Animations | 35 | Not ported |
| Models | 115 | Not ported |
| Particles | 253 | Not ported |
| Render controllers | 27 | Not ported |
| Sounds | 1,162 | Not ported |
| Textures | 1,473 | Not ported |

## Port phases

1. Establish Forge build and generated registries.
2. Validate the first block/item and biome output against Forge 1.20.1.
3. Convert non-structure placed features and feature rules, preserving biome-specific vegetation and terrain decoration.
4. Port mob entity types, AI, attributes, animations, spawn rules and loot behavior.
5. Convert Bedrock geometry/materials into Java block/entity models and connect textures, sounds, particles and animations.
6. Port recipes, item use behavior, loot tables and remaining gameplay systems.
7. Run a full client/server test, inspect world generation and verify that no source content category was silently dropped.

The source files remain in the archive so each conversion can be checked against the original. The port is not considered complete while any included source category remains unaccounted for.
