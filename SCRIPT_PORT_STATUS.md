# Bedrock Script API port status

Source: `nb_extracted/Naturalist Biomes Add-On BP/scripts/main.js`.

An automated source audit currently identifies approximately 348 named functions, 108 event subscriptions, and dozens of scheduled tick/timeout/job operations. The exact report is generated as `nbport_script_api_audit.json`.

## Behavior clusters identified in the original script

- Rift portal lifecycle, charging, transitions, player locking/fades, safe landing and cleanup.
- Guide book UI, navigation, animal and biome discovery records, progress, and redacted pages.
- Binocular focusing, discovery progress and discovery effects.
- Spawn configuration screens and custom spawn diagnostics/weighted herd spawning.
- Ink blaster sessions, spraying, recoloring and held-item behavior.
- Wisteria/leaf state transitions, tree variant inference, flowering and leaf drop rules.
- Plant support/placement/break behavior, silk-touch/shears conditions and custom drops.
- Woodpecker movement, perching, pecking and tree interactions.
- Ambient systems: wind, rain, blizzard effects, fireflies/light blocks, geysers, hot springs, fountains and environmental sounds.
- Entity lifecycle, damage/death, entity triggers and per-species behavior hooks.
- Custom commands, item-bound commands, script-event routing and profiling/debug utilities.

## Completed Java runtime slice: leaf-pile physics

The nine leaf-pile/petal variants now have a dedicated Forge entity implementation. Nearby pile blocks are unpacked every five ticks into up to four independently simulated falling entities, with the source direction and rotation ordering preserved. Entities use block collision and gravity, remain as entities near a player, and reconstruct the matching pile block when no player remains within 12 blocks. Matching segments merge up to four; obstructed or overfilled entities fade over 40 ticks and drop their matching block item. Client rendering reuses the original 16x2048 fading texture atlases.

This is a completed runtime slice, not a claim that the other script behavior clusters below are ported. Light-ray and underwater/forest volumetric-light effects remain excluded by scope.

## Java replacement work still required

This file is Bedrock Script API code and cannot run on Forge. It must be rewritten into Java classes with:
- Forge event-bus subscribers for player, entity, block, weather and world lifecycle events.
- Server tick scheduling for periodic behavior and timeouts.
- Java screens/menus or interaction flows for Bedrock UI forms.
- Server/client state synchronization for discovery progress, player camera/fade behavior and animations.
- Native Block, Entity, Mob, AI goal, interaction, command and loot implementations.

No script behavior should be considered ported merely because the source JavaScript remains in `nb_extracted/`. The audit report is evidence of the remaining surface area, not a behavior conversion.

The separate `generate_entities.py` pass extracts limited static entity metadata and copies selected source geometry/animation files. It does not implement Bedrock script events, component-group state machines, entity AI, or Forge entity registration, so it does not reduce the outstanding script-behavior work described above.
