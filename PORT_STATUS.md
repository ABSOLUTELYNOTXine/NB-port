# Port status

Target: Minecraft 1.20.1, Forge 47.4.28, Java 17, TerraBlender 3.0.0.167.

## Original source inventory

Behavior pack: 26 biomes, 615 block definitions, 40 entity definitions, 477 feature rules, 2,904 features, 500 item definitions, 587 loot tables, 2,236 recipes, 7 spawn-rule definitions, and 967 Bedrock \`.mcstructure\` files.

Resource pack: 1,465 PNG textures, 1,162 OGG sounds, 115 geometry models, 24 animation controllers, 35 animations, 253 particle definitions, 27 render controllers, 31 entity client definitions, and 26 client biome definitions.

## Java conversion layers in this branch

- Forge project skeleton, Java 17 setup and Windows Server 2022 workflow.
- Source-driven registration of custom blocks and standalone items.
- Java biome JSONs, TerraBlender climate parameter regions and custom surface top/mid materials.
- Original PNG and OGG files copied into the Java resource namespace.
- Generated block/item models, blockstates, render-layer declarations, sound events and English translations.
- First-pass conversion of shaped, shapeless, stonecutter and furnace recipes.
- First-pass conversion of basic item loot entries and common loot functions.

## Explicit structure exclusion

All Bedrock \`.mcstructure\` assets, structure-template features, structure sets, structure definitions and template pools are excluded. Ordinary trees, vegetation, ground cover and natural biome decoration remain in scope.

## Not yet equivalent to the Bedrock source

- Full feature/feature-rule conversion and biome decoration graphs.
- Custom entity classes, AI, attributes, spawn rules, interactions and entity loot parity.
- Every block permutation/state, support rule, collision/selection shape, redstone property and custom event.
- Full geometry conversion for rotated/hierarchical bones and exact model UV transforms.
- Bedrock particles, animations, animation controllers and render controllers.
- Complex recipes, loot conditions/functions and all custom item behaviors.
- Complete biome spawn tables, client effects, grass/foliage colors and surface noise adjustments.

Generated reports list unsupported geometry, recipes, loot entries and missing sound references; unsupported inputs are never counted as successful parity.

A build passing is necessary but not sufficient. Code-level completion requires every included source behavior to have a Java implementation or a documented exact equivalence.
