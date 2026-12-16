package dev.xine.nbport.feature;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import net.minecraft.world.level.levelgen.feature.configurations.FeatureConfiguration;
import net.minecraft.world.level.levelgen.placement.PlacedFeature;

public record PortWeightedRandomConfiguration(List<WeightedFeature> features)
    implements FeatureConfiguration {

    public record WeightedFeature(PlacedFeature feature, double weight) {
        public static final Codec<WeightedFeature> CODEC = RecordCodecBuilder.create(instance -> instance.group(
            PlacedFeature.DIRECT_CODEC.fieldOf("feature").forGetter(WeightedFeature::feature),
            Codec.DOUBLE.fieldOf("weight").forGetter(WeightedFeature::weight)
        ).apply(instance, WeightedFeature::new));
    }

    public static final Codec<PortWeightedRandomConfiguration> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        WeightedFeature.CODEC.listOf().fieldOf("features").forGetter(PortWeightedRandomConfiguration::features)
    ).apply(instance, PortWeightedRandomConfiguration::new));

    public PortWeightedRandomConfiguration {
        features = List.copyOf(features);
    }
}
