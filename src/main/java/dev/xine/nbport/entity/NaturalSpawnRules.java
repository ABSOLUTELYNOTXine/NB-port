package dev.xine.nbport.entity;

import net.minecraft.core.BlockPos;
import net.minecraft.tags.BiomeTags;
import net.minecraft.tags.FluidTags;
import net.minecraft.util.RandomSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobSpawnType;
import net.minecraft.world.entity.animal.Animal;
import net.minecraft.world.level.ServerLevelAccessor;
import net.minecraft.world.level.biome.Biomes;

public final class NaturalSpawnRules {
    private static final int DODO_COAST_RADIUS = 48;
    private static final int BIOME_SAMPLE_STEP = 4;

    public static boolean canDodoSpawn(
        EntityType<DodoBirdEntity> type,
        ServerLevelAccessor level,
        MobSpawnType spawnType,
        BlockPos position,
        RandomSource random
    ) {
        return Animal.checkAnimalSpawnRules(type, level, spawnType, position, random)
            && hasNearbyOceanAndBeach(level, position);
    }

    public static boolean canLeatherbackSeaTurtleSpawn(
        EntityType<LeatherbackSeaTurtleEntity> type,
        ServerLevelAccessor level,
        MobSpawnType spawnType,
        BlockPos position,
        RandomSource random
    ) {
        return level.getBiome(position).is(Biomes.WARM_OCEAN)
            && level.getFluidState(position).is(FluidTags.WATER)
            && level.getFluidState(position.above()).is(FluidTags.WATER);
    }

    private static boolean hasNearbyOceanAndBeach(ServerLevelAccessor level, BlockPos origin) {
        boolean foundOcean = false;
        boolean foundBeach = false;
        int radiusSquared = DODO_COAST_RADIUS * DODO_COAST_RADIUS;
        BlockPos.MutableBlockPos samplePosition = new BlockPos.MutableBlockPos();

        for (int offsetX = -DODO_COAST_RADIUS; offsetX <= DODO_COAST_RADIUS; offsetX += BIOME_SAMPLE_STEP) {
            for (int offsetZ = -DODO_COAST_RADIUS; offsetZ <= DODO_COAST_RADIUS; offsetZ += BIOME_SAMPLE_STEP) {
                if (offsetX * offsetX + offsetZ * offsetZ > radiusSquared) {
                    continue;
                }

                samplePosition.set(
                    origin.getX() + offsetX,
                    origin.getY(),
                    origin.getZ() + offsetZ
                );
                var biome = level.getBiome(samplePosition);

                if (!foundOcean && biome.is(BiomeTags.IS_OCEAN)) {
                    foundOcean = true;
                }
                if (!foundBeach && (biome.is(Biomes.BEACH) || biome.is(Biomes.SNOWY_BEACH))) {
                    foundBeach = true;
                }
                if (foundOcean && foundBeach) {
                    return true;
                }
            }
        }

        return false;
    }

    private NaturalSpawnRules() {}
}
