package dev.xine.nbport.feature;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ServerLevelAccessor;
import net.minecraft.world.level.WorldGenLevel;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraft.world.level.levelgen.feature.FeaturePlaceContext;
import net.minecraft.world.level.levelgen.structure.templatesystem.StructurePlaceSettings;
import net.minecraft.world.level.levelgen.structure.templatesystem.StructureTemplate;
import net.minecraft.world.level.levelgen.structure.templatesystem.StructureTemplateManager;
import net.minecraft.world.level.block.Mirror;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.util.RandomSource;
import net.minecraft.core.Vec3i;

public final class StructureTemplateFeature extends Feature<StructureTemplateConfiguration> {
    public StructureTemplateFeature() {
        super(StructureTemplateConfiguration.CODEC);
    }

    @Override
    public boolean place(FeaturePlaceContext<StructureTemplateConfiguration> context) {
        StructureTemplateConfiguration configuration = context.config();
        WorldGenLevel world = context.level();
        ServerLevel serverLevel = world.getLevel();
        StructureTemplateManager manager = serverLevel.getStructureManager();
        Optional<StructureTemplate> optional = manager.get(configuration.template());
        if (optional.isEmpty()) {
            return false;
        }

        StructureTemplate template = optional.get();
        Rotation rotation = chooseRotation(configuration.facingDirection(), context.random());
        Vec3i rotatedSize = template.getSize(rotation);
        int groundLevel = Math.max(0, Math.min(configuration.groundLevel(), template.getSize().getY() - 1));
        BlockPos initial = context.origin().below(groundLevel);
        StructurePlaceSettings settings = new StructurePlaceSettings()
            .setMirror(Mirror.NONE)
            .setRotation(rotation)
            .setIgnoreEntities(false)
            .setFinalizeEntities(true)
            .setKeepLiquids(true)
            .setKnownShape(false)
            .setRandom(context.random());

        if (configuration.rotateAroundCenter()) {
            Vec3i originalSize = template.getSize();
            settings.setRotationPivot(new BlockPos(originalSize.getX() / 2, 0, originalSize.getZ() / 2));
        }

        List<BlockPos> candidates = candidatePositions(initial, configuration.adjustmentRadius());
        for (BlockPos candidate : candidates) {
            if (!satisfiesConstraints(world, template, candidate, rotatedSize, groundLevel, configuration, settings)) {
                continue;
            }
            return template.placeInWorld(world, candidate, candidate, settings, context.random(), 3);
        }
        return false;
    }

    private static Rotation chooseRotation(String facing, RandomSource random) {
        if ("north".equals(facing)) {
            return Rotation.CLOCKWISE_180;
        }
        if ("east".equals(facing)) {
            return Rotation.COUNTERCLOCKWISE_90;
        }
        if ("west".equals(facing)) {
            return Rotation.CLOCKWISE_90;
        }
        if ("south".equals(facing)) {
            return Rotation.NONE;
        }
        return switch (random.nextInt(4)) {
            case 0 -> Rotation.NONE;
            case 1 -> Rotation.CLOCKWISE_90;
            case 2 -> Rotation.CLOCKWISE_180;
            default -> Rotation.COUNTERCLOCKWISE_90;
        };
    }

    private static List<BlockPos> candidatePositions(BlockPos origin, int radius) {
        int boundedRadius = Math.max(0, Math.min(radius, 16));
        List<BlockPos> positions = new ArrayList<>();
        for (int x = -boundedRadius; x <= boundedRadius; x++) {
            for (int z = -boundedRadius; z <= boundedRadius; z++) {
                if (x * x + z * z <= boundedRadius * boundedRadius) {
                    positions.add(origin.offset(x, 0, z));
                }
            }
        }
        positions.sort(Comparator
            .comparingInt((BlockPos pos) -> squaredDistance(pos, origin))
            .thenComparingInt(BlockPos::getX)
            .thenComparingInt(BlockPos::getZ));
        return positions;
    }

    private static int squaredDistance(BlockPos first, BlockPos second) {
        int x = first.getX() - second.getX();
        int z = first.getZ() - second.getZ();
        return x * x + z * z;
    }

    private static boolean satisfiesConstraints(
        WorldGenLevel world,
        StructureTemplate template,
        BlockPos origin,
        Vec3i size,
        int groundLevel,
        StructureTemplateConfiguration configuration,
        StructurePlaceSettings settings
    ) {
        if (configuration.grounded() && !isGrounded(world, origin, size, groundLevel)) {
            return false;
        }
        if (configuration.unburied() && !isUnburied(world, origin, size)) {
            return false;
        }
        if (configuration.leveled() && !isLeveled(world, origin, size, groundLevel, configuration.maxSteepness())) {
            return false;
        }
        if (configuration.blockIntersectionEnabled()
                && !isIntersectionAllowed(world, template, origin, configuration, settings)) {
            return false;
        }
        return true;
    }

    private static boolean isGrounded(WorldGenLevel world, BlockPos origin, Vec3i size, int groundLevel) {
        int supportingBlocks = 0;
        int checkedBlocks = 0;
        int y = origin.getY() + groundLevel - 1;
        for (int x = 0; x < size.getX(); x++) {
            for (int z = 0; z < size.getZ(); z++) {
                BlockPos position = new BlockPos(origin.getX() + x, y, origin.getZ() + z);
                checkedBlocks++;
                if (world.getBlockState(position).isFaceSturdy(world, position, Direction.UP)) {
                    supportingBlocks++;
                }
            }
        }
        return checkedBlocks > 0 && supportingBlocks > 0;
    }

    private static boolean isUnburied(WorldGenLevel world, BlockPos origin, Vec3i size) {
        int y = origin.getY() + size.getY();
        for (int x = 0; x < size.getX(); x++) {
            for (int z = 0; z < size.getZ(); z++) {
                if (!world.getBlockState(new BlockPos(origin.getX() + x, y, origin.getZ() + z)).isAir()) {
                    return false;
                }
            }
        }
        return true;
    }

    private static boolean isLeveled(WorldGenLevel world, BlockPos origin, Vec3i size, int groundLevel, int maxSteepness) {
        int boundedSteepness = Math.max(0, Math.min(maxSteepness, 8));
        int expectedGroundY = origin.getY() + groundLevel - 1;
        int middleX = origin.getX() + Math.max(0, size.getX() - 1) / 2;
        int middleZ = origin.getZ() + Math.max(0, size.getZ() - 1) / 2;
        int[][] samples = {
            {middleX, origin.getZ()},
            {middleX, origin.getZ() + Math.max(0, size.getZ() - 1)},
            {origin.getX(), middleZ},
            {origin.getX() + Math.max(0, size.getX() - 1), middleZ}
        };

        for (int[] sample : samples) {
            int surfaceY = world.getHeight(Heightmap.Types.WORLD_SURFACE_WG, sample[0], sample[1]) - 1;
            BlockPos surfacePosition = new BlockPos(sample[0], surfaceY, sample[1]);
            BlockState surfaceState = world.getBlockState(surfacePosition);
            BlockState aboveState = world.getBlockState(surfacePosition.above());
            if (!surfaceState.blocksMotion() || aboveState.blocksMotion()) {
                return false;
            }
            if (Math.abs(surfaceY - expectedGroundY) > boundedSteepness) {
                return false;
            }
        }
        return true;
    }

    private static boolean isIntersectionAllowed(
        WorldGenLevel world,
        StructureTemplate template,
        BlockPos origin,
        StructureTemplateConfiguration configuration,
        StructurePlaceSettings settings
    ) {
        Set<String> allowed = new HashSet<>(configuration.blockAllowlist());
        if (allowed.isEmpty()) {
            return false;
        }

        CompoundTag savedTemplate = template.save(new CompoundTag());
        ListTag palette = savedTemplate.getList("palette", Tag.TAG_COMPOUND);
        ListTag blocks = savedTemplate.getList("blocks", Tag.TAG_COMPOUND);
        if (palette.isEmpty()) {
            return false;
        }

        boolean[] motionBlockingPalette = new boolean[palette.size()];
        for (int index = 0; index < palette.size(); index++) {
            BlockState templateState = readPaletteState(palette.getCompound(index));
            motionBlockingPalette[index] = templateState.blocksMotion();
        }

        for (int index = 0; index < blocks.size(); index++) {
            CompoundTag block = blocks.getCompound(index);
            int paletteIndex = block.getInt("state");
            if (paletteIndex < 0 || paletteIndex >= palette.size()) {
                return false;
            }
            if (configuration.onlyCheckMotionBlockingBlocks() && !motionBlockingPalette[paletteIndex]) {
                continue;
            }

            ListTag positionTag = block.getList("pos", Tag.TAG_INT);
            if (positionTag.size() != 3) {
                return false;
            }
            BlockPos localPosition = new BlockPos(
                positionTag.getInt(0),
                positionTag.getInt(1),
                positionTag.getInt(2)
            );
            BlockPos transformedPosition = StructureTemplate.calculateRelativePosition(settings, localPosition);
            BlockPos worldPosition = origin.offset(transformedPosition);
            BlockState existing = world.getBlockState(worldPosition);
            ResourceLocation blockId = BuiltInRegistries.BLOCK.getKey(existing.getBlock());
            if (blockId == null || !allowed.contains(blockId.toString())) {
                return false;
            }
        }
        return true;
    }

    private static BlockState readPaletteState(CompoundTag paletteEntry) {
        ResourceLocation blockId = ResourceLocation.tryParse(paletteEntry.getString("Name"));
        if (blockId == null) {
            return Blocks.AIR.defaultBlockState();
        }

        Block block = BuiltInRegistries.BLOCK.get(blockId);
        BlockState state = block.defaultBlockState();
        CompoundTag properties = paletteEntry.getCompound("Properties");
        for (String propertyName : properties.getAllKeys()) {
            Property<?> property = state.getBlock().getStateDefinition().getProperty(propertyName);
            if (property != null) {
                state = applyProperty(state, property, properties.getString(propertyName));
            }
        }
        return state;
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private static BlockState applyProperty(BlockState state, Property property, String value) {
        Optional parsedValue = property.getValue(value);
        if (parsedValue.isEmpty()) {
            return state;
        }
        return state.setValue(property, (Comparable) parsedValue.get());
    }
}
