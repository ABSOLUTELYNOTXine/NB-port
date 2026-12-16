package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.registry.GeneratedNaturalistEntities;
import net.minecraftforge.event.entity.EntityAttributeCreationEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

@Mod.EventBusSubscriber(modid = NBPort.MOD_ID, bus = Mod.EventBusSubscriber.Bus.MOD)
public final class NaturalistEntityEvents {
    @SubscribeEvent
    public static void registerAttributes(EntityAttributeCreationEvent event) {
        GeneratedNaturalistEntities.types().forEach((id, type) ->
            event.put(type.get(), NaturalistMob.createAttributes(GeneratedNaturalistEntities.definition(id)).build())
        );
    }

    private NaturalistEntityEvents() {}
}
