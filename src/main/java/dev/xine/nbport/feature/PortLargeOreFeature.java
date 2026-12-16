package dev.xine.nbport.feature;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraft.world.level.levelgen.feature.FeaturePlaceContext;
import net.minecraft.world.level.levelgen.feature.OreFeature;
import net.minecraft.world.level.levelgen.feature.configurations.FeatureConfiguration;
import net.minecraft.world.level.levelgen.feature.configurations.OreConfiguration;

public final class PortLargeOreFeature extends Feature<PortLargeOreFeature.Configuration> {
    public record Configuration(
        List<OreConfiguration.TargetBlockState> targets,
        int size,
        float discardChanceOnAirExposure
    ) implements FeatureConfiguration {
        public static final Codec<Configuration> CODEC = RecordCodecBuilder.create(instance -> instance.group(
            OreConfiguration.TargetBlockState.CODEC.listOf().fieldOf("targets").forGetter(Configuration::targets),
            Codec.intRange(65, 256).fieldOf("size").forGetter(Configuration::size),
            Codec.floatRange(0.0F, 1.0F).optionalFieldOf("discard_chance_on_air_exposure", 0.0F)
                .forGetter(Configuration::discardChanceOnAirExposure)
        ).apply(instance, Configuration::new));

        public Configuration {
            targets = List.copyOf(targets);
        }
    }

    private static final OreFeature VANILLA_ORE = new OreFeature(OreConfiguration.CODEC);

    public PortLargeOreFeature() {
        super(Configuration.CODEC);
    }

    @Override
    public boolean place(FeaturePlaceContext<Configuration> context) {
        Configuration source = context.config();
        OreConfiguration configuration = new OreConfiguration(
            source.targets(),
            source.size(),
            source.discardChanceOnAirExposure()
        );
        FeaturePlaceContext<OreConfiguration> vanillaContext = new FeaturePlaceContext<>(
            context.topFeature(),
            context.level(),
            context.chunkGenerator(),
            context.random(),
            context.origin(),
            configuration
        );
        return VANILLA_ORE.place(vanillaContext);
    }
}
