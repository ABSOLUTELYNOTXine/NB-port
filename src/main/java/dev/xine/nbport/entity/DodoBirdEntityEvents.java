package dev.xine.nbport.entity;
import dev.xine.nbport.NBPort;
import dev.xine.nbport.registry.DodoBirdRegistry;
import net.minecraftforge.event.entity.EntityAttributeCreationEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;
@Mod.EventBusSubscriber(modid = NBPort.MOD_ID, bus = Mod.EventBusSubscriber.Bus.MOD)
public final class DodoBirdEntityEvents {
    @SubscribeEvent
    public static void registerAttributes(EntityAttributeCreationEvent event) {
        event.put(DodoBirdRegistry.DODO_BIRD.get(), DodoBirdEntity.createAttributes().build());
        event.put(DodoBirdRegistry.LEATHERBACK_SEA_TURTLE.get(), LeatherbackSeaTurtleEntity.createAttributes().build());
    }
    private DodoBirdEntityEvents() {}
}
