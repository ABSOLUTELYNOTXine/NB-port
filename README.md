# Naturalist Biomes: Forge 1.20.1 port

Target: Minecraft 1.20.1, Forge 47.4.28, Java 17, TerraBlender 3.0.0.167.

Original Bedrock BP/RP files remain in \`nb_extracted/\` as the reference. PNG/OGG files are reused without transcoding. Bedrock JSON definitions are translated into Java registrations and datapack resources where the semantics can be preserved.

The port excludes Bedrock \`.mcstructure\` assets and structure-only placements by explicit request. Ordinary biome vegetation and feature decoration remain included.

## Generated layers

Run these scripts before building:
\`\`\`powershell
python tools/generate_port.py
python tools/generate_biomes.py
python tools/generate_assets.py
python tools/generate_recipes.py
python tools/generate_loot.py
gradle build --no-daemon
\`\`\`

Conversion reports are emitted for unsupported models, recipes and loot. A passing build alone does not mean full feature/AI parity; see [PORT_STATUS.md](PORT_STATUS.md).
