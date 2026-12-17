# Bedrock Script API port status

Source: \`nb_extracted/Naturalist Biomes Add-On BP/scripts/main.js\`.

An automated source audit currently identifies approximately 348 named functions, 108 event subscriptions, and dozens of scheduled tick/timeout/job operations. The exact report is generated as \`nbport_script_api_audit.json\`.

## Behavior clusters identified in the original script

- Wisteria/leaf state transitions, tree variant inference, flowering and leaf drop rules.
- Plant support/placement/break behavior, silk-touch/shears conditions and custom drops.
- Woodpecker movement, perching, pecking and tree interactions.
- Ambient systems: wind, rain, blizzard effects, fireflies/light blocks, geysers, hot springs, fountains and environmental sounds.
- Entity lifecycle, damage/death, entity triggers and per-species behavior hooks.
- Remaining mob and biome behavior hooks, including custom commands/events only where they directly implement an in-scope mob or biome effect.

## Java behavior already replaced

- A Forge server-side weighted mob spawner handles 19 source living-creature templates with source weights, herd bounds, density caps, addon biome selectors, allowed floor-block filters, height/light limits, aquatic placement and source blacklist data.
- A GeckoLib-backed Forge runtime registers 19 standalone living creatures and 18 source spawn eggs. It uses selected source geometry, textures and animation files, maps source dimensions/health/movement/attack, retains entity family and target-family data, supports common AI goal families, breeding food, loot-table references, sound events and animation sound keyframes.
- Species-specific server behavior has first Forge implementations for rhino ram/stun/herd response; salamander tame/follow/sit/fuel/light; moth night-light orbit; woodpecker perch/peck/sappy-maple tapping; jelly size, split and bucket interactions; squid provoke/flee; crocodile hunt/cooldown; sea-lion/turtle water-land transitions; Silverside boids/predator avoidance and player flock effect; and tumbleweed damage/water shattering. These implementations are source-informed but still require in-game parity testing and refinement.

## Java replacement work still required

- Mob-specific state machines and interactions: rhino charge/stun/herd anger, salamander fuel/light-block lifecycle and taming, moth light seeking/orbiting, woodpecker perching/pecking, jelly size and land/water/hostility/bucket states, crocodile hunting/cooldown and amphibious transitions.
- Exact baby/adult timing, all event-driven component-group transitions, variant changes, conditional damage, breeding details and custom target selectors.
- Forge event-bus subscribers for player, entity, block, weather and world lifecycle events; server tick scheduling for periodic behavior and timeouts.
- Server/client state synchronization for discovery progress, player camera/fade behavior and animations.
- Complete render-controller and animation-controller behavior, Molang scripts, particles and per-species client effects.
- Custom commands, item-bound commands, script-event routing and profiling/debug utilities.

No script behavior should be considered ported merely because the source JavaScript remains in \`nb_extracted/\`. The audit is evidence of remaining work, not a behavior conversion.
