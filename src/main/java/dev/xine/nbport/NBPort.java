package dev.xine.nbport;

import dev.xine.nbport.registry.GeneratedContent;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext;

@Mod(NBPort.MOD_ID)
public final class NBPort {
    public static final String MOD_ID = "nbport";

    public NBPort() {
        IEventBus modBus = FMLJavaModLoadingContext.get().getModEventBus();
        GeneratedContent.register(modBus);
    }
}
