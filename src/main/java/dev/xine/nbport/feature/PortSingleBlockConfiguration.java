package dev.xine.nbport.feature;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.levelgen.feature.configurations.FeatureConfiguration;
import net.minecraft.world.level.levelgen.feature.stateproviders.BlockStateProvider;

public record PortSingleBlockConfiguration(
    BlockStateProvider toPlace,
    List<Block> mayReplace,
    boolean enforcePlacementRules,
    boolean enforceSurvivabilityRules,
    boolean randomizeRotation
) implements FeatureConfiguration {

    public static final Codec<PortSingleBlockConfiguration> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        BlockStateProvider.CODEC.fieldOf("to_place").forGetter(PortSingleBlockConfiguration::toPlace),
        BuiltInRegistries.BLOCK.byNameCodec().listOf().optionalFieldOf("may_replace", List.of())
            .forGetter(PortSingleBlockConfiguration::mayReplace),
        Codec.BOOL.optionalFieldOf("enforce_placement_rules", true)
            .forGetter(PortSingleBlockConfiguration::enforcePlacementRules),
        Codec.BOOL.optionalFieldOf("enforce_survivability_rules", true)
            .forGetter(PortSingleBlockConfiguration::enforceSurvivabilityRules),
        Codec.BOOL.optionalFieldOf("randomize_rotation", false)
            .forGetter(PortSingleBlockConfiguration::randomizeRotation)
    ).apply(instance, PortSingleBlockConfiguration::new));

    public PortSingleBlockConfiguration {
        mayReplace = List.copyOf(mayReplace);
    }
}
