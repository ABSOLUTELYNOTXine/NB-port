package dev.xine.nbport.feature;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import net.minecraft.world.level.levelgen.feature.configurations.FeatureConfiguration;
import net.minecraft.world.level.levelgen.placement.PlacedFeature;

public record PortSequenceConfiguration(List<PlacedFeature> steps) implements FeatureConfiguration {
    public static final Codec<PortSequenceConfiguration> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        PlacedFeature.DIRECT_CODEC.listOf().fieldOf("steps").forGetter(PortSequenceConfiguration::steps)
    ).apply(instance, PortSequenceConfiguration::new));

    public PortSequenceConfiguration {
        steps = List.copyOf(steps);
    }
}
