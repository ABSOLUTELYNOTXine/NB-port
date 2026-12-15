package dev.xine.nbport.placement;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import java.util.stream.Stream;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.levelgen.placement.PlacementContext;
import net.minecraft.world.level.levelgen.placement.PlacementModifier;
import net.minecraft.world.level.levelgen.placement.PlacementModifierType;

public final class PortEnvironmentScanPlacement extends PlacementModifier {
    public static final Codec<PortEnvironmentScanPlacement> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        Direction.VERTICAL_CODEC.fieldOf("direction_of_search").forGetter(PortEnvironmentScanPlacement::direction),
        ResourceLocation.CODEC.listOf().fieldOf("target_blocks").forGetter(PortEnvironmentScanPlacement::targetBlocks),
        Codec.intRange(1, 256).fieldOf("max_steps").forGetter(PortEnvironmentScanPlacement::maxSteps)
    ).apply(instance, PortEnvironmentScanPlacement::new));

    private final Direction direction;
    private final List<ResourceLocation> targetBlocks;
    private final int maxSteps;

    public PortEnvironmentScanPlacement(Direction direction, List<ResourceLocation> targetBlocks, int maxSteps) {
        this.direction = direction;
        this.targetBlocks = List.copyOf(targetBlocks);
        this.maxSteps = Math.max(1, Math.min(256, maxSteps));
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

    @Override
    public Stream<BlockPos> getPositions(PlacementContext context, RandomSource random, BlockPos origin) {
        BlockPos.MutableBlockPos cursor = origin.mutable();
        for (int step = 0; step < this.maxSteps; step++) {
            ResourceLocation blockId = BuiltInRegistries.BLOCK.getKey(context.getLevel().getBlockState(cursor).getBlock());
            if (blockId != null && this.targetBlocks.contains(blockId)) {
                return Stream.of(cursor.immutable());
            }
            cursor.move(this.direction);
        }
        return Stream.empty();
    }

    @Override
    public PlacementModifierType<?> type() {
        return PortPlacementModifiers.ENVIRONMENT_SCAN;
    }
}
