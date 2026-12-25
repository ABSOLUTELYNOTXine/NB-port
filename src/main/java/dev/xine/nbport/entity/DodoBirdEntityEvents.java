package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.registry.DodoBirdRegistry;
import net.minecraft.world.entity.SpawnPlacements;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraftforge.event.entity.EntityAttributeCreationEvent;
import net.minecraftforge.event.entity.SpawnPlacementRegisterEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

@Mod.EventBusSubscriber(modid = NBPort.MOD_ID, bus = Mod.EventBusSubscriber.Bus.MOD)
public final class DodoBirdEntityEvents {
    @SubscribeEvent
    public static void registerAttributes(EntityAttributeCreationEvent event) {
        event.put(DodoBirdRegistry.DODO_BIRD.get(), DodoBirdEntity.createAttributes().build());
        event.put(
            DodoBirdRegistry.LEATHERBACK_SEA_TURTLE.get(),
            LeatherbackSeaTurtleEntity.createAttributes().build()
        );
    }

    @SubscribeEvent
    public static void registerSpawnPlacements(SpawnPlacementRegisterEvent event) {
        event.register(
            DodoBirdRegistry.DODO_BIRD.get(),
            SpawnPlacements.Type.ON_GROUND,
            Heightmap.Types.MOTION_BLOCKING_NO_LEAVES,
            NaturalSpawnRules::canDodoSpawn,
            SpawnPlacementRegisterEvent.Operation.REPLACE
        );
        event.register(
            DodoBirdRegistry.LEATHERBACK_SEA_TURTLE.get(),
            SpawnPlacements.Type.IN_WATER,
            Heightmap.Types.OCEAN_FLOOR,
            NaturalSpawnRules::canLeatherbackSeaTurtleSpawn,
            SpawnPlacementRegisterEvent.Operation.REPLACE
        );
    }

    private DodoBirdEntityEvents() {}
}
