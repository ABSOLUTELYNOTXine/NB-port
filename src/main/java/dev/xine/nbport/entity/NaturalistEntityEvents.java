package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.registry.GeneratedNaturalistEntities;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraftforge.event.entity.EntityAttributeCreationEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

@Mod.EventBusSubscriber(modid = NBPort.MOD_ID, bus = Mod.EventBusSubscriber.Bus.MOD)
public final class NaturalistEntityEvents {
    @SubscribeEvent
    public static void registerAttributes(EntityAttributeCreationEvent event) {
        GeneratedNaturalistEntities.types().forEach((id, type) -> {
            NaturalistMobDefinition definition = GeneratedNaturalistEntities.definition(id);
            var attributes = NaturalistMob.createAttributes(definition).build();
            if (definition.flying()) {
                if (!attributes.hasAttribute(Attributes.FLYING_SPEED)) {
                    throw new IllegalStateException(
                        "Flying Naturalist entity " + id + " is missing minecraft:generic.flying_speed"
                    );
                }
                double flyingSpeed = attributes.getBaseValue(Attributes.FLYING_SPEED);
                if (!Double.isFinite(flyingSpeed) || flyingSpeed <= 0.0D) {
                    throw new IllegalStateException(
                        "Flying Naturalist entity " + id + " has invalid flying speed " + flyingSpeed
                    );
                }
            }
            event.put(type.get(), attributes);
        });
    }

    private NaturalistEntityEvents() {}
}
