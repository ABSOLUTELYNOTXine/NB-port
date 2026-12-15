package dev.xine.nbport.feature;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.levelgen.feature.configurations.FeatureConfiguration;

public record StructureTemplateConfiguration(
    ResourceLocation template,
    String facingDirection,
    int adjustmentRadius,
    int groundLevel,
    boolean rotateAroundCenter,
    boolean grounded,
    boolean unburied,
    boolean leveled,
    int maxSteepness,
    boolean blockIntersectionEnabled,
    List<String> blockAllowlist,
    boolean onlyCheckMotionBlockingBlocks
) implements FeatureConfiguration {
    public static final Codec<StructureTemplateConfiguration> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        ResourceLocation.CODEC.fieldOf("template").forGetter(StructureTemplateConfiguration::template),
        Codec.STRING.optionalFieldOf("facing_direction", "random").forGetter(StructureTemplateConfiguration::facingDirection),
        Codec.INT.optionalFieldOf("adjustment_radius", 0).forGetter(StructureTemplateConfiguration::adjustmentRadius),
        Codec.INT.optionalFieldOf("ground_level", 0).forGetter(StructureTemplateConfiguration::groundLevel),
        Codec.BOOL.optionalFieldOf("rotate_around_center", false).forGetter(StructureTemplateConfiguration::rotateAroundCenter),
        Codec.BOOL.optionalFieldOf("grounded", false).forGetter(StructureTemplateConfiguration::grounded),
        Codec.BOOL.optionalFieldOf("unburied", false).forGetter(StructureTemplateConfiguration::unburied),
        Codec.BOOL.optionalFieldOf("leveled", false).forGetter(StructureTemplateConfiguration::leveled),
        Codec.INT.optionalFieldOf("max_steepness", 2).forGetter(StructureTemplateConfiguration::maxSteepness),
        Codec.BOOL.optionalFieldOf("block_intersection_enabled", false).forGetter(StructureTemplateConfiguration::blockIntersectionEnabled),
        Codec.STRING.listOf().optionalFieldOf("block_allowlist", List.of()).forGetter(StructureTemplateConfiguration::blockAllowlist),
        Codec.BOOL.optionalFieldOf("only_check_motion_blocking_blocks", true).forGetter(StructureTemplateConfiguration::onlyCheckMotionBlockingBlocks)
    ).apply(instance, StructureTemplateConfiguration::new));
}
