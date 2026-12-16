package dev.xine.nbport.entity;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.animal.axolotl.Axolotl;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.WeakHashMap;

@Mod.EventBusSubscriber(modid = "nbport", bus = Mod.EventBusSubscriber.Bus.FORGE)
public final class SilversideSchooling {
    private static final double VISUAL_RANGE = 4.0D;
    private static final double SEPARATION_DISTANCE = 0.8D;
    private static final double COHESION = 0.015D;
    private static final double SEPARATION = 0.1D;
    private static final double ALIGNMENT = 0.1D;
    private static final double PREDATOR_RANGE = 10.0D;
    private static final double PREDATOR_FACTOR = 0.35D;
    private static final double WATER_NEAR = 1.0D;
    private static final double WATER_FAR = 2.5D;
    private static final double WATER_TURN_NEAR = 0.3D;
    private static final double WATER_TURN_FAR = 0.08D;
    private static final double SPEED_LIMIT = 0.18D;
    private static final double MIN_SPEED = 0.05D;
    private static final double PREDATOR_SPEED_LIMIT = 0.25D;
    private static final int FLOCK_INTERVAL = 4;
    private static final int BATCH_SIZE = 15;
    private static final int WATER_CHECK_INTERVAL = 4;
    private static final int PREDATOR_SCAN_INTERVAL = 5;
    private static final double CELL_SIZE = VISUAL_RANGE;
    private static final Map<ServerLevel, FlockState> LEVELS = new WeakHashMap<>();

    private SilversideSchooling() {}

    @SubscribeEvent
    public static void onLevelTick(TickEvent.LevelTickEvent event) {
        if (event.phase != TickEvent.Phase.END || !(event.level instanceof ServerLevel level)
            || level.getGameTime() % FLOCK_INTERVAL != 0L) {
            return;
        }
        FlockState state = LEVELS.computeIfAbsent(level, ignored -> new FlockState());
        List<NaturalistMob> flock = collectFlock(level);
        if (flock.isEmpty()) {
            state.clear();
            return;
        }

        List<FishSample> samples = new ArrayList<>(flock.size());
        for (NaturalistMob fish : flock) {
            Vec3 position = fish.position();
            if (!isWaterAt(level, position)) {
                state.velocities.remove(fish.getUUID());
                state.waterSteering.remove(fish.getUUID());
                continue;
            }
            Vec3 velocity = state.velocities.computeIfAbsent(
                fish.getUUID(),
                ignored -> new Vec3(
                    (level.random.nextDouble() - 0.5D) * 0.08D,
                    (level.random.nextDouble() - 0.5D) * 0.02D,
                    (level.random.nextDouble() - 0.5D) * 0.08D
                )
            );
            samples.add(new FishSample(fish, position, velocity));
        }
        if (samples.isEmpty()) {
            return;
        }

        if (state.predatorScanCycle == 0) {
            state.players = List.copyOf(level.players());
            state.axolotls = collectAxolotls(level);
        }
        state.predatorScanCycle = (state.predatorScanCycle + 1) % PREDATOR_SCAN_INTERVAL;

        Map<Cell, List<FishSample>> grid = buildGrid(samples);
        int start = Math.floorMod(state.batchOffset, samples.size());
        int end = Math.min(start + BATCH_SIZE, samples.size());
        state.batchOffset = end >= samples.size() ? 0 : end;

        boolean updateWater = state.waterCheckCycle == 0;
        state.waterCheckCycle = (state.waterCheckCycle + 1) % WATER_CHECK_INTERVAL;

        for (int i = start; i < end; i++) {
            FishSample fish = samples.get(i);
            Vec3 pos = fish.position();
            Vec3 current = fish.velocity();
            double dx = 0.0D;
            double dy = 0.0D;
            double dz = 0.0D;
            double centerX = 0.0D;
            double centerY = 0.0D;
            double centerZ = 0.0D;
            double alignX = 0.0D;
            double alignY = 0.0D;
            double alignZ = 0.0D;
            double separateX = 0.0D;
            double separateY = 0.0D;
            double separateZ = 0.0D;
            int neighbors = 0;

            for (FishSample other : neighbors(grid, pos)) {
                if (other.fish().getUUID().equals(fish.fish().getUUID())) {
                    continue;
                }
                double distanceSquared = pos.distanceToSqr(other.position());
                if (distanceSquared < VISUAL_RANGE * VISUAL_RANGE) {
                    centerX += other.position().x;
                    centerY += other.position().y;
                    centerZ += other.position().z;
                    alignX += other.velocity().x;
                    alignY += other.velocity().y;
                    alignZ += other.velocity().z;
                    neighbors++;
                }
                if (distanceSquared < SEPARATION_DISTANCE * SEPARATION_DISTANCE && distanceSquared > 0.0D) {
                    separateX += pos.x - other.position().x;
                    separateY += pos.y - other.position().y;
                    separateZ += pos.z - other.position().z;
                }
            }

            if (neighbors > 0) {
                dx += (centerX / neighbors - pos.x) * COHESION;
                dy += (centerY / neighbors - pos.y) * COHESION;
                dz += (centerZ / neighbors - pos.z) * COHESION;
                dx += (alignX / neighbors - current.x) * ALIGNMENT;
                dy += (alignY / neighbors - current.y) * ALIGNMENT;
                dz += (alignZ / neighbors - current.z) * ALIGNMENT;
            }
            dx += separateX * SEPARATION;
            dy += separateY * SEPARATION;
            dz += separateZ * SEPARATION;

            if (updateWater) {
                state.waterSteering.put(fish.fish().getUUID(), calculateWaterSteering(level, pos));
            }
            Vec3 water = state.waterSteering.get(fish.fish().getUUID());
            if (water != null) {
                dx += water.x;
                dy += water.y;
                dz += water.z;
            }

            dx *= FLOCK_INTERVAL;
            dy *= FLOCK_INTERVAL;
            dz *= FLOCK_INTERVAL;
            Vec3 next = limit(
                new Vec3(current.x + dx, (current.y + dy) * 0.9D, current.z + dz),
                SPEED_LIMIT,
                MIN_SPEED
            );
            Vec3 destination = pos.add(next);
            state.velocities.put(
                fish.fish().getUUID(),
                isWaterAt(level, destination)
                    ? next
                    : new Vec3(-next.x * 0.5D, -next.y * 0.5D, -next.z * 0.5D)
            );
        }

        Set<UUID> alive = new HashSet<>();
        for (FishSample sample : samples) {
            NaturalistMob fish = sample.fish();
            UUID id = fish.getUUID();
            alive.add(id);
            Vec3 velocity = state.velocities.getOrDefault(id, Vec3.ZERO);
            double fleeX = 0.0D;
            double fleeY = 0.0D;
            double fleeZ = 0.0D;
            for (Entity predator : state.players) {
                if (!predator.isAlive()) {
                    continue;
                }
                double distanceSquared = fish.distanceToSqr(predator);
                if (distanceSquared > 0.0D && distanceSquared < PREDATOR_RANGE * PREDATOR_RANGE) {
                    double distance = Math.sqrt(distanceSquared);
                    double strength = (PREDATOR_RANGE - distance) / PREDATOR_RANGE * PREDATOR_FACTOR;
                    fleeX += (fish.getX() - predator.getX()) / distance * strength;
                    fleeY += (fish.getY() - predator.getY()) / distance * strength;
                    fleeZ += (fish.getZ() - predator.getZ()) / distance * strength;
                }
            }
            for (Entity predator : state.axolotls) {
                if (!predator.isAlive()) {
                    continue;
                }
                double distanceSquared = fish.distanceToSqr(predator);
                if (distanceSquared > 0.0D && distanceSquared < PREDATOR_RANGE * PREDATOR_RANGE) {
                    double distance = Math.sqrt(distanceSquared);
                    double strength = (PREDATOR_RANGE - distance) / PREDATOR_RANGE * PREDATOR_FACTOR;
                    fleeX += (fish.getX() - predator.getX()) / distance * strength;
                    fleeY += (fish.getY() - predator.getY()) / distance * strength;
                    fleeZ += (fish.getZ() - predator.getZ()) / distance * strength;
                }
            }
            velocity = limit(velocity.add(fleeX, fleeY, fleeZ), PREDATOR_SPEED_LIMIT, 0.0D);
            fish.setDeltaMovement(velocity);
            fish.hasImpulse = true;
            if (velocity.horizontalDistanceSqr() > 1.0E-6D) {
                fish.setYRot((float)(Math.atan2(-velocity.x, velocity.z) * 180.0D / Math.PI));
            }
        }

        if (level.getGameTime() % 20L == 0L) {
            applyFlockPlayerEffect(samples, state.players);
        }
        if (++state.cleanupCounter >= 50) {
            state.cleanupCounter = 0;
            state.velocities.keySet().removeIf(id -> !alive.contains(id));
            state.waterSteering.keySet().removeIf(id -> !alive.contains(id));
        }
    }

    private static List<NaturalistMob> collectFlock(ServerLevel level) {
        List<NaturalistMob> result = new ArrayList<>();
        for (Entity entity : level.getAllEntities()) {
            if (entity instanceof NaturalistMob mob && mob.isAlive()
                && "silverside".equals(mob.getDefinition().id())) {
                result.add(mob);
            }
        }
        return result;
    }

    private static List<Axolotl> collectAxolotls(ServerLevel level) {
        List<Axolotl> result = new ArrayList<>();
        for (Entity entity : level.getAllEntities()) {
            if (entity instanceof Axolotl axolotl && axolotl.isAlive()) {
                result.add(axolotl);
            }
        }
        return result;
    }

    private static void applyFlockPlayerEffect(List<FishSample> samples, List<ServerPlayer> players) {
        for (ServerPlayer player : players) {
            int nearby = 0;
            for (FishSample fish : samples) {
                if (player.distanceToSqr(fish.fish()) < 9.0D && ++nearby >= 10) {
                    player.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SPEED, 100, 1, false, false, false));
                    break;
                }
            }
        }
    }

    private static Map<Cell, List<FishSample>> buildGrid(List<FishSample> samples) {
        Map<Cell, List<FishSample>> grid = new HashMap<>();
        for (FishSample sample : samples) {
            Cell key = cell(sample.position());
            grid.computeIfAbsent(key, ignored -> new ArrayList<>()).add(sample);
        }
        return grid;
    }

    private static List<FishSample> neighbors(Map<Cell, List<FishSample>> grid, Vec3 position) {
        Cell center = cell(position);
        List<FishSample> result = new ArrayList<>();
        for (int x = -1; x <= 1; x++) {
            for (int y = -1; y <= 1; y++) {
                for (int z = -1; z <= 1; z++) {
                    List<FishSample> bucket = grid.get(new Cell(center.x() + x, center.y() + y, center.z() + z));
                    if (bucket != null) {
                        result.addAll(bucket);
                    }
                }
            }
        }
        return result;
    }

    private static Cell cell(Vec3 position) {
        return new Cell(
            (int)Math.floor(position.x / CELL_SIZE),
            (int)Math.floor(position.y / CELL_SIZE),
            (int)Math.floor(position.z / CELL_SIZE)
        );
    }

    private static Vec3 calculateWaterSteering(ServerLevel level, Vec3 position) {
        double dx = 0.0D;
        double dy = 0.0D;
        double dz = 0.0D;
        if (!isWaterAt(level, position.add(WATER_NEAR, 0, 0))) dx -= WATER_TURN_NEAR;
        if (!isWaterAt(level, position.add(-WATER_NEAR, 0, 0))) dx += WATER_TURN_NEAR;
        if (!isWaterAt(level, position.add(0, WATER_NEAR, 0))) dy -= WATER_TURN_NEAR;
        if (!isWaterAt(level, position.add(0, -WATER_NEAR, 0))) dy += WATER_TURN_NEAR;
        if (!isWaterAt(level, position.add(0, 0, WATER_NEAR))) dz -= WATER_TURN_NEAR;
        if (!isWaterAt(level, position.add(0, 0, -WATER_NEAR))) dz += WATER_TURN_NEAR;
        if (!isWaterAt(level, position.add(WATER_FAR, 0, 0))) dx -= WATER_TURN_FAR;
        if (!isWaterAt(level, position.add(-WATER_FAR, 0, 0))) dx += WATER_TURN_FAR;
        if (!isWaterAt(level, position.add(0, WATER_FAR, 0))) dy -= WATER_TURN_FAR;
        if (!isWaterAt(level, position.add(0, -WATER_FAR, 0))) dy += WATER_TURN_FAR;
        if (!isWaterAt(level, position.add(0, 0, WATER_FAR))) dz -= WATER_TURN_FAR;
        if (!isWaterAt(level, position.add(0, 0, -WATER_FAR))) dz += WATER_TURN_FAR;
        return new Vec3(dx, dy, dz);
    }

    private static boolean isWaterAt(ServerLevel level, Vec3 position) {
        BlockPos pos = BlockPos.containing(position);
        return level.isLoaded(pos) && level.getFluidState(pos).is(FluidTags.WATER);
    }

    private static Vec3 limit(Vec3 velocity, double max, double min) {
        double speed = velocity.length();
        if (speed > max) {
            return velocity.scale(max / speed);
        }
        if (min > 0.0D && speed > 0.0D && speed < min) {
            return velocity.scale(min / speed);
        }
        return velocity;
    }

    private record Cell(int x, int y, int z) {}
    private record FishSample(NaturalistMob fish, Vec3 position, Vec3 velocity) {}

    private static final class FlockState {
        private final Map<UUID, Vec3> velocities = new HashMap<>();
        private final Map<UUID, Vec3> waterSteering = new HashMap<>();
        private List<ServerPlayer> players = List.of();
        private List<Axolotl> axolotls = List.of();
        private int batchOffset;
        private int waterCheckCycle;
        private int predatorScanCycle;
        private int cleanupCounter;

        private void clear() {
            this.velocities.clear();
            this.waterSteering.clear();
            this.players = List.of();
            this.axolotls = List.of();
            this.batchOffset = 0;
            this.waterCheckCycle = 0;
            this.predatorScanCycle = 0;
            this.cleanupCounter = 0;
        }
    }
}
