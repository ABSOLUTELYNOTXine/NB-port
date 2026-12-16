# Port status

Target: Minecraft 1.20.1, Forge 47.4.28, Java 17, TerraBlender 3.0.0.167.

## Source inventory

Behavior pack: 26 biomes, 615 block definitions, 40 entity definitions, 477 feature rules, 2,904 features, 500 item definitions, 587 loot tables, 2,236 recipes, 7 spawn-rule definitions and 967 Bedrock \`.mcstructure\` assets.

Resource pack: 1,465 PNG textures, 1,162 OGG sounds, 115 geometry models, 24 animation controllers, 35 animations, 253 particle definitions, 27 render controllers, 31 entity client definitions and 26 client biome definitions.

## Current Java conversion layers

- Forge 1.20.1 / Java 17 project, TerraBlender region registration and Windows build workflow.
- Generated block and standalone item registrations, all exposed through a dedicated Creative Mode tab.
- Block-tag conversion for vanilla mining/log/leaf tags and preserved custom/external namespaces.
- Generated Boolean, Integer and enum-backed state properties from Bedrock block descriptions, including placement-direction and placement-position traits.
- Source collision and selection boxes converted to Java VoxelShapes.
- Basic mining/explosion resistance, light emission, friction, movement/jump factors, random ticking, tool requirements, redstone conduction, piston reaction and Forge flammability/fire-spread values.
- 26 Java biome definitions with source-derived climate and client visual colors, plus the seven vanilla-animal spawn-rule definitions resolved through source biome tags and retaining weights/herd sizes.
- 1,465 original PNG textures and 1,162 OGG sounds copied into Java resource paths.
- First-pass block/item models, sound events, render layers and English language entries; UI-category source sounds are mapped to Java master category.
- First-pass shaped, shapeless, stonecutter and furnace recipes; alternate ingredient options are preserved in Java ingredient arrays.
- First-pass basic loot pools, item/empty entries and common loot functions.
- First-pass source-driven entity metadata extraction for definitions that pass a minimum completeness check, including selected adult/baby geometry and source animation files. This produces an audit/report and asset copies only; it does not register playable Forge entities or provide their runtime rendering/AI.

## Structure preservation

All 967 source \`.mcstructure\` files remain in scope. The structure converter reads Bedrock little-endian NBT, maps the primary and secondary block layers and palette states, and writes Java 1.20.1 compressed \`.nbt\` structure templates. Structure-template features are translated into a custom Forge configured feature with source-facing rotation, ground-level offset, adjustment-radius search and supported placement constraints.

The conversion report records unresolved references, duplicate IDs, unmapped palette entries, block-entity payloads and unsupported co-located secondary layers. Passing conversion does not by itself establish exact in-world parity; actual generation and placement behavior still require verification.

## Not yet at source parity

- Full block permutation conditions and state-dependent component changes, including dynamic geometry/texture/loot, multipart structures, redstone and door/slab/trapdoor behavior.
- Complete non-structure feature conversion and all 477 feature-rule placements. Biome-filter evaluation uses source addon-biome tags, boolean equality/inequality predicates and nested `all_of`, `any_of` and `none_of`. Supported vanilla-biome rules are emitted as Forge biome modifiers. Aggregate and weighted-random features preserve nested placement pipelines; deterministic sequence chains propagate fixed output offsets. Single-block features preserve `may_replace`, randomized facing and survival checks. Snap-to-surface supports explicit allowlists and default sturdy-face scanning with underwater/air flags and biome boundaries. Seventy-five sapling growth rules now route through source-backed custom sapling blocks with 1-in-7 random stage ticks, 45% bonemeal chance, 1x1/2x2 grid detection, source tree variants/offsets, space checks and replacement rules. Remaining block attachment behavior and dynamic sequence/large-ore cases still need exact parity.
- Exact spawn filters for block allow/deny lists, brightness/weather/surface constraints and custom Naturalist entity spawn rules.
- Runtime Forge entity registration and species behavior: entity classes, AI goals, attributes, interactions, breeding, lifecycle/events, spawn conditions, client renderers and working animations. The current extraction pass is metadata-only; there is no GeckoLib runtime integration yet.
- Full geometry conversion for rotated/hierarchical bones and exact UV transforms.
- Particle systems, animation controllers, render controllers and Bedrock script API behavior.
- Remaining recipes, loot conditions/functions, block loot links and item use behaviors.

Conversion reports are intended to expose unsupported content instead of silently treating it as complete. A passing build remains necessary but is not proof of behavior parity.
