package dev.xine.nbport.feature;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.levelgen.feature.configurations.FeatureConfiguration;
import net.minecraft.world.level.levelgen.feature.stateproviders.BlockStateProvider;

public record PortSingleBlockConfiguration(
    BlockStateProvider toPlace,
    List<Block> mayReplace,
    Map<String, List<AttachmentBlock>> mayAttachTo,
    List<AttachmentBlock> sideBlocks,
    boolean autoRotate,
    int minSidesMustAttach,
    boolean enforcePlacementRules,
    boolean enforceSurvivabilityRules,
    boolean randomizeRotation
) implements FeatureConfiguration {

    public record AttachmentBlock(Block block, Map<String, String> states) {
        public static final Codec<AttachmentBlock> CODEC = RecordCodecBuilder.create(instance -> instance.group(
            BuiltInRegistries.BLOCK.byNameCodec().fieldOf("block").forGetter(AttachmentBlock::block),
            Codec.unboundedMap(Codec.STRING, Codec.STRING).optionalFieldOf("states", Map.of())
                .forGetter(AttachmentBlock::states)
        ).apply(instance, AttachmentBlock::new));

        public AttachmentBlock {
            states = Map.copyOf(states);
        }
    }

    public static final Codec<PortSingleBlockConfiguration> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        BlockStateProvider.CODEC.fieldOf("to_place").forGetter(PortSingleBlockConfiguration::toPlace),
        BuiltInRegistries.BLOCK.byNameCodec().listOf().optionalFieldOf("may_replace", List.of())
            .forGetter(PortSingleBlockConfiguration::mayReplace),
        Codec.unboundedMap(
            Codec.STRING,
            AttachmentBlock.CODEC.listOf()
        ).optionalFieldOf("may_attach_to", Map.of()).forGetter(PortSingleBlockConfiguration::mayAttachTo),
        AttachmentBlock.CODEC.listOf().optionalFieldOf("side_blocks", List.of())
            .forGetter(PortSingleBlockConfiguration::sideBlocks),
        Codec.BOOL.optionalFieldOf("auto_rotate", false).forGetter(PortSingleBlockConfiguration::autoRotate),
        Codec.intRange(0, 6).optionalFieldOf("min_sides_must_attach", 0)
            .forGetter(PortSingleBlockConfiguration::minSidesMustAttach),
        Codec.BOOL.optionalFieldOf("enforce_placement_rules", true)
            .forGetter(PortSingleBlockConfiguration::enforcePlacementRules),
        Codec.BOOL.optionalFieldOf("enforce_survivability_rules", true)
            .forGetter(PortSingleBlockConfiguration::enforceSurvivabilityRules),
        Codec.BOOL.optionalFieldOf("randomize_rotation", false)
            .forGetter(PortSingleBlockConfiguration::randomizeRotation)
    ).apply(instance, PortSingleBlockConfiguration::new));

    public PortSingleBlockConfiguration {
        mayReplace = List.copyOf(mayReplace);
        mayAttachTo = mayAttachTo.entrySet().stream().collect(
            Collectors.toUnmodifiableMap(
                Map.Entry::getKey,
                entry -> List.copyOf(entry.getValue())
            )
        );
        sideBlocks = List.copyOf(sideBlocks);
    }
}
