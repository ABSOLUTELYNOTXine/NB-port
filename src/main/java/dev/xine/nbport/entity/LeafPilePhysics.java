package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.registry.GeneratedContent;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.DirectionProperty;
import net.minecraft.world.level.block.state.properties.IntegerProperty;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

@Mod.EventBusSubscriber(modid = NBPort.MOD_ID, bus = Mod.EventBusSubscriber.Bus.FORGE)
public final class LeafPilePhysics {
    private static final String[] LEAF_TYPE_IDS = {
        "sf_biomes:aspen_piled_leaves",
        "sf_biomes:green_autumn_piled_leaves",
        "sf_biomes:orange_autumn_piled_leaves",
        "sf_biomes:red_autumn_piled_leaves",
        "sf_biomes:yellow_wisteria_petals",
        "sf_biomes:purple_wisteria_petals",
        "sf_biomes:blue_wisteria_petals",
        "sf_biomes:pink_wisteria_petals",
        "sf_biomes:white_wisteria_petals"
    };

    private static final double[][][] SPAWN_OFFSETS = {
        {
            {0.25D, 0.25D},
            {0.25D, -0.25D},
            {-0.25D, -0.25D},
            {-0.25D, 0.25D}
        },
        {
            {0.25D, -0.25D},
            {-0.25D, -0.25D},
            {-0.25D, 0.25D},
            {0.25D, 0.25D}
        },
        {
            {-0.25D, -0.25D},
            {-0.25D, 0.25D},
            {0.25D, 0.25D},
            {0.25D, -0.25D}
        },
        {
            {-0.25D, 0.25D},
            {0.25D, 0.25D},
            {0.25D, -0.25D},
            {-0.25D, -0.25D}
        }
    };

    private static final Block[] PILE_BLOCKS = new Block[LEAF_TYPE_IDS.length];

    private LeafPilePhysics() {
    }

    @SubscribeEvent
    public static void onLevelTick(TickEvent.LevelTickEvent event) {
        if (event.phase != TickEvent.Phase.END
            || !(event.level instanceof ServerLevel level)
            || level.getGameTime() % 5L != 0L) {
            return;
        }

        Set<BlockPos> processed = new HashSet<>();
        for (ServerPlayer player : level.players()) {
            BlockPos center = player.blockPosition();
            for (int dx = -2; dx <= 2; dx++) {
                for (int dz = -2; dz <= 2; dz++) {
                    BlockPos position = center.offset(dx, 0, dz);
                    if (!processed.add(position)) {
                        continue;
                    }

                    BlockState state = level.getBlockState(position);
                    int leafType = getLeafTypeIndex(state.getBlock());
                    if (leafType < 0) {
                        continue;
                    }

                    Block pileBlock = getPileBlock(leafType);
                    IntegerProperty amountProperty = integerProperty(pileBlock, "segment_amount");
                    if (amountProperty == null || !state.hasProperty(amountProperty)) {
                        continue;
                    }

                    int amount = Math.max(1, Math.min(4, state.getValue(amountProperty)));
                    Direction facing = resolveFacing(state);
                    int facingIndex = directionIndex(facing);
                    int offsetIndex = switch (facing) {
                        case NORTH -> 0;
                        case WEST -> 1;
                        case SOUTH -> 2;
                        case EAST -> 3;
                        default -> 0;
                    };
                    List<LeafPileEntity> spawned = new ArrayList<>(amount);
                    for (int layer = 0; layer < amount; layer++) {
                        LeafPileEntity entity = PortEntities.LEAF_PILE.get().create(level);
                        if (entity == null) {
                            break;
                        }
                        double[] offset = SPAWN_OFFSETS[offsetIndex][layer];
                        entity.setLeafType(leafType);
                        entity.setGrowth(layer + 1);
                        entity.setDirection(facingIndex);
                        entity.setPos(
                            position.getX() + 0.5D + offset[0],
                            position.getY(),
                            position.getZ() + 0.5D + offset[1]
                        );
                        spawned.add(entity);
                    }

                    if (spawned.size() != amount) {
                        spawned.forEach(LeafPileEntity::discard);
                        continue;
                    }

                    boolean allAdded = true;
                    for (LeafPileEntity entity : spawned) {
                        if (!level.addFreshEntity(entity)) {
                            allAdded = false;
                            break;
                        }
                    }

                    if (allAdded) {
                        level.setBlock(position, Blocks.AIR.defaultBlockState(), 3);
                    } else {
                        spawned.forEach(LeafPileEntity::discard);
                    }
                }
            }
        }
    }

    public static ResourceLocation leafTypeId(int index) {
        int safeIndex = Math.max(0, Math.min(LEAF_TYPE_IDS.length - 1, index));
        return new ResourceLocation(LEAF_TYPE_IDS[safeIndex]);
    }

    public static boolean hasNearbyPlayer(ServerLevel level, LeafPileEntity entity, double radius) {
        double maxDistance = radius * radius;
        for (ServerPlayer player : level.players()) {
            if (player.distanceToSqr(entity) <= maxDistance) {
                return true;
            }
        }
        return false;
    }

    public static void settle(LeafPileEntity entity, ServerLevel level) {
        Block pileBlock = getPileBlock(entity.getLeafType());
        if (pileBlock == Blocks.AIR) {
            entity.beginFade();
            return;
        }

        BlockPos position = entity.blockPosition();
        BlockState current = level.getBlockState(position);
        IntegerProperty amountProperty = integerProperty(pileBlock, "segment_amount");
        if (amountProperty == null) {
            entity.beginFade();
            return;
        }

        if (current.is(pileBlock)) {
            if (!current.hasProperty(amountProperty)) {
                entity.beginFade();
                return;
            }
            int amount = current.getValue(amountProperty);
            if (amount >= 4) {
                entity.beginFade();
                return;
            }
            level.setBlock(position, current.setValue(amountProperty, amount + 1), 3);
            entity.discard();
            return;
        }

        if (!current.isAir()) {
            entity.beginFade();
            return;
        }

        BlockState pileState = pileBlock.defaultBlockState();
        pileState = pileState.setValue(amountProperty, 1);
        Property<?> directionRaw = pileBlock.getStateDefinition().getProperty("cardinal_direction");
        if (directionRaw instanceof DirectionProperty directionProperty) {
            pileState = pileState.setValue(directionProperty, directionFromIndex(entity.getFacingIndex()));
        }
        level.setBlock(position, pileState, 3);
        entity.discard();
    }

    private static int getLeafTypeIndex(Block block) {
        for (int index = 0; index < LEAF_TYPE_IDS.length; index++) {
            if (getPileBlock(index) != Blocks.AIR && block == getPileBlock(index)) {
                return index;
            }
        }
        return -1;
    }

    private static Block getPileBlock(int index) {
        int safeIndex = Math.max(0, Math.min(LEAF_TYPE_IDS.length - 1, index));
        Block block = PILE_BLOCKS[safeIndex];
        if (block == null) {
            block = GeneratedContent.getBlock(LEAF_TYPE_IDS[safeIndex]);
            PILE_BLOCKS[safeIndex] = block == null ? Blocks.AIR : block;
        }
        return block;
    }

    private static IntegerProperty integerProperty(Block block, String name) {
        Property<?> property = block.getStateDefinition().getProperty(name);
        return property instanceof IntegerProperty integerProperty ? integerProperty : null;
    }

    private static Direction resolveFacing(BlockState state) {
        int base = 0;
        Property<?> directionRaw = state.getBlock().getStateDefinition().getProperty("cardinal_direction");
        if (directionRaw instanceof DirectionProperty directionProperty && state.hasProperty(directionProperty)) {
            Direction direction = state.getValue(directionProperty);
            base = switch (direction) {
                case NORTH -> 0;
                case WEST -> 1;
                case SOUTH -> 2;
                case EAST -> 3;
                default -> 0;
            };
        }

        int rotation = 0;
        IntegerProperty rotationProperty = integerProperty(state.getBlock(), "rotation");
        if (rotationProperty != null && state.hasProperty(rotationProperty)) {
            rotation = state.getValue(rotationProperty);
        }

        return switch (Math.floorMod(base + rotation, 4)) {
            case 1 -> Direction.WEST;
            case 2 -> Direction.SOUTH;
            case 3 -> Direction.EAST;
            default -> Direction.NORTH;
        };
    }

    private static int directionIndex(Direction direction) {
        return switch (direction) {
            case SOUTH -> 0;
            case WEST -> 1;
            case NORTH -> 2;
            case EAST -> 3;
            default -> 0;
        };
    }

    private static Direction directionFromIndex(int index) {
        return switch (Math.floorMod(index, 4)) {
            case 1 -> Direction.WEST;
            case 2 -> Direction.NORTH;
            case 3 -> Direction.EAST;
            default -> Direction.SOUTH;
        };
    }
}
