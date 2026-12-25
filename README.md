# Dodo Bird + Leatherback Sea Turtle

A focused Forge 1.20.1 port containing only two Naturalist Biomes creatures: Dodo Bird and Leatherback Sea Turtle.

Both mobs include their source geometry, textures, GeckoLib animation assets, sounds, entity registration, and spawn eggs. The turtle also has its own inventory egg item. Dodo drops feathers; the turtle uses its source seagrass/bone loot table.

The turtle's current Java AI is a first-pass port of the original behavior data: amphibious navigation, seeking water while on land, seeking dry ground while swimming, swimming, wandering, panic, and occasional player-looking. The original Jelly hunting target is not active because the Jelly mob is intentionally not part of this project. The original behavior file does not define turtle breeding, egg laying, or hatching; the turtle egg is currently an inventory item only.

Natural spawning is not registered. The original spawn rule belongs to the removed Naturalist Biomes world/biome setup, so the mobs are currently obtained through their spawn eggs or /summon.

Minecraft 1.20.1; Forge 47.4.28; Java 17; GeckoLib 4.8.6.
Build with gradle build --no-daemon.
