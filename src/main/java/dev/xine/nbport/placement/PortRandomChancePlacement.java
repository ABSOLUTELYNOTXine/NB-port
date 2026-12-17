package dev.xine.nbport.placement;

import com.mojang.serialization.Codec;
import java.util.stream.Stream;
import net.minecraft.core.BlockPos;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.levelgen.placement.PlacementContext;
import net.minecraft.world.level.levelgen.placement.PlacementModifier;
import net.minecraft.world.level.levelgen.placement.PlacementModifierType;

public final class PortRandomChancePlacement extends PlacementModifier {
    public static final Codec<PortRandomChancePlacement> CODEC = Codec.floatRange(0.0F, 1.0F)
        .fieldOf("chance")
        .xmap(PortRandomChancePlacement::new, PortRandomChancePlacement::chance)
        .codec();

    private final float chance;

    public PortRandomChancePlacement(float chance) {
        this.chance = Math.max(0.0F, Math.min(1.0F, chance));
    }

    public float chance() {
        return this.chance;
    }

    @Override
    public Stream<BlockPos> getPositions(PlacementContext context, RandomSource random, BlockPos origin) {
        return random.nextFloat() < this.chance ? Stream.of(origin) : Stream.empty();
    }

    @Override
    public PlacementModifierType<?> type() {
        return PortPlacementModifiers.RANDOM_CHANCE.get();
    }
}
