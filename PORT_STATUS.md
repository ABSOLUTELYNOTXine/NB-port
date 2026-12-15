# Port status

Target: Minecraft 1.20.1, Forge 47.4.28, Java 17, TerraBlender 3.0.0.167.

## Source inventory

Behavior pack: 26 biomes, 615 blocks, 40 entity definitions, 477 feature rules, 2,904 features, 500 items, 587 loot tables, 2,236 recipes, 7 spawn rules, and 967 Bedrock \`.mcstructure\` assets.

Resource pack: 1,465 PNG textures, 1,162 OGG sounds, 115 geometry models, 24 animation controllers, 35 animations, 253 particle definitions, 27 render controllers, 31 entity client definitions, and 26 client biome definitions.

## Java code currently present

- Forge 1.20.1 project, Java 17 and TerraBlender dependency.
- Generated registration for source blocks and standalone items.
- 26 Java biome JSON definitions.
- TerraBlender climate-region mapping for all 26 biomes.
- Base top/mid surface rules per biome.
- Java biome sky, fog, water, grass and foliage effect colors read from the Bedrock resource-pack client biome/fog data.
- 1,465 source PNG and 1,162 source OGG assets are copied into the Java namespace.
- First-pass blockstates and block/item models, using direct Bedrock geometry conversion where the model has supported axis-aligned cubes.
- Sound definitions and English language keys.
- First-pass shaped/shapeless/stonecutter/furnace recipe conversion.
- First-pass common loot entry/function conversion.

## Explicit structure exclusion

Bedrock \`.mcstructure\` assets, structure-template features, structure sets, structure definitions and template pools are excluded. Normal trees, plants, rocks, ground cover and non-structure biome decoration remain in scope.

## Remaining parity work

- Complete all 2,904 non-structure feature translations and all 477 feature-rule placements, including nested feature references, distributions and biome filters.
- Biome feature arrays and exact spawn lists.
- All entity classes, AI goals, attributes, interactions, breeding, state/events, spawn conditions, entity models and animations.
- Specialized block classes/states, placement rules, collision/selection shapes, redstone, waterlogging, flammability and neighbor updates.
- Remaining block geometry with rotations/hierarchies, exact UV transforms, entity geometry and render layers.
- All particle systems and Java particle providers.
- Remaining recipe and loot function/condition translations.
- Bedrock script behaviors must be rewritten as Java events and mechanics.

Conversion reports explicitly retain unsupported entries. A compilation success is not a claim of behavioral parity.
