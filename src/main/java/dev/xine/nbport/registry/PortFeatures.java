package dev.xine.nbport.registry;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.feature.PortAggregateConfiguration;
import dev.xine.nbport.feature.PortAggregateFeature;
import dev.xine.nbport.feature.PortLargeOreFeature;
import dev.xine.nbport.feature.PortSearchConfiguration;
import dev.xine.nbport.feature.PortSearchFeature;
import dev.xine.nbport.feature.PortSequenceConfiguration;
import dev.xine.nbport.feature.PortSequenceFeature;
import dev.xine.nbport.feature.PortSingleBlockConfiguration;
import dev.xine.nbport.feature.PortSingleBlockFeature;
import dev.xine.nbport.feature.PortWeightedRandomConfiguration;
import dev.xine.nbport.feature.PortWeightedRandomFeature;
import dev.xine.nbport.feature.StructureTemplateConfiguration;
import dev.xine.nbport.feature.StructureTemplateFeature;
import net.minecraft.core.registries.Registries;
import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.RegistryObject;

public final class PortFeatures {
    private static final DeferredRegister<Feature<?>> FEATURES =
        DeferredRegister.create(Registries.FEATURE, NBPort.MOD_ID);

    public static final RegistryObject<Feature<StructureTemplateConfiguration>> STRUCTURE_TEMPLATE =
        FEATURES.register("structure_template", StructureTemplateFeature::new);

    public static final RegistryObject<Feature<PortSearchConfiguration>> SEARCH_FEATURE =
        FEATURES.register("search_feature", PortSearchFeature::new);

    public static final RegistryObject<Feature<PortAggregateConfiguration>> AGGREGATE_FEATURE =
        FEATURES.register("aggregate_feature", PortAggregateFeature::new);

    public static final RegistryObject<Feature<PortWeightedRandomConfiguration>> WEIGHTED_RANDOM_FEATURE =
        FEATURES.register("weighted_random_feature", PortWeightedRandomFeature::new);

    public static final RegistryObject<Feature<PortSingleBlockConfiguration>> SINGLE_BLOCK =
        FEATURES.register("single_block", PortSingleBlockFeature::new);

    public static final RegistryObject<Feature<PortSequenceConfiguration>> SEQUENCE_FEATURE =
        FEATURES.register("sequence_feature", PortSequenceFeature::new);

    public static final RegistryObject<Feature<PortLargeOreFeature.Configuration>> LARGE_ORE =
        FEATURES.register("large_ore", PortLargeOreFeature::new);

    private PortFeatures() {
    }

    public static void register(IEventBus modBus) {
        FEATURES.register(modBus);
    }
}
