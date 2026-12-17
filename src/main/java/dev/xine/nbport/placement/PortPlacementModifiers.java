package dev.xine.nbport.placement;

import dev.xine.nbport.NBPort;
import net.minecraft.core.registries.Registries;
import net.minecraft.world.level.levelgen.placement.PlacementModifierType;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.RegistryObject;

public final class PortPlacementModifiers {
    private static final DeferredRegister<PlacementModifierType<?>> TYPES =
        DeferredRegister.create(Registries.PLACEMENT_MODIFIER_TYPE, NBPort.MOD_ID);

    public static final RegistryObject<PlacementModifierType<PortRandomChancePlacement>> RANDOM_CHANCE =
        TYPES.register("random_chance", () -> () -> PortRandomChancePlacement.CODEC);

    public static final RegistryObject<PlacementModifierType<PortEnvironmentScanPlacement>> ENVIRONMENT_SCAN =
        TYPES.register("environment_scan", () -> () -> PortEnvironmentScanPlacement.CODEC);

    public static final RegistryObject<PlacementModifierType<PortBedrockScatterPlacement>> BEDROCK_SCATTER =
        TYPES.register("bedrock_scatter", () -> () -> PortBedrockScatterPlacement.CODEC);

    private PortPlacementModifiers() {
    }

    public static void register(IEventBus modBus) {
        TYPES.register(modBus);
    }
}
