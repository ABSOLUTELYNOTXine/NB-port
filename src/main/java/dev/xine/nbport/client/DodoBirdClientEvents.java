package dev.xine.nbport.client;
import dev.xine.nbport.NBPort;
import dev.xine.nbport.registry.DodoBirdRegistry;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.client.event.EntityRenderersEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;
@Mod.EventBusSubscriber(modid = NBPort.MOD_ID, bus = Mod.EventBusSubscriber.Bus.MOD, value = Dist.CLIENT)
public final class DodoBirdClientEvents {
    @SubscribeEvent
    public static void registerRenderers(EntityRenderersEvent.RegisterRenderers event) {
        event.registerEntityRenderer(DodoBirdRegistry.DODO_BIRD.get(), DodoBirdRenderer::new);
        event.registerEntityRenderer(DodoBirdRegistry.LEATHERBACK_SEA_TURTLE.get(), LeatherbackSeaTurtleRenderer::new);
    }
    private DodoBirdClientEvents() {}
}
