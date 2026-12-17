package dev.xine.nbport.placement;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import java.util.stream.Stream;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.tags.FluidTags;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.placement.PlacementContext;
import net.minecraft.world.level.levelgen.placement.PlacementModifier;
import net.minecraft.world.level.levelgen.placement.PlacementModifierType;

public final class PortEnvironmentScanPlacement extends PlacementModifier {
    public static final Codec<PortEnvironmentScanPlacement> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        Direction.VERTICAL_CODEC.fieldOf("direction_of_search").forGetter(PortEnvironmentScanPlacement::direction),
        ResourceLocation.CODEC.listOf().optionalFieldOf("target_blocks", List.of())
            .forGetter(PortEnvironmentScanPlacement::targetBlocks),
        Codec.intRange(1, 256).fieldOf("max_steps").forGetter(PortEnvironmentScanPlacement::maxSteps),
        Codec.BOOL.optionalFieldOf("allow_underwater_placement", false)
            .forGetter(PortEnvironmentScanPlacement::allowUnderwaterPlacement),
        Codec.BOOL.optionalFieldOf("allow_air_placement", true)
            .forGetter(PortEnvironmentScanPlacement::allowAirPlacement)
    ).apply(instance, PortEnvironmentScanPlacement::new));

    private final Direction direction;
    private final List<ResourceLocation> targetBlocks;
    private final int maxSteps;
    private final boolean allowUnderwaterPlacement;
    private final boolean allowAirPlacement;

    public PortEnvironmentScanPlacement(Direction direction, List<ResourceLocation> targetBlocks, int maxSteps) {
        this(direction, targetBlocks, maxSteps, false, true);
    }

    public PortEnvironmentScanPlacement(
        Direction direction,
        List<ResourceLocation> targetBlocks,
        int maxSteps,
        boolean allowUnderwaterPlacement,
        boolean allowAirPlacement
    ) {
        this.direction = direction;
        this.targetBlocks = List.copyOf(targetBlocks);
        this.maxSteps = Math.max(1, Math.min(256, maxSteps));
        this.allowUnderwaterPlacement = allowUnderwaterPlacement;
        this.allowAirPlacement = allowAirPlacement;
    }

    public Direction direction() {
        return this.direction;
    }

    public List<ResourceLocation> targetBlocks() {
        return this.targetBlocks;
    }

    public int maxSteps() {
        return this.maxSteps;
    }

    public boolean allowUnderwaterPlacement() {
        return this.allowUnderwaterPlacement;
    }

    public boolean allowAirPlacement() {
        return this.allowAirPlacement;
    }

    @Override
    public Stream<BlockPos> getPositions(PlacementContext context, RandomSource random, BlockPos origin) {
        BlockPos.MutableBlockPos cursor = origin.mutable();
        Direction supportFace = this.direction.getOpposite();

        for (int step = 0; step < this.maxSteps; step++) {
            BlockState state = context.getLevel().getBlockState(cursor);
            boolean air = state.isAir();
            boolean water = state.getFluidState().is(FluidTags.WATER);

            if (air && !this.allowAirPlacement) {
                return Stream.empty();
            }
            if (water && !this.allowUnderwaterPlacement) {
                return Stream.empty();
            }

            ResourceLocation blockId = BuiltInRegistries.BLOCK.getKey(state.getBlock());
            boolean explicitMatch = blockId != null && this.targetBlocks.contains(blockId);
            boolean supportingSurface = this.targetBlocks.isEmpty()
                && state.isFaceSturdy(context.getLevel(), cursor, supportFace);

            if (explicitMatch || supportingSurface) {
                BlockPos placementPosition = cursor.relative(supportFace).immutable();
                if (!context.getLevel().getBiome(placementPosition).equals(context.getLevel().getBiome(origin))) {
                    return Stream.empty();
                }
                return Stream.of(placementPosition);
            }

            cursor.move(this.direction);
        }

        return Stream.empty();
    }

    @Override
    public PlacementModifierType<?> type() {
        return PortPlacementModifiers.ENVIRONMENT_SCAN.get();
    }
}
