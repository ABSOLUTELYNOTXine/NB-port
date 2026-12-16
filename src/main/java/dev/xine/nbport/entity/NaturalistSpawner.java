package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.registry.GeneratedNaturalistEntities;
import dev.xine.nbport.registry.GeneratedNaturalistSpawns;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.BlockTags;
import net.minecraft.tags.FluidTags;
import net.minecraft.tags.TagKey;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

@Mod.EventBusSubscriber(modid = NBPort.MOD_ID, bus = Mod.EventBusSubscriber.Bus.FORGE)
public final class NaturalistSpawner {
    private static final TagKey<Block> NATURALIST_LEAVES = TagKey.create(
        Registries.BLOCK,
        new ResourceLocation(NBPort.MOD_ID, "leaves")
    );
    private static final int MAX_ATTEMPTS = 8;
    private static final int MAX_DROP = 12;
    private static final int MAX_RADIUS = 48;
    private static final int MIN_RADIUS = 24;
    private static final int COVER_SCAN_HEIGHT = 64;
    private static final java.util.Set<String> PASSABLE_BLOCKS = java.util.Set.of(
        "minecraft:snow_layer",
        "minecraft:short_grass",
        "minecraft:tall_grass",
        "minecraft:short_dry_grass",
        "minecraft:tall_dry_grass",
        "minecraft:fern",
        "minecraft:large_fern",
        "minecraft:deadbush"
    );
    private static final List<String> LOG_SUFFIXES = List.of("_log", "_wood", "_stem", "_hyphae");
    private static final java.util.Set<String> CANOPY_SPAWNERS = java.util.Set.of("moth", "woodpecker");

    @SubscribeEvent
    public static void onLevelTick(TickEvent.LevelTickEvent event) {
        if (event.phase != TickEvent.Phase.END || event.level.isClientSide) {
            return;
        }
        if (!GeneratedNaturalistSpawns.ENABLED || GeneratedNaturalistSpawns.RULES.isEmpty()) {
            return;
        }
        if (!(event.level instanceof ServerLevel level)) {
            return;
        }
        if (level.getGameTime() % Math.max(1, GeneratedNaturalistSpawns.INTERVAL_TICKS) != 0) {
            return;
        }
        List<ServerPlayer> players = level.players();
        if (players.isEmpty()) {
            return;
        }

        ServerPlayer player = players.get(level.random.nextInt(players.size()));
        BlockPos origin = player.blockPosition();
        if (vicinityCount(level, origin) >= GeneratedNaturalistSpawns.VICINITY_CAP) {
            return;
        }

        String biomeId = level.getBiome(origin).unwrapKey()
            .map(key -> key.location().toString())
            .orElse("");
        if (biomeId.isEmpty()) {
            return;
        }
        List<GeneratedNaturalistSpawns.Rule> eligible = new ArrayList<>();
        for (GeneratedNaturalistSpawns.Rule rule : GeneratedNaturalistSpawns.RULES) {
            if (rule.allowedBiomes().isEmpty() || rule.allowedBiomes().contains(biomeId)) {
                eligible.add(rule);
            }
        }
        GeneratedNaturalistSpawns.Rule rule = pickWeighted(level, eligible);
        if (rule == null) {
            return;
        }
        if (typeCount(level, origin, rule.id()) >= Math.max(1, rule.density())) {
            return;
        }

        for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
            double theta = level.random.nextDouble() * Math.PI * 2.0D;
            double radius = MIN_RADIUS + level.random.nextDouble() * (MAX_RADIUS - MIN_RADIUS);
            int x = BlockPos.containing(
                origin.getX() + Math.cos(theta) * radius,
                origin.getY(),
                origin.getZ() + Math.sin(theta) * radius
            ).getX();
            int z = BlockPos.containing(
                origin.getX() + Math.cos(theta) * radius,
                origin.getY(),
                origin.getZ() + Math.sin(theta) * radius
            ).getZ();

            BlockPos spot = rule.aquatic()
                ? findWater(level, x, origin.getY(), z)
                : findGround(level, x, origin.getY(), z);
            if (spot == null || !placementAllowed(level, rule, spot, biomeId)) {
                continue;
            }
            if (usesProbe(rule)) {
                int measuredLight = level.getMaxLocalRawBrightness(spot);
                if (measuredLight < rule.minLight() || measuredLight > rule.maxLight()) {
                    return;
                }
            }
            spawnHerd(level, rule, spot);
            return;
        }
    }

    private static GeneratedNaturalistSpawns.Rule pickWeighted(
        ServerLevel level,
        List<GeneratedNaturalistSpawns.Rule> eligible
    ) {
        int totalWeight = eligible.stream().mapToInt(GeneratedNaturalistSpawns.Rule::weight).sum();
        if (totalWeight <= 0) {
            return null;
        }
        int roll = level.random.nextInt(totalWeight);
        for (GeneratedNaturalistSpawns.Rule rule : eligible) {
            roll -= rule.weight();
            if (roll < 0) {
                return rule;
            }
        }
        return eligible.isEmpty() ? null : eligible.get(eligible.size() - 1);
    }

    private static int vicinityCount(ServerLevel level, BlockPos origin) {
        double radius = MAX_RADIUS + 16.0D;
        double radiusSqr = radius * radius;
        double x = origin.getX() + 0.5D;
        double y = origin.getY() + 0.5D;
        double z = origin.getZ() + 0.5D;
        AABB area = new AABB(origin).inflate(radius);
        return level.getEntitiesOfClass(
            NaturalistMob.class,
            area,
            mob -> mob.distanceToSqr(x, y, z) <= radiusSqr
        ).size();
    }

    private static int typeCount(ServerLevel level, BlockPos origin, String id) {
        EntityType<NaturalistMob> type = GeneratedNaturalistEntities.types().get(id).get();
        double radius = MAX_RADIUS + 16.0D;
        double radiusSqr = radius * radius;
        double x = origin.getX() + 0.5D;
        double y = origin.getY() + 0.5D;
        double z = origin.getZ() + 0.5D;
        AABB area = new AABB(origin).inflate(radius);
        return level.getEntitiesOfClass(
            NaturalistMob.class,
            area,
            mob -> mob.getType() == type && mob.distanceToSqr(x, y, z) <= radiusSqr
        ).size();
    }

    private static BlockPos findGround(ServerLevel level, int x, int originY, int z) {
        BlockPos.MutableBlockPos cursor = new BlockPos.MutableBlockPos(x, originY, z);
        if (!isPassable(level, cursor)) {
            boolean found = false;
            for (int up = 1; up <= MAX_DROP; up++) {
                cursor.set(x, originY + up, z);
                if (isPassable(level, cursor)) {
                    found = true;
                    break;
                }
            }
            if (!found) {
                return null;
            }
        }
        int startY = cursor.getY();
        for (int drop = 0; drop <= MAX_DROP; drop++) {
            cursor.set(x, startY - drop, z);
            if (isPassable(level, cursor) && isSolid(level, cursor.below())) {
                return cursor.immutable();
            }
        }
        return null;
    }

    private static BlockPos findWater(ServerLevel level, int x, int originY, int z) {
        BlockPos.MutableBlockPos cursor = new BlockPos.MutableBlockPos(x, originY, z);
        for (int y = originY + 8; y >= originY - 24; y--) {
            cursor.set(x, y, z);
            if (isWater(level, cursor) && isWater(level, cursor.above())) {
                return cursor.immutable();
            }
        }
        return null;
    }

    private static boolean placementAllowed(
        ServerLevel level,
        GeneratedNaturalistSpawns.Rule rule,
        BlockPos position,
        String playerBiomeId
    ) {
        if (GeneratedNaturalistSpawns.ENFORCE_HEIGHT_FILTER
            && (position.getY() < rule.minY() || position.getY() > rule.maxY())) {
            return false;
        }
        if (!rule.allowedBiomes().isEmpty() && !rule.allowedBiomes().contains(playerBiomeId)) {
            return false;
        }

        if (rule.aquatic()) {
            if (!isWater(level, position)) {
                return false;
            }
            BlockPos seabed = findSeabed(level, position);
            return seabed == null || !blockDenied(rule, blockId(level, seabed));
        }

        boolean underground = isUnderground(level, position);
        if (GeneratedNaturalistSpawns.ENFORCE_BRIGHTNESS_FILTER
            && !usesProbe(rule)
            && !proxyLightAllowed(level, rule, underground)) {
            return false;
        }
        if (GeneratedNaturalistSpawns.ENFORCE_PLACEMENT_RULE) {
            if (!"both".equals(rule.placement())) {
                if (underground ? !"underground".equals(rule.placement()) : !"surface".equals(rule.placement())) {
                    return false;
                }
            }
        }

        BlockPos below = position.below();
        if (!isPassable(level, position) || !isPassable(level, position.above()) || !isSolid(level, below)) {
            return false;
        }
        if (!CANOPY_SPAWNERS.contains(rule.id()) && isLeaves(level, below)) {
            return false;
        }

        String floorId = blockId(level, below);
        if (GeneratedNaturalistSpawns.ENFORCE_BLOCK_BLACKLIST && blockDenied(rule, floorId)) {
            return false;
        }
        return rule.allowedBlocks().isEmpty() || rule.allowedBlocks().contains(floorId);
    }

    private static boolean usesProbe(GeneratedNaturalistSpawns.Rule rule) {
        return GeneratedNaturalistSpawns.ENFORCE_BRIGHTNESS_FILTER
            && "probe".equals(GeneratedNaturalistSpawns.LIGHT_DETECTION_MODE)
            && (rule.minLight() > 0 || rule.maxLight() < 15);
    }

    private static boolean proxyLightAllowed(
        ServerLevel level,
        GeneratedNaturalistSpawns.Rule rule,
        boolean underground
    ) {
        if (rule.minLight() <= 0 && rule.maxLight() >= 15) {
            return true;
        }
        int estimatedLight = underground ? 0 : level.isDay() ? 15 : 4;
        return estimatedLight >= rule.minLight() && estimatedLight <= rule.maxLight();
    }

    private static boolean blockDenied(GeneratedNaturalistSpawns.Rule rule, String blockId) {
        if (!GeneratedNaturalistSpawns.ENFORCE_BLOCK_BLACKLIST || blockId == null) {
            return false;
        }
        if (GeneratedNaturalistSpawns.MOB_ALLOWLIST
            .getOrDefault(rule.id(), java.util.Set.of()).contains(blockId)) {
            return false;
        }
        if (GeneratedNaturalistSpawns.MOB_BLACKLIST
            .getOrDefault(rule.id(), java.util.Set.of()).contains(blockId)) {
            return true;
        }
        if (!rule.allowedBlocks().isEmpty()) {
            return false;
        }
        if (GeneratedNaturalistSpawns.CATEGORY_ALLOWLIST
            .getOrDefault(rule.category(), java.util.Set.of()).contains(blockId)) {
            return false;
        }
        if (GeneratedNaturalistSpawns.CATEGORY_BLACKLIST
            .getOrDefault(rule.category(), java.util.Set.of()).contains(blockId)) {
            return true;
        }
        int separator = rule.category().lastIndexOf('_');
        String environment = separator >= 0
            ? rule.category().substring(separator + 1)
            : rule.category();
        return GeneratedNaturalistSpawns.ENVIRONMENT_BLACKLIST
            .getOrDefault(environment, java.util.Set.of()).contains(blockId);
    }

    private static boolean isUnderground(ServerLevel level, BlockPos position) {
        int topmost = level.getHeight(Heightmap.Types.MOTION_BLOCKING, position.getX(), position.getZ()) - 1;
        if (topmost <= position.getY()) {
            return false;
        }
        int cap = Math.min(topmost, position.getY() + COVER_SCAN_HEIGHT);
        for (int y = position.getY() + 2; y <= cap; y++) {
            BlockPos above = new BlockPos(position.getX(), y, position.getZ());
            if (!level.hasChunkAt(above)) {
                continue;
            }
            if (isPassable(level, above) || isWater(level, above) || isCanopy(level, above)) {
                continue;
            }
            return true;
        }
        return false;
    }

    private static boolean isCanopy(ServerLevel level, BlockPos position) {
        if (isLeaves(level, position)) {
            return true;
        }
        String id = blockId(level, position);
        return id != null && LOG_SUFFIXES.stream().anyMatch(id::endsWith);
    }

    private static BlockPos findSeabed(ServerLevel level, BlockPos position) {
        for (int y = position.getY(); y >= position.getY() - 32; y--) {
            BlockPos candidate = new BlockPos(position.getX(), y, position.getZ());
            if (!isWater(level, candidate) && !level.getBlockState(candidate).isAir()) {
                return candidate;
            }
        }
        return null;
    }

    private static boolean isWater(ServerLevel level, BlockPos position) {
        return level.hasChunkAt(position) && level.getFluidState(position).is(FluidTags.WATER);
    }

    private static boolean isPassable(ServerLevel level, BlockPos position) {
        if (!level.hasChunkAt(position)) {
            return false;
        }
        BlockState state = level.getBlockState(position);
        String id = blockId(level, position);
        return state.isAir() || PASSABLE_BLOCKS.contains(id);
    }

    private static boolean isSolid(ServerLevel level, BlockPos position) {
        if (!level.hasChunkAt(position)) {
            return false;
        }
        BlockState state = level.getBlockState(position);
        return !state.isAir() && !isWater(level, position) && !isPassable(level, position);
    }

    private static boolean isLeaves(ServerLevel level, BlockPos position) {
        BlockState state = level.getBlockState(position);
        return state.is(BlockTags.LEAVES) || state.is(NATURALIST_LEAVES);
    }

    private static String blockId(ServerLevel level, BlockPos position) {
        ResourceLocation id = BuiltInRegistries.BLOCK.getKey(level.getBlockState(position).getBlock());
        return id == null ? null : id.toString();
    }

    private static void spawnHerd(ServerLevel level, GeneratedNaturalistSpawns.Rule rule, BlockPos spot) {
        EntityType<NaturalistMob> type = GeneratedNaturalistEntities.types().get(rule.id()).get();
        int cap = Math.max(1, rule.density());
        int room = cap - typeCount(level, spot, rule.id());
        if (room < 1) {
            return;
        }
        int herdSize = rule.herdMin() + level.random.nextInt(Math.max(1, rule.herdMax() - rule.herdMin() + 1));
        int size = Math.min(herdSize, room);
        for (int index = 0; index < size; index++) {
            double x = spot.getX() + (level.random.nextDouble() - 0.5D) * 2.0D;
            double z = spot.getZ() + (level.random.nextDouble() - 0.5D) * 2.0D;
            NaturalistMob mob = type.create(level);
            if (mob == null) {
                continue;
            }
            mob.moveTo(x + 0.5D, spot.getY(), z + 0.5D, level.random.nextFloat() * 360.0F, 0.0F);
            if (level.noCollision(mob) && level.addFreshEntity(mob)) {
                continue;
            }
            mob.discard();
        }
    }

    private NaturalistSpawner() {}
}
