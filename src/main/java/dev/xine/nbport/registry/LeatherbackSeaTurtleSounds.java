package dev.xine.nbport.registry;
import dev.xine.nbport.NBPort;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.sounds.SoundEvent;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.RegistryObject;
public final class LeatherbackSeaTurtleSounds {
    private static final DeferredRegister<SoundEvent> SOUND_EVENTS = DeferredRegister.create(ForgeRegistries.SOUND_EVENTS, NBPort.MOD_ID);
    public static final RegistryObject<SoundEvent> IDLE = register("mob.leatherback_sea_turtle.idle");
    public static final RegistryObject<SoundEvent> HURT = register("mob.leatherback_sea_turtle.hurt");
    public static final RegistryObject<SoundEvent> DEATH = register("mob.leatherback_sea_turtle.death");
    public static final RegistryObject<SoundEvent> WALK = register("mob.leatherback_sea_turtle.walk");
    private static RegistryObject<SoundEvent> register(String name) {
        return SOUND_EVENTS.register(name, () -> SoundEvent.createVariableRangeEvent(new ResourceLocation(NBPort.MOD_ID, name)));
    }
    public static void register(IEventBus modBus) { SOUND_EVENTS.register(modBus); }
    private LeatherbackSeaTurtleSounds() {}
}
