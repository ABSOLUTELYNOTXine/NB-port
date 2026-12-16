# Port status

Target: Minecraft 1.20.1, Forge 47.4.28, Java 17, TerraBlender 3.0.0.167, GeckoLib 4.8.6.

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
- 1,465 original PNG textures and 1,162 OGG sounds copied into Java resource paths. Converted sound definitions receive Forge SoundEvent registrations for mob sounds and GeckoLib animation keyframes.
- First-pass block/item models, sound events, render layers and English language entries; UI-category source sounds are mapped to Java master category.
- First-pass shaped, shapeless, stonecutter and furnace recipes; alternate ingredient options are preserved in Java ingredient arrays.
- First-pass basic loot pools, item/empty entries and common loot functions.

## Naturalist mob runtime

The current entity conversion report identifies 19 standalone living-creature definitions that pass the source completeness check:

- Billy Goat, Buffalo, Coelacanth, Crocodile, Dodo Bird, Gazelle, Giant Squid, Jelly, Lava Snail, Leatherback Sea Turtle.
- Moth, Okapi, Sabertooth Tiger, Salamander, Sea Lion, Silverside, Tumbleweed, Woodpecker and Woolly Rhino.

The Forge runtime registers all 19 living entities and 18 source-marked spawn eggs. Tumbleweed has no source spawn egg. The original selected geometry, texture and animation resources are copied into GeckoLib resource locations; the default adult/baby model references, source stats, dimensions, food/breeding metadata, loot-table references and common locomotion animation choices are read from the converted metadata.

The common AI layer supports the source behavior families available in the definitions: panic, retaliation, melee, temptation, breeding, swimming, flying, strolling, looking and source target-family filters (including baby-only target filters where the source encodes them). Entity family metadata is retained for inter-species targeting. Source sound definitions are registered as Forge sound events and animation sound keyframes are routed through them.

The server-side Naturalist spawner converts the source weighted templates for the 19 living creatures. It uses the source template weights, herd bounds, density limits, player-biome selectors, height/light limits, aquatic placement, permitted floor blocks and per-mob/category/environment block blacklists. The source's probe-based light check is approximated using Minecraft's local raw-light value. The generated spawn report records the 20 source templates and the 19 templates connected to living Forge entities.

The remaining behavior JSON definitions are not all independent living animals. Spawner helpers, shared asset renderers, large doors, projectiles, falling/ambient objects, the guide book and rift utility entities remain separate work rather than being registered as animals.

This is a first playable entity runtime, not full Bedrock entity-behavior parity. CI compile and conversion validation do not prove the entities have been visually/gameplay tested in a live client.

## Structure preservation

All 967 source \`.mcstructure\` files remain in scope. The structure converter reads Bedrock little-endian NBT, maps the primary and secondary block layers and palette states, and writes Java 1.20.1 compressed \`.nbt\` structure templates. Structure-template features are translated into a custom Forge configured feature with source-facing rotation, ground-level offset, adjustment-radius search and supported placement constraints.

The conversion report records unresolved references, duplicate IDs, unmapped palette entries, block-entity payloads and unsupported co-located secondary layers. Passing conversion does not by itself establish exact in-world parity; actual generation and placement behavior still require verification.

## Not yet at source parity

- Full block permutation conditions and state-dependent component changes, including dynamic geometry/texture/loot, multipart structures, redstone and door/slab/trapdoor behavior.
- Non-structure features cover aggregate/weighted-random nesting, runtime-output sequence pipelines, state-aware \`single_block_feature\` attachment filters, \`auto_rotate\` for face-attached ivy, \`snap_to_surface\` traversal and large ore veins. All 75 sapling-growth rules use source-backed custom sapling blocks. Biome selectors cover addon tags and supported vanilla plains, savanna, forest, non-frozen river and swamp patterns.
- First species-specific server implementations are now present for woolly-rhino herd anger/ram/stun, salamander taming/following/fuel/light, moth night-light seeking/orbiting, woodpecker perching/pecking/sappy-maple tapping, jelly size/splitting/bucket interaction, giant-squid provocation/fleeing, crocodile hunt/cooldown, sea-lion/turtle land-water transitions, Silverside schooling/predator avoidance, and tumbleweed contact/water/damage shattering. These are source-informed first ports and still need in-game parity testing.
- Exact baby/adult event timing, every conditional component-group transition, remaining species variants/idle states, complete tame/sit/owner edge cases and exact specialized navigation still need parity work. Jelly's collision dimensions and resource variants are mapped, while its Bedrock layered render controllers are not yet fully reproduced.
- Complete geometry conversion for rotated/hierarchical bones and exact UV transforms; render controllers, layered/variant rendering and all Molang controller behavior.
- Particle systems and particle event hooks.
- Bedrock Script API behavior remains a major outstanding area. The automated audit identifies approximately 348 named functions, 108 event subscriptions and scheduled tick/timeout/job operations. The mob runtime replaces common baseline behavior only; it does not port every script system.
- Remaining recipe variants, loot conditions/functions, block loot links and item-use behaviors remain lower-priority parity work.

Conversion reports expose unsupported content instead of silently treating it as complete. A passing build proves the source conversion scripts and Forge project compile; it does not prove every mob or feature behaves identically in-game.
