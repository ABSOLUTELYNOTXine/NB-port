package dev.xine.nbport.placement;

import dev.xine.nbport.NBPort;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.levelgen.placement.PlacementModifierType;

public final class PortPlacementModifiers {
    public static final PlacementModifierType<PortRandomChancePlacement> RANDOM_CHANCE = Registry.register(
        BuiltInRegistries.PLACEMENT_MODIFIER_TYPE,
        new ResourceLocation(NBPort.MOD_ID, "random_chance"),
        () -> PortRandomChancePlacement.CODEC
    );

    public static final PlacementModifierType<PortEnvironmentScanPlacement> ENVIRONMENT_SCAN = Registry.register(
        BuiltInRegistries.PLACEMENT_MODIFIER_TYPE,
        new ResourceLocation(NBPort.MOD_ID, "environment_scan"),
        () -> PortEnvironmentScanPlacement.CODEC
    );
    public static final PlacementModifierType<PortBedrockScatterPlacement> BEDROCK_SCATTER = Registry.register(
        BuiltInRegistries.PLACEMENT_MODIFIER_TYPE,
        new ResourceLocation(NBPort.MOD_ID, "bedrock_scatter"),
        () -> PortBedrockScatterPlacement.CODEC
    );

    private PortPlacementModifiers() {
    }

    public static void register() {
    }
}
