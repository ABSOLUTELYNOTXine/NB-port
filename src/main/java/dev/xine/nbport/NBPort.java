package dev.xine.nbport;

import dev.xine.nbport.registry.GeneratedContent;
import dev.xine.nbport.registry.PortFeatures;
import dev.xine.nbport.registry.GeneratedNaturalistEntities;
import dev.xine.nbport.registry.GeneratedNaturalistSounds;
import dev.xine.nbport.placement.PortPlacementModifiers;
import dev.xine.nbport.worldgen.NaturalistRegion;
import dev.xine.nbport.worldgen.NaturalistSurfaceRules;
import net.minecraft.resources.ResourceLocation;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.event.lifecycle.FMLCommonSetupEvent;
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext;
import terrablender.api.Regions;
import terrablender.api.SurfaceRuleManager;

@Mod(NBPort.MOD_ID)
public final class NBPort {
    public static final String MOD_ID = "nbport";

    public NBPort() {
        IEventBus modBus = FMLJavaModLoadingContext.get().getModEventBus();
        GeneratedContent.register(modBus);
        GeneratedNaturalistEntities.register(modBus);
        GeneratedNaturalistSounds.register(modBus);
        PortFeatures.register(modBus);
        PortPlacementModifiers.register(modBus);
        modBus.addListener(this::commonSetup);
    }

    private void commonSetup(final FMLCommonSetupEvent event) {
        event.enqueueWork(() -> {
            Regions.register(new NaturalistRegion(new ResourceLocation(MOD_ID, "overworld"), 5));
            SurfaceRuleManager.addSurfaceRules(
                SurfaceRuleManager.RuleCategory.OVERWORLD,
                MOD_ID,
                NaturalistSurfaceRules.makeRules()
            );
        });
    }
}
