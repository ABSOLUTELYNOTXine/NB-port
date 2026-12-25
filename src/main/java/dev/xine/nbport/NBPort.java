package dev.xine.nbport;
import dev.xine.nbport.registry.DodoBirdRegistry;
import dev.xine.nbport.registry.DodoBirdSounds;
import dev.xine.nbport.registry.LeatherbackSeaTurtleSounds;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext;
@Mod(NBPort.MOD_ID)
public final class NBPort {
    public static final String MOD_ID = "nbport";
    public NBPort() {
        IEventBus modBus = FMLJavaModLoadingContext.get().getModEventBus();
        DodoBirdRegistry.register(modBus);
        DodoBirdSounds.register(modBus);
        LeatherbackSeaTurtleSounds.register(modBus);
    }
}
