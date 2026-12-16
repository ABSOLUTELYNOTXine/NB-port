package dev.xine.nbport.block;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.regex.Pattern;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.LevelReader;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.BonemealableBlock;
import net.minecraft.world.level.block.Mirror;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.IntegerProperty;
import net.minecraft.world.level.levelgen.structure.templatesystem.StructurePlaceSettings;
import net.minecraft.world.level.levelgen.structure.templatesystem.StructureTemplate;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

public class PortSaplingBlock extends PortShapeBlock implements BonemealableBlock {
    public record GrowthVariant(
        ResourceLocation featureId,
        ResourceLocation structureId,
        int offsetX,
        int offsetY,
        int offsetZ,
        int gridWidth,
        int gridDepth
    ) {
        public GrowthVariant {
            if (gridWidth < 1 || gridDepth < 1) {
                throw new IllegalArgumentException("Sapling grid dimensions must be positive");
            }
        }
    }

    private record GridSize(int width, int depth) {
    }

    private record GridOrigin(int x, int y, int z, int width, int depth) {
        private BlockPos position() {
            return new BlockPos(this.x, this.y, this.z);
        }
    }

    private static final Set<ResourceLocation> REPLACEABLE_BLOCKS = Set.of(
        new ResourceLocation("minecraft", "short_grass"),
        new ResourceLocation("minecraft", "tall_grass"),
        new ResourceLocation("minecraft", "fern"),
        new ResourceLocation("minecraft", "large_fern"),
        new ResourceLocation("minecraft", "snow"),
        new ResourceLocation("minecraft", "dead_bush")
    );

    private static final Pattern VEGETATION = Pattern.compile(
        "grass|fern|flower|petal|petunia|anemone|bluebell|primrose|coneflower|blazing_star|babys_breath|milkweed|thistle|snowflower|saxifrage|bush|mushroom|fungi|fungus|glowshroom|glow_worm|vine|ivy|roots|clover|sorrel|cattail|seagrass|kelp|wheat|sprout|weed|leaves|leaf_tuft|piled_leaves|leaf_litter|sapling|fluff|tuft|berry|moss"
    );

    private static final int RANDOM_TICK_STAGE_ODDS = 7;
    private static final int MAX_GROWTH_STAGE = 2;
    private static final float BONEMEAL_SUCCESS_CHANCE = 0.45F;
    private static final Component OBSTRUCTED_MESSAGE = Component.translatable("sf_biomes.sapling.obstructed");

    private final ResourceLocation saplingType;
    private final int defaultGridWidth;
    private final int defaultGridDepth;
    private final List<GrowthVariant> growthVariants;
    private final IntegerProperty growthStage;

    public PortSaplingBlock(
        Properties properties,
        net.minecraft.world.phys.shapes.VoxelShape collisionShape,
        net.minecraft.world.phys.shapes.VoxelShape outlineShape,
        int flammability,
        int fireSpreadSpeed,
        int lightDampening,
        boolean breaksOnLiquid,
        ResourceLocation saplingType,
        int defaultGridWidth,
        int defaultGridDepth,
        List<GrowthVariant> growthVariants,
        IntegerProperty growthStage
    ) {
        super(properties, collisionShape, outlineShape, flammability, fireSpreadSpeed, lightDampening, breaksOnLiquid);
        if (defaultGridWidth < 1 || defaultGridDepth < 1) {
            throw new IllegalArgumentException("Default sapling grid dimensions must be positive");
        }
        this.saplingType = saplingType;
        this.defaultGridWidth = defaultGridWidth;
        this.defaultGridDepth = defaultGridDepth;
        this.growthVariants = List.copyOf(growthVariants);
        this.growthStage = growthStage;
        this.registerDefaultState(this.defaultBlockState().setValue(this.growthStage, 0));
    }

    @Override
    public boolean canSurvive(BlockState state, LevelReader level, BlockPos pos) {
        return level.getBlockState(pos.below()).is(BlockTags.DIRT);
    }

    @Override
    public void randomTick(BlockState state, ServerLevel level, BlockPos pos, RandomSource random) {
        Optional<GridOrigin> origin = findGridOrigin(level, pos);
        if (origin.isEmpty() || random.nextInt(RANDOM_TICK_STAGE_ODDS) != 0) {
            return;
        }
        advanceGrowthStage(level, origin.get(), false, pos, random);
    }

    @Override
    public boolean isValidBonemealTarget(LevelReader level, BlockPos pos, BlockState state, boolean isClient) {
        return findGridOrigin(level, pos).isPresent();
    }

    @Override
    public boolean isBonemealSuccess(Level level, RandomSource random, BlockPos pos, BlockState state) {
        return random.nextFloat() < BONEMEAL_SUCCESS_CHANCE;
    }

    @Override
    public void performBonemeal(ServerLevel level, RandomSource random, BlockPos pos, BlockState state) {
        Optional<GridOrigin> origin = findGridOrigin(level, pos);
        origin.ifPresent(value -> advanceGrowthStage(level, value, true, pos, random));
    }

    private Optional<GridOrigin> findGridOrigin(LevelReader level, BlockPos blockPosition) {
        Set<GridSize> supportedSizes = new LinkedHashSet<>();
        supportedSizes.add(new GridSize(this.defaultGridWidth, this.defaultGridDepth));
        for (GrowthVariant variant : this.growthVariants) {
            supportedSizes.add(new GridSize(variant.gridWidth(), variant.gridDepth()));
        }

        List<GridSize> orderedSizes = new ArrayList<>(supportedSizes);
        orderedSizes.sort(Comparator
            .comparingInt((GridSize size) -> size.width() * size.depth())
            .reversed());

        int blockX = blockPosition.getX();
        int blockY = blockPosition.getY();
        int blockZ = blockPosition.getZ();

        for (GridSize size : orderedSizes) {
            for (int originX = blockX - size.width() + 1; originX <= blockX; originX++) {
                for (int originZ = blockZ - size.depth() + 1; originZ <= blockZ; originZ++) {
                    if (originIsFullWidthSameType(
                        level,
                        originX,
                        blockY,
                        originZ,
                        size.width(),
                        size.depth()
                    )) {
                        return Optional.of(new GridOrigin(
                            originX,
                            blockY,
                            originZ,
                            size.width(),
                            size.depth()
                        ));
                    }
                }
            }
        }
        return Optional.empty();
    }

    private boolean originIsFullWidthSameType(
        LevelReader level,
        int originX,
        int y,
        int originZ,
        int width,
        int depth
    ) {
        for (int dx = 0; dx < width; dx++) {
            for (int dz = 0; dz < depth; dz++) {
                if (level.getBlockState(new BlockPos(originX + dx, y, originZ + dz)).getBlock() != this) {
                    return false;
                }
            }
        }
        return true;
    }

    private void advanceGrowthStage(
        ServerLevel level,
        GridOrigin origin,
        boolean notify,
        BlockPos notifyPosition,
        RandomSource random
    ) {
        BlockPos originPosition = origin.position();
        BlockState originState = level.getBlockState(originPosition);
        if (originState.getBlock() != this) {
            return;
        }

        int nextStage = originState.getValue(this.growthStage) + 1;
        if (nextStage >= MAX_GROWTH_STAGE) {
            placeFeature(level, origin, notify, notifyPosition, random);
            return;
        }

        level.setBlock(originPosition, originState.setValue(this.growthStage, nextStage), 3);
    }

    private void placeFeature(
        ServerLevel level,
        GridOrigin origin,
        boolean notify,
        BlockPos notifyPosition,
        RandomSource random
    ) {
        List<GrowthVariant> matching = this.growthVariants.stream()
            .filter(variant -> variant.gridWidth() == origin.width() && variant.gridDepth() == origin.depth())
            .toList();
        if (matching.isEmpty()) {
            return;
        }

        GrowthVariant selected = matching.get(random.nextInt(matching.size()));
        Optional<StructureTemplate> templateOptional = level.getStructureManager().get(selected.structureId());
        if (templateOptional.isEmpty()) {
            if (notify) {
                notifyObstructed(level, notifyPosition);
            }
            return;
        }

        StructureTemplate template = templateOptional.get();
        BlockPos placeAt = new BlockPos(
            origin.x() - selected.offsetX(),
            origin.y() - selected.offsetY(),
            origin.z() - selected.offsetZ()
        );

        if (!hasRoomToGrow(level, template, placeAt)) {
            if (notify) {
                notifyObstructed(level, notifyPosition);
            }
            return;
        }

        Map<BlockPos, BlockState> previousStates = clearSaplingGrid(level, origin);
        StructurePlaceSettings settings = new StructurePlaceSettings()
            .setMirror(Mirror.NONE)
            .setRotation(Rotation.NONE)
            .setIgnoreEntities(false)
            .setFinalizeEntities(true)
            .setKeepLiquids(true)
            .setKnownShape(false)
            .setRandom(random);

        boolean placed = template.placeInWorld(level, placeAt, placeAt, settings, random, 3);
        if (!placed) {
            for (Map.Entry<BlockPos, BlockState> previous : previousStates.entrySet()) {
                level.setBlock(previous.getKey(), previous.getValue(), 3);
            }
            if (notify) {
                notifyObstructed(level, notifyPosition);
            }
        }
    }

    private boolean hasRoomToGrow(ServerLevel level, StructureTemplate template, BlockPos placeAt) {
        CompoundTag savedTemplate = template.save(new CompoundTag());
        ListTag palette = savedTemplate.getList("palette", Tag.TAG_COMPOUND);
        ListTag blocks = savedTemplate.getList("blocks", Tag.TAG_COMPOUND);
        if (palette.isEmpty()) {
            return false;
        }

        for (int index = 0; index < blocks.size(); index++) {
            CompoundTag block = blocks.getCompound(index);
            int paletteIndex = block.getInt("state");
            if (paletteIndex < 0 || paletteIndex >= palette.size()) {
                return false;
            }

            String blockName = palette.getCompound(paletteIndex).getString("Name");
            if ("minecraft:air".equals(blockName) || "minecraft:structure_void".equals(blockName)) {
                continue;
            }

            ListTag positionTag = block.getList("pos", Tag.TAG_INT);
            if (positionTag.size() != 3) {
                return false;
            }
            BlockPos worldPosition = placeAt.offset(
                positionTag.getInt(0),
                positionTag.getInt(1),
                positionTag.getInt(2)
            );

            if (worldPosition.getY() < level.getMinBuildHeight() || worldPosition.getY() >= level.getMaxBuildHeight()) {
                continue;
            }
            if (!level.hasChunkAt(worldPosition)) {
                return false;
            }
            if (!isReplaceable(level.getBlockState(worldPosition))) {
                return false;
            }
        }
        return true;
    }

    private boolean isReplaceable(BlockState state) {
        if (state.isAir() || !state.getFluidState().isEmpty() || state.getBlock() == this || state.is(BlockTags.DIRT)) {
            return true;
        }

        ResourceLocation blockId = BuiltInRegistries.BLOCK.getKey(state.getBlock());
        if (blockId == null) {
            return false;
        }
        if (REPLACEABLE_BLOCKS.contains(blockId)) {
            return true;
        }
        return VEGETATION.matcher(blockId.toString()).find();
    }

    private Map<BlockPos, BlockState> clearSaplingGrid(ServerLevel level, GridOrigin origin) {
        Map<BlockPos, BlockState> previousStates = new LinkedHashMap<>();
        boolean juniper = this.saplingType.getPath().equals("juniper_sapling");

        for (int dx = 0; dx < origin.width(); dx++) {
            for (int dz = 0; dz < origin.depth(); dz++) {
                BlockPos saplingPosition = new BlockPos(origin.x() + dx, origin.y(), origin.z() + dz);
                BlockState saplingState = level.getBlockState(saplingPosition);
                if (saplingState.getBlock() != this) {
                    continue;
                }
                previousStates.put(saplingPosition, saplingState);
                if (!juniper) {
                    BlockPos soilPosition = saplingPosition.below();
                    previousStates.putIfAbsent(soilPosition, level.getBlockState(soilPosition));
                    level.setBlock(soilPosition, Blocks.DIRT.defaultBlockState(), 3);
                }
                level.setBlock(saplingPosition, Blocks.AIR.defaultBlockState(), 3);
            }
        }
        return previousStates;
    }

    private void notifyObstructed(ServerLevel level, BlockPos position) {
        Vec3 center = Vec3.atCenterOf(position);
        AABB area = AABB.ofSize(center, 16.0D, 16.0D, 16.0D);
        for (ServerPlayer player : level.getEntitiesOfClass(ServerPlayer.class, area)) {
            player.displayClientMessage(OBSTRUCTED_MESSAGE, true);
        }
    }
}
