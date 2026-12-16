package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.RegistryObject;

public final class PortEntities {
    private static final DeferredRegister<EntityType<?>> ENTITIES =
        DeferredRegister.create(ForgeRegistries.ENTITY_TYPES, NBPort.MOD_ID);

    public static final RegistryObject<EntityType<LeafPileEntity>> LEAF_PILE =
        ENTITIES.register("leaf_pile_entity", () -> EntityType.Builder
            .of(LeafPileEntity::new, MobCategory.MISC)
            .sized(0.01F, 0.01F)
            .clientTrackingRange(32)
            .updateInterval(1)
            .build("leaf_pile_entity"));

    private PortEntities() {
    }

    public static void register(IEventBus modBus) {
        ENTITIES.register(modBus);
    }
}
