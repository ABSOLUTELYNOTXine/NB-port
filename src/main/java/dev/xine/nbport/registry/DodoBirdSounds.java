package dev.xine.nbport.registry;

import dev.xine.nbport.NBPort;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.sounds.SoundEvent;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.RegistryObject;

public final class DodoBirdSounds {
    private static final DeferredRegister<SoundEvent> SOUND_EVENTS =
        DeferredRegister.create(ForgeRegistries.SOUND_EVENTS, NBPort.MOD_ID);

    public static final RegistryObject<SoundEvent> IDLE = register("mob.dodo_bird.idle");
    public static final RegistryObject<SoundEvent> HURT = register("mob.dodo_bird.hurt");
    public static final RegistryObject<SoundEvent> DEATH = register("mob.dodo_bird.death");

    private static RegistryObject<SoundEvent> register(String name) {
        return SOUND_EVENTS.register(name, () ->
            SoundEvent.createVariableRangeEvent(new ResourceLocation(NBPort.MOD_ID, name)));
    }

    public static void register(IEventBus modBus) {
        SOUND_EVENTS.register(modBus);
    }

    private DodoBirdSounds() {
    }
}
