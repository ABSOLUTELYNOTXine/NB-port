package dev.xine.nbport.feature;

import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraft.world.level.levelgen.feature.FeaturePlaceContext;
import net.minecraft.world.level.levelgen.placement.PlacedFeature;

public final class PortAggregateFeature extends Feature<PortAggregateConfiguration> {
    public PortAggregateFeature() {
        super(PortAggregateConfiguration.CODEC);
    }

    @Override
    public boolean place(FeaturePlaceContext<PortAggregateConfiguration> context) {
        PortAggregateConfiguration configuration = context.config();
        boolean anyPlaced = false;

        for (PlacedFeature feature : configuration.features()) {
            boolean placed = feature.place(
                context.level(),
                context.chunkGenerator(),
                context.random(),
                context.origin()
            );
            anyPlaced |= placed;

            if ("first_success".equals(configuration.earlyOut()) && placed) {
                break;
            }
            if ("first_failure".equals(configuration.earlyOut()) && !placed) {
                break;
            }
        }

        return anyPlaced;
    }
}
