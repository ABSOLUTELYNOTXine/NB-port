# Port status

Target: Minecraft 1.20.1, Forge 47.4.28, Java 17, TerraBlender 3.0.0.167, GeckoLib 4.8.6.

## Explicit port scope

This port is limited to Naturalist mobs, Naturalist biomes, the biome world-generation content they require, and their visual, audio and environmental effects.

The binocular/camera discovery system, guide book, ink blaster, rift/player utility systems, unrelated standalone tools, and general recipe/crafting conversion are deliberately excluded. Their absence is intentional, not unfinished port work.

All biome and mob effects remain in scope except leaf physics and the forest/underwater ray effects (godrays, downrays, and underwater_rays). The original source inventory below describes the addon; it does not mean every source asset is packaged.

## Development priorities

Work is prioritized by the user's explicit requirements. Do not spend the main implementation budget polishing lower-priority species while a higher-priority entry remains incomplete.

### Tier 1 — mandatory full-fidelity priority

1. Woolly Rhino
2. Leatherback Sea Turtle
3. Sabertooth Tiger
4. Dodo Bird
5. Coelacanth

These five species must receive source-driven implementations rather than placeholder behavior or shortcut substitutes. Preserve their defining state machines, movement and navigation, interactions, combat/defense where applicable, breeding and age behavior, variants, animations, sounds, and relevant particles/events. Test their actual in-game behavior; compilation and dedicated-server startup alone are not parity evidence.

### Tier 2 — important, immediately following Tier 1

- Salamander: retain and complete its distinctive taming, owner-follow/sit, fuel, light placement/removal, sounds, and related state lifecycle.
- Woodpecker: retain and complete tree seeking, natural approach/perching, pecking, and sappy-maple interaction. Do not treat teleporting into perch position as the finished movement implementation.
- Redwood Forest biome: prioritize the full biome package and its connected world-generation/environment content, including its associated vegetation, blocks, features/structures, ambient effects, particles, and sounds. Keep all in-scope effects; the previously excluded leaf physics and forest/underwater ray effects remain excluded.

Tier 2 is not disposable or optional. It may follow the five Tier 1 species, but must not be silently dropped or reduced to empty registrations.

### Tier 3 — remaining species

The remaining mobs may use pragmatic, simplified implementations where exact Bedrock parity would consume disproportionate time. Simplification must remain functional and stable: no crash-prone placeholders, fake entities, broken spawning, missing essential animations/sounds, or behavior that contradicts the species' basic identity. Record material deviations so they are visible instead of claiming full parity.

The current Tier 3 runtime is deliberately reduced to the shared, definition-driven AI for these twelve species: Billy Goat, Buffalo, Crocodile, Gazelle, Giant Squid, Jelly, Lava Snail, Moth, Okapi, Sea Lion, Silverside, and Tumbleweed. Their entity registrations, source-derived base attributes/dimensions, generated models/textures/animations, registered sounds, source spawn rules, and applicable common goals remain. This is a functional baseline, not species-level parity.

The following individual mechanics are deferred for Tier 3: Billy Goat fainting; scripted Buffalo/Gazelle/Okapi herd reactions; Crocodile's special hunt window/cooldown; Giant Squid provocation/fleeing; Jelly jumping, splitting and bucket interaction; Lava Snail hiding; Moth light-seeking/orbiting; Sea Lion's bespoke land/water transition state; Silverside schooling, predator avoidance and flock player effect; and Tumbleweed contact shattering. Crocodile can still use the ordinary target/melee goals encoded in its definition. Jelly retains its size/visual variants and water movement support; Silverside uses the shared swimming goal.

## Source inventory

Behavior pack: 26 biomes, 615 block definitions, 40 entity definitions, 477 feature rules, 2,904 features, 500 item definitions, 587 loot tables, 2,236 recipes, 7 spawn-rule definitions and 967 Bedrock \`.mcstructure\` assets.

Resource pack: 1,465 PNG textures, 1,162 OGG sounds, 115 geometry models, 24 animation controllers, 35 animations, 253 particle definitions, 27 render controllers, 31 entity client definitions and 26 client biome definitions.

## Current Java conversion layers

- Forge 1.20.1 / Java 17 project, TerraBlender region registration and Windows build workflow.
- Generated biome block registrations and mob-related items only; out-of-scope standalone utility items are filtered before registration.
- Block-tag conversion for vanilla mining/log/leaf tags and preserved custom/external namespaces.
- Generated Boolean, Integer and enum-backed state properties from Bedrock block descriptions, including placement-direction and placement-position traits.
- Source collision and selection boxes converted to Java VoxelShapes.
- Basic mining/explosion resistance, light emission, friction, movement/jump factors, random ticking, tool requirements, redstone conduction, piston reaction and Forge flammability/fire-spread values.
- 26 Java biome definitions with source-derived climate and client visual colors, plus the seven vanilla-animal spawn-rule definitions resolved through source biome tags and retaining weights/herd sizes.
- Only in-scope biome/mob textures and sound events are packaged. Utility-item textures, attachables and UI-only sound events are filtered out. Converted mob sound definitions receive Forge SoundEvent registrations for entity sounds and GeckoLib animation keyframes.
- First-pass biome-block and mob-item models, sound events, render layers and English language entries.
- First-pass basic loot pools, item/empty entries and common loot functions.

## Naturalist mob runtime

The current entity conversion report identifies 19 standalone living-creature definitions that pass the source completeness check:

- Billy Goat, Buffalo, Coelacanth, Crocodile, Dodo Bird, Gazelle, Giant Squid, Jelly, Lava Snail, Leatherback Sea Turtle.
- Moth, Okapi, Sabertooth Tiger, Salamander, Sea Lion, Silverside, Tumbleweed, Woodpecker and Woolly Rhino.

The Forge runtime registers all 19 living entities and 18 source-marked spawn eggs. Tumbleweed has no source spawn egg. The original selected geometry, texture and animation resources are copied into GeckoLib resource locations; the default adult/baby model references, source stats, dimensions, food/breeding metadata, loot-table references and common locomotion animation choices are read from the converted metadata.

The common AI layer supports the source behavior families available in the definitions: panic, retaliation, melee, temptation, breeding, swimming, flying, strolling, looking and source target-family filters (including baby-only target filters where the source encodes them). Entity family metadata is retained for inter-species targeting. Source sound definitions are registered as Forge sound events and animation sound keyframes are routed through them.

The server-side Naturalist spawner converts the source weighted templates for the 19 living creatures. It uses the source template weights, herd bounds, density limits, player-biome selectors, height/light limits, aquatic placement, permitted floor blocks and per-mob/category/environment block blacklists. The source's probe-based light check is approximated using Minecraft's local raw-light value. The generated spawn report records the 20 source templates and the 19 templates connected to living Forge entities.

The remaining behavior JSON definitions are not all independent living animals. Spawner helpers, shared asset renderers, large doors, projectiles, falling/ambient objects, the guide book and rift utility entities remain separate work rather than being registered as animals.

This is a first playable entity runtime, not full Bedrock entity-behavior parity. CI compile, resource validation and server startup checks do not prove the entities have been visually/gameplay tested in a live client.

## Structure preservation

All 967 source \`.mcstructure\` files remain in scope. The structure converter reads Bedrock little-endian NBT, maps the primary and secondary block layers and palette states, and writes Java 1.20.1 compressed \`.nbt\` structure templates. Structure-template features are translated into a custom Forge configured feature with source-facing rotation, ground-level offset, adjustment-radius search and supported placement constraints.

The conversion report records unresolved references, duplicate IDs, unmapped palette entries, block-entity payloads and unsupported co-located secondary layers. Passing conversion does not by itself establish exact in-world parity; actual generation and placement behavior still require verification.

## Latest validation finding

The dedicated-server smoke test for build #173 reached Forge mod construction but failed because a stray `@SubscribeEvent` annotation had been left above the private `angerRhinoHerd` helper during Tier 3 code removal. The annotation was removed in commit `c8042657ff5f6008f761736bbb9094f5f63fff30`. The remaining event annotations in `NaturalistSpeciesBehavior` are attached only to the public event handlers. Re-run generation, compilation, and dedicated-server startup against the corrected branch head before treating this fix as verified.

## Not yet at source parity

- Full block permutation conditions and state-dependent component changes, including dynamic geometry/texture/loot, multipart structures, redstone and door/slab/trapdoor behavior.
- Non-structure features cover aggregate/weighted-random nesting, runtime-output sequence pipelines, state-aware \`single_block_feature\` attachment filters, \`auto_rotate\` for face-attached ivy, \`snap_to_surface\` traversal and large ore veins. All 75 sapling-growth rules use source-backed custom sapling blocks. Biome selectors cover addon tags and supported vanilla plains, savanna, forest, non-frozen river and swamp patterns.
- Retained species-specific server behavior is currently limited to priority entries: Woolly Rhino herd response/charge/stun; Salamander taming, owner follow/sit, fuel and light; Woodpecker tree seeking/perching/pecking/sappy-maple tapping; Leatherback Sea Turtle land/water transitions; Dodo timed idle events; Sabertooth Tiger sleep behavior; and Coelacanth bucket capture. These are first ports, not demonstrated full parity, and still need live-client testing.
- Exact baby/adult event timing, every conditional component-group transition, remaining species variants/idle states, complete tame/sit/owner edge cases and exact specialized navigation still need parity work. Jelly's collision dimensions and resource variants are mapped, while its Bedrock layered render controllers are not yet fully reproduced.
- Complete geometry conversion for rotated/hierarchical bones and exact UV transforms; render controllers, layered/variant rendering and all Molang controller behavior.
- Remaining in-scope biome and mob particle systems and their event hooks; leaf physics and the excluded forest/underwater ray effects are intentionally out of scope.
- Bedrock Script API behavior remains a major outstanding area. The automated audit identifies approximately 348 named functions, 108 event subscriptions and scheduled tick/timeout/job operations. The mob runtime replaces common baseline behavior only; it does not port every script system.
- Exact mob loot conditions/functions and remaining mob item-use interactions still need parity work. General recipe/crafting conversion is excluded.

Conversion reports expose unsupported content instead of silently treating it as complete. A passing build proves the source conversion scripts and Forge project compile; it does not prove every mob or feature behaves identically in-game.
