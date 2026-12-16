package dev.xine.nbport.feature;

import com.mojang.serialization.Codec;
import com.mojang.serialization.DataResult;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import net.minecraft.world.level.levelgen.feature.configurations.FeatureConfiguration;
import net.minecraft.world.level.levelgen.placement.PlacedFeature;

public record PortSequenceConfiguration(List<SequenceStep> steps) implements FeatureConfiguration {

    public record SequenceStep(PlacedFeature feature, List<Integer> outputOffset) {
        private static final Codec<List<Integer>> OFFSET_CODEC = Codec.intRange(-512, 512).listOf().flatXmap(
            PortSequenceConfiguration::validateOffset,
            PortSequenceConfiguration::validateOffset
        );

        public static final Codec<SequenceStep> CODEC = RecordCodecBuilder.create(instance -> instance.group(
            PlacedFeature.DIRECT_CODEC.fieldOf("feature").forGetter(SequenceStep::feature),
            OFFSET_CODEC.fieldOf("output_offset").forGetter(SequenceStep::outputOffset)
        ).apply(instance, SequenceStep::new));

        public SequenceStep {
            outputOffset = List.copyOf(outputOffset);
        }
    }

    public static final Codec<PortSequenceConfiguration> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        SequenceStep.CODEC.listOf().fieldOf("steps").forGetter(PortSequenceConfiguration::steps)
    ).apply(instance, PortSequenceConfiguration::new));

    public PortSequenceConfiguration {
        steps = List.copyOf(steps);
    }

    private static DataResult<List<Integer>> validateOffset(List<Integer> values) {
        return values.size() == 3
            ? DataResult.success(List.copyOf(values))
            : DataResult.error(() -> "A sequence output offset must contain exactly three coordinates");
    }
}
