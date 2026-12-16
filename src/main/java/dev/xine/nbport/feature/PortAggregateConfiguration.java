package dev.xine.nbport.feature;

import com.mojang.serialization.Codec;
import com.mojang.serialization.DataResult;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import net.minecraft.world.level.levelgen.feature.configurations.FeatureConfiguration;
import net.minecraft.world.level.levelgen.placement.PlacedFeature;

public record PortAggregateConfiguration(List<PlacedFeature> features, String earlyOut)
    implements FeatureConfiguration {

    public static final Codec<PortAggregateConfiguration> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        PlacedFeature.DIRECT_CODEC.listOf().fieldOf("features").forGetter(PortAggregateConfiguration::features),
        Codec.STRING.flatXmap(
            PortAggregateConfiguration::validateEarlyOut,
            PortAggregateConfiguration::validateEarlyOut
        ).optionalFieldOf("early_out", "none").forGetter(PortAggregateConfiguration::earlyOut)
    ).apply(instance, PortAggregateConfiguration::new));

    private static DataResult<String> validateEarlyOut(String value) {
        return switch (value) {
            case "none", "first_failure", "first_success" -> DataResult.success(value);
            default -> DataResult.error(() -> "Unsupported aggregate early_out mode: " + value);
        };
    }

    public PortAggregateConfiguration {
        features = List.copyOf(features);
    }
}
