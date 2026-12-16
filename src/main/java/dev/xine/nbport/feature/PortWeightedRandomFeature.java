package dev.xine.nbport.feature;

import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraft.world.level.levelgen.feature.FeaturePlaceContext;

public final class PortWeightedRandomFeature extends Feature<PortWeightedRandomConfiguration> {
    public PortWeightedRandomFeature() {
        super(PortWeightedRandomConfiguration.CODEC);
    }

    @Override
    public boolean place(FeaturePlaceContext<PortWeightedRandomConfiguration> context) {
        PortWeightedRandomConfiguration configuration = context.config();
        double totalWeight = configuration.features().stream()
            .mapToDouble(PortWeightedRandomConfiguration.WeightedFeature::weight)
            .filter(weight -> Double.isFinite(weight) && weight > 0.0)
            .sum();
        if (totalWeight <= 0.0 || !Double.isFinite(totalWeight)) {
            return false;
        }

        double selectedWeight = context.random().nextDouble() * totalWeight;
        for (PortWeightedRandomConfiguration.WeightedFeature entry : configuration.features()) {
            double weight = entry.weight();
            if (!Double.isFinite(weight) || weight <= 0.0) {
                continue;
            }
            selectedWeight -= weight;
            if (selectedWeight < 0.0) {
                return entry.feature().place(
                    context.level(),
                    context.chunkGenerator(),
                    context.random(),
                    context.origin()
                );
            }
        }

        PortWeightedRandomConfiguration.WeightedFeature lastValid = null;
        for (PortWeightedRandomConfiguration.WeightedFeature entry : configuration.features()) {
            if (Double.isFinite(entry.weight()) && entry.weight() > 0.0) {
                lastValid = entry;
            }
        }
        return lastValid != null && lastValid.feature().place(
            context.level(),
            context.chunkGenerator(),
            context.random(),
            context.origin()
        );
    }
}
