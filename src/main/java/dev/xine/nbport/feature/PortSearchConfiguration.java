package dev.xine.nbport.feature;

import com.mojang.serialization.Codec;
import com.mojang.serialization.DataResult;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import net.minecraft.core.Direction;
import net.minecraft.core.Holder;
import net.minecraft.world.level.levelgen.feature.ConfiguredFeature;
import net.minecraft.world.level.levelgen.feature.configurations.FeatureConfiguration;

public record PortSearchConfiguration(
    Holder<ConfiguredFeature<?, ?>> feature,
    List<Integer> min,
    List<Integer> max,
    Direction searchAxis,
    int requiredSuccesses
) implements FeatureConfiguration {
    private static final Codec<List<Integer>> VECTOR_CODEC = Codec.intRange(-512, 512).listOf().flatXmap(
        PortSearchConfiguration::validateVector,
        PortSearchConfiguration::validateVector
    );

    public static final Codec<PortSearchConfiguration> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        ConfiguredFeature.CODEC.fieldOf("feature").forGetter(PortSearchConfiguration::feature),
        VECTOR_CODEC.fieldOf("min").forGetter(PortSearchConfiguration::min),
        VECTOR_CODEC.fieldOf("max").forGetter(PortSearchConfiguration::max),
        Direction.CODEC.fieldOf("search_axis").forGetter(PortSearchConfiguration::searchAxis),
        Codec.intRange(1, 100000).optionalFieldOf("required_successes", 1).forGetter(PortSearchConfiguration::requiredSuccesses)
    ).apply(instance, PortSearchConfiguration::new));

    private static DataResult<List<Integer>> validateVector(List<Integer> values) {
        return values.size() == 3
            ? DataResult.success(List.copyOf(values))
            : DataResult.error(() -> "A search volume vector must contain exactly three coordinates");
    }
}
