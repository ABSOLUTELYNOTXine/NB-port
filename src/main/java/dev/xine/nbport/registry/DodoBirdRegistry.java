package dev.xine.nbport.registry;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.entity.DodoBirdEntity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;
import net.minecraft.world.item.Item;
import net.minecraftforge.common.ForgeSpawnEggItem;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.RegistryObject;

public final class DodoBirdRegistry {
    private static final DeferredRegister<EntityType<?>> ENTITY_TYPES =
        DeferredRegister.create(ForgeRegistries.ENTITY_TYPES, NBPort.MOD_ID);
    private static final DeferredRegister<Item> ITEMS =
        DeferredRegister.create(ForgeRegistries.ITEMS, NBPort.MOD_ID);

    public static final RegistryObject<EntityType<DodoBirdEntity>> DODO_BIRD =
        ENTITY_TYPES.register("dodo_bird", () -> EntityType.Builder
            .of(DodoBirdEntity::new, MobCategory.CREATURE)
            .sized(0.6F, 1.0F)
            .clientTrackingRange(8)
            .build("dodo_bird"));

    public static final RegistryObject<Item> DODO_BIRD_SPAWN_EGG =
        ITEMS.register("dodo_bird_spawn_egg", () -> new ForgeSpawnEggItem(
            DODO_BIRD,
            0x6B4C36,
            0xD8B46A,
            new Item.Properties()
        ));

    public static void register(IEventBus modBus) {
        ENTITY_TYPES.register(modBus);
        ITEMS.register(modBus);
    }

    private DodoBirdRegistry() {
    }
}
