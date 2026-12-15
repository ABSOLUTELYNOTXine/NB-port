package dev.xine.nbport.registry;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.feature.StructureTemplateConfiguration;
import dev.xine.nbport.feature.PortSearchConfiguration;
import dev.xine.nbport.feature.PortSearchFeature;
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

    private PortFeatures() {
    }

    public static void register(IEventBus modBus) {
        FEATURES.register(modBus);
    }
}
