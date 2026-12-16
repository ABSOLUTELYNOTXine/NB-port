package dev.xine.nbport.feature;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraft.world.level.levelgen.feature.FeaturePlaceContext;
import net.minecraft.world.level.levelgen.placement.PlacedFeature;

public final class PortSequenceFeature extends Feature<PortSequenceConfiguration> {
    public PortSequenceFeature() {
        super(PortSequenceConfiguration.CODEC);
    }

    @Override
    public boolean place(FeaturePlaceContext<PortSequenceConfiguration> context) {
        BlockPos currentPosition = context.origin();

        for (PortSequenceConfiguration.SequenceStep step : context.config().steps()) {
            PlacedFeature feature = step.feature();
            boolean placed = feature.place(
                context.level(),
                context.chunkGenerator(),
                context.random(),
                currentPosition
            );
            if (!placed) {
                return false;
            }

            currentPosition = currentPosition.offset(
                step.outputOffset().get(0),
                step.outputOffset().get(1),
                step.outputOffset().get(2)
            );
        }

        return true;
    }
}
