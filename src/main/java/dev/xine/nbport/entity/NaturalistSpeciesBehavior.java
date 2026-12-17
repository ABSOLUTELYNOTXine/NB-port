package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.LightBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.level.block.state.properties.IntegerProperty;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.tags.BlockTags;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.minecraftforge.event.entity.living.LivingDeathEvent;
import net.minecraftforge.event.entity.living.LivingHurtEvent;
import net.minecraftforge.event.entity.player.PlayerInteractEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

@Mod.EventBusSubscriber(modid = NBPort.MOD_ID, bus = Mod.EventBusSubscriber.Bus.FORGE)
public final class NaturalistSpeciesBehavior {
    private static final String DATA_PREFIX = "nbport_species_";

    public static void tick(NaturalistMob mob) {
        if (mob.level().isClientSide || mob.tickCount % 2 != 0) {
            return;
        }
        switch (mob.getDefinition().id()) {
            case "wooly_rhino" -> tickRhino(mob);
            case "salamander" -> tickSalamander(mob);
            case "woodpecker" -> tickWoodpecker(mob);
            case "leatherback_sea_turtle" -> tickAmphibianTransition(mob);
            case "dodo_bird" -> tickTimedIdle(mob, 160, 440, 32, "idle_event");
            case "sabertooth_tiger" -> tickSabertooth(mob);
        }
    }

    @SubscribeEvent
    public static void onLivingHurt(LivingHurtEvent event) {
        handleRhinoRamHit(event);
        if (!(event.getEntity() instanceof NaturalistMob mob)) {
            return;
        }
        String id = mob.getDefinition().id();
        if ("wooly_rhino".equals(id)) {
            angerRhinoHerd(mob, event.getSource().getEntity());
        } else if ("woodpecker".equals(id)
            && mob.getPersistentData().getBoolean(DATA_PREFIX + "woodpecker_perching")) {
            clearPerch(mob, 160);
        }
    }

    @SubscribeEvent
    public static void onLivingDeath(LivingDeathEvent event) {
        if (!(event.getEntity() instanceof NaturalistMob mob)) {
            return;
        }
        String id = mob.getDefinition().id();
        if ("salamander".equals(id)) {
            removeOwnedLight(mob);
        } else if ("wooly_rhino".equals(id)) {
            mob.getPersistentData().remove(DATA_PREFIX + "rhino_ram_until");
        }
    }

    @SubscribeEvent
    public static void onPlayerInteract(PlayerInteractEvent.EntityInteract event) {
        if (!(event.getTarget() instanceof NaturalistMob mob) || mob.level().isClientSide) {
            return;
        }
        String id = mob.getDefinition().id();
        ItemStack held = event.getItemStack();
        if ("salamander".equals(id)) {
            CompoundTag data = mob.getPersistentData();
            Player player = event.getEntity();
            if (held.is(Items.SPIDER_EYE) && !data.hasUUID(DATA_PREFIX + "salamander_owner")) {
                data.putUUID(DATA_PREFIX + "salamander_owner", player.getUUID());
                data.putBoolean(DATA_PREFIX + "salamander_sitting", false);
                mob.setPersistenceRequired();
                if (!player.getAbilities().instabuild) {
                    held.shrink(1);
                }
                mob.level().broadcastEntityEvent(mob, (byte)7);
                event.setCanceled(true);
                player.swing(event.getHand());
                return;
            }
            if (data.hasUUID(DATA_PREFIX + "salamander_owner")
                && data.getUUID(DATA_PREFIX + "salamander_owner").equals(player.getUUID())
                && held.isEmpty()) {
                boolean sitting = !data.getBoolean(DATA_PREFIX + "salamander_sitting");
                data.putBoolean(DATA_PREFIX + "salamander_sitting", sitting);
                if (sitting) {
                    mob.getNavigation().stop();
                }
                event.setCanceled(true);
                player.swing(event.getHand());
                return;
            }
            int duration = switch (BuiltInRegistries.ITEM.getKey(held.getItem()).toString()) {
                case "minecraft:charcoal" -> 2400;
                case "minecraft:coal" -> 3600;
                case "minecraft:blaze_powder" -> 6000;
                default -> 0;
            };
            if (duration <= 0 || mob.getPersistentData().getBoolean(DATA_PREFIX + "salamander_fueled")) {
                return;
            }
            mob.getPersistentData().putBoolean(DATA_PREFIX + "salamander_fueled", true);
            mob.getPersistentData().putLong(DATA_PREFIX + "salamander_fuel_until", mob.level().getGameTime() + duration);
            mob.setSalamanderFueled(true);
            if (!event.getEntity().getAbilities().instabuild) {
                held.shrink(1);
            }
            SoundEvent ignite = sound("salamander.fuel_ignite");
            if (ignite != null) {
                mob.playSound(ignite, 1.0F, 1.0F);
            }
            event.setCanceled(true);
            event.getEntity().swing(event.getHand());
            return;
        }
        if ("coelacanth".equals(id) && held.is(Items.WATER_BUCKET)) {
            String bucketId = "coelacanth_bucket";
            Item bucket = BuiltInRegistries.ITEM.get(new ResourceLocation(NBPort.MOD_ID, bucketId));
            if (bucket == Items.AIR) {
                return;
            }
            Player player = event.getEntity();
            ItemStack bucketStack = new ItemStack(bucket);
            if (player.getAbilities().instabuild) {
                if (!player.getInventory().add(bucketStack)) {
                    player.drop(bucketStack, false);
                }
            } else {
                player.setItemInHand(event.getHand(), bucketStack);
            }
            mob.level().playSound(null, mob.blockPosition(), SoundEvents.BUCKET_FILL_FISH, SoundSource.PLAYERS, 1.0F, 1.0F);
            mob.discard();
            event.setCanceled(true);
            player.swing(event.getHand());
            return;
        }
    }

    @SubscribeEvent


    private static void angerRhinoHerd(NaturalistMob hurtRhino, Entity attacker) {
        if (!(attacker instanceof Player target)) {
            return;
        }
        AABB range = hurtRhino.getBoundingBox().inflate(15.0D);
        for (NaturalistMob member : hurtRhino.level().getEntitiesOfClass(NaturalistMob.class, range)) {
            if (!"wooly_rhino".equals(member.getDefinition().id()) || member.isBaby()) {
                continue;
            }
            member.setTarget(target);
        }
    }

    private static void tickRhino(NaturalistMob rhino) {
        CompoundTag data = rhino.getPersistentData();
        long now = rhino.level().getGameTime();
        long stunnedUntil = data.getLong(DATA_PREFIX + "rhino_stunned_until");
        if (stunnedUntil > now) {
            rhino.getNavigation().stop();
            rhino.setTarget(null);
            rhino.setDeltaMovement(0, rhino.getDeltaMovement().y, 0);
            rhino.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.MOVEMENT_SPEED).setBaseValue(0.0D);
            data.putBoolean(DATA_PREFIX + "rhino_ramming", false);
            return;
        }
        if (stunnedUntil != 0) {
            data.remove(DATA_PREFIX + "rhino_stunned_until");
            rhino.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.MOVEMENT_SPEED)
                .setBaseValue(rhino.getDefinition().speed());
        }
        if (rhino.isBaby() || rhino.isInWater() || !rhino.onGround()) {
            return;
        }
        LivingEntity target = rhino.getTarget();
        if (target == null || !target.isAlive()) {
            data.putBoolean(DATA_PREFIX + "rhino_ramming", false);
            return;
        }
        long ramUntil = data.getLong(DATA_PREFIX + "rhino_ram_until");
        if (ramUntil <= now) {
            double distance = rhino.distanceToSqr(target);
            if (distance < 4.0D || distance > 144.0D) {
                return;
            }
            data.putLong(DATA_PREFIX + "rhino_ram_until", now + 30);
            data.putLong(DATA_PREFIX + "rhino_next_charge_step", now);
            data.putBoolean(DATA_PREFIX + "rhino_ramming", true);
            rhino.triggerAnim("movement", "attack");
            ramUntil = now + 30;
        }
        long nextStep = data.getLong(DATA_PREFIX + "rhino_next_charge_step");
        if (now < nextStep || now >= ramUntil) {
            if (now >= ramUntil) {
                data.putBoolean(DATA_PREFIX + "rhino_ramming", false);
            }
            return;
        }
        Vec3 direction = target.position().subtract(rhino.position());
        Vec3 horizontal = new Vec3(direction.x, 0, direction.z);
        if (horizontal.lengthSqr() < 1.0E-5D) {
            return;
        }
        horizontal = horizontal.normalize();
        rhino.setYRot((float)(Math.atan2(-horizontal.x, horizontal.z) * (180.0D / Math.PI)));
        Vec3 current = rhino.getDeltaMovement();
        rhino.setDeltaMovement(horizontal.x * 0.72D, current.y, horizontal.z * 0.72D);
        rhino.hasImpulse = true;
        data.putLong(DATA_PREFIX + "rhino_next_charge_step", now + 2);
    }

    private static void handleRhinoRamHit(LivingHurtEvent event) {
        Entity source = event.getSource().getEntity();
        if (!(source instanceof NaturalistMob rhino)
            || !"wooly_rhino".equals(rhino.getDefinition().id())
            || !rhino.getPersistentData().getBoolean(DATA_PREFIX + "rhino_ramming")) {
            return;
        }
        LivingEntity victim = event.getEntity();
        if (victim instanceof Player player
            && player.isShiftKeyDown()
            && player.getOffhandItem().is(Items.SHIELD)) {
            CompoundTag data = rhino.getPersistentData();
            data.putLong(DATA_PREFIX + "rhino_stunned_until", rhino.level().getGameTime() + 60);
            data.putBoolean(DATA_PREFIX + "rhino_ramming", false);
            rhino.setDeltaMovement(Vec3.ZERO);
            rhino.getNavigation().stop();
            rhino.triggerAnim("movement", "stun");
            return;
        }
        Vec3 velocity = rhino.getDeltaMovement();
        Vec3 horizontal = new Vec3(velocity.x, 0, velocity.z);
        if (horizontal.lengthSqr() > 1.0E-5D) {
            horizontal = horizontal.normalize().scale(3.0D);
            victim.push(horizontal.x, 0.75D, horizontal.z);
            victim.hurtMarked = true;
        }
        rhino.triggerAnim("movement", "attack");
    }














    private static void tickSabertooth(NaturalistMob tiger) {
        CompoundTag data = tiger.getPersistentData();
        long now = tiger.level().getGameTime();
        long sleepUntil = data.getLong(DATA_PREFIX + "tiger_sleep_until");
        if (sleepUntil > now) {
            tiger.setSourceSleeping(true);
            tiger.getNavigation().stop();
            tiger.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.MOVEMENT_SPEED).setBaseValue(0.0D);
            return;
        }
        tiger.setSourceSleeping(false);
        if (sleepUntil != 0L) {
            data.remove(DATA_PREFIX + "tiger_sleep_until");
            tiger.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.MOVEMENT_SPEED)
                .setBaseValue(tiger.getDefinition().speed());
            tiger.stopTriggeredAnimation("movement", "sleep");
        }
        if (tiger.getTarget() == null && tiger.onGround() && now >= data.getLong(DATA_PREFIX + "tiger_sleep_next")) {
            int cooldown = 1200 + tiger.getRandom().nextInt(1601);
            int duration = 240 + tiger.getRandom().nextInt(241);
            data.putLong(DATA_PREFIX + "tiger_sleep_next", now + cooldown);
            data.putLong(DATA_PREFIX + "tiger_sleep_until", now + duration);
            tiger.setSourceSleeping(true);
            tiger.getNavigation().stop();
            tiger.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.MOVEMENT_SPEED).setBaseValue(0.0D);
            tiger.triggerAnim("movement", "sleep");
        }
        tickTimedIdle(tiger, 280, 600, 50, "idle_event");
    }

    private static void tickTimedIdle(
        NaturalistMob mob,
        int minCooldown,
        int maxCooldown,
        int duration,
        String animation
    ) {
        CompoundTag data = mob.getPersistentData();
        long now = mob.level().getGameTime();
        String endKey = DATA_PREFIX + "idle_" + animation + "_until";
        String nextKey = DATA_PREFIX + "idle_" + animation + "_next";
        long end = data.getLong(endKey);
        if (end > now) {
            return;
        }
        if (end != 0L) {
            data.remove(endKey);
            mob.stopTriggeredAnimation("movement", animation);
        }
        if (now < data.getLong(nextKey)) {
            return;
        }
        long cooldown = minCooldown + mob.getRandom().nextInt(Math.max(1, maxCooldown - minCooldown + 1));
        data.putLong(nextKey, now + cooldown);
        data.putLong(endKey, now + duration);
        mob.triggerAnim("movement", animation);
    }

    private static void tickAmphibianTransition(NaturalistMob mob) {
        CompoundTag data = mob.getPersistentData();
        long now = mob.level().getGameTime();
        if (now < data.getLong(DATA_PREFIX + "amphibian_next_search") || !mob.getNavigation().isDone()) {
            return;
        }
        data.putLong(DATA_PREFIX + "amphibian_next_search", now + 40);
        boolean inWater = mob.isInWaterOrBubble();
        BlockPos target = inWater ? findNearbyLand(mob) : findNearbyWater(mob);
        if (target == null) {
            return;
        }
        mob.getNavigation().moveTo(
            target.getX() + 0.5D,
            target.getY(),
            target.getZ() + 0.5D,
            inWater ? 0.8D : 1.0D
        );
    }

    private static BlockPos findNearbyWater(NaturalistMob mob) {
        BlockPos origin = mob.blockPosition();
        BlockPos best = null;
        double bestDistance = Double.MAX_VALUE;
        for (int i = 0; i < 80; i++) {
            BlockPos candidate = origin.offset(
                mob.getRandom().nextInt(49) - 24,
                mob.getRandom().nextInt(11) - 5,
                mob.getRandom().nextInt(49) - 24
            );
            if (!mob.level().isLoaded(candidate)
                || !mob.level().getFluidState(candidate).is(net.minecraft.tags.FluidTags.WATER)) {
                continue;
            }
            double distance = candidate.distSqr(origin);
            if (distance < bestDistance) {
                best = candidate.immutable();
                bestDistance = distance;
            }
        }
        return best;
    }

    private static BlockPos findNearbyLand(NaturalistMob mob) {
        BlockPos origin = mob.blockPosition();
        BlockPos best = null;
        double bestDistance = Double.MAX_VALUE;
        for (int i = 0; i < 80; i++) {
            BlockPos candidate = origin.offset(
                mob.getRandom().nextInt(49) - 24,
                mob.getRandom().nextInt(11) - 5,
                mob.getRandom().nextInt(49) - 24
            );
            BlockPos feet = candidate.above();
            if (!mob.level().isLoaded(feet) || !mob.level().isLoaded(feet.above())) {
                continue;
            }
            if (mob.level().getFluidState(feet).is(net.minecraft.tags.FluidTags.WATER)
                || !mob.level().getBlockState(candidate).isFaceSturdy(mob.level(), candidate, Direction.UP)
                || !mob.level().getBlockState(feet).getCollisionShape(mob.level(), feet).isEmpty()
                || !mob.level().getBlockState(feet.above()).getCollisionShape(mob.level(), feet.above()).isEmpty()) {
                continue;
            }
            double distance = candidate.distSqr(origin);
            if (distance < bestDistance) {
                best = candidate.immutable();
                bestDistance = distance;
            }
        }
        return best;
    }








    private static void tickSalamander(NaturalistMob salamander) {
        CompoundTag data = salamander.getPersistentData();
        if (data.hasUUID(DATA_PREFIX + "salamander_owner")) {
            if (data.getBoolean(DATA_PREFIX + "salamander_sitting")) {
                salamander.getNavigation().stop();
            } else if (salamander.level() instanceof ServerLevel level) {
                Entity owner = level.getEntity(data.getUUID(DATA_PREFIX + "salamander_owner"));
                if (owner instanceof Player player && player.isAlive()) {
                    double distance = salamander.distanceToSqr(player);
                    if (distance > 100.0D && salamander.getNavigation().isDone()) {
                        salamander.getNavigation().moveTo(player, 1.5D);
                    } else if (distance < 9.0D) {
                        salamander.getNavigation().stop();
                    }
                }
            }
        }
        String fireSoundKey = DATA_PREFIX + "salamander_fire_sound_next";
        if (!data.getBoolean(DATA_PREFIX + "salamander_fueled")) {
            data.remove(fireSoundKey);
            salamander.setSalamanderFueled(false);
            removeOwnedLight(salamander);
            return;
        }
        long now = salamander.level().getGameTime();
        long until = data.getLong(DATA_PREFIX + "salamander_fuel_until");
        if (now >= until) {
            data.putBoolean(DATA_PREFIX + "salamander_fueled", false);
            data.remove(fireSoundKey);
            salamander.setSalamanderFueled(false);
            removeOwnedLight(salamander);
            return;
        }
        long nextFireSound = data.getLong(fireSoundKey);
        if (nextFireSound == 0L) {
            data.putLong(fireSoundKey, now + 60L + salamander.getRandom().nextInt(61));
        } else if (now >= nextFireSound) {
            SoundEvent fireSound = BuiltInRegistries.SOUND_EVENT
                .getOptional(new ResourceLocation("minecraft", "block.fire.ambient"))
                .orElse(null);
            if (fireSound != null) {
                salamander.level().playSound(
                    null,
                    salamander.blockPosition(),
                    fireSound,
                    SoundSource.NEUTRAL,
                    1.0F,
                    1.2F
                );
            }
            data.putLong(fireSoundKey, now + 60L + salamander.getRandom().nextInt(61));
        }
        BlockPos previous = storedLightPos(data);
        BlockPos candidate = findLightPosition(salamander.level(), salamander.blockPosition());
        if (candidate == null) {
            return;
        }
        if (candidate.equals(previous) && salamander.level().getBlockState(candidate).is(Blocks.LIGHT)) {
            return;
        }
        BlockState light = Blocks.LIGHT.defaultBlockState().setValue(LightBlock.LEVEL, 10);
        if (salamander.level().setBlock(candidate, light, 3)) {
            if (previous != null && salamander.level().isLoaded(previous)
                && salamander.level().getBlockState(previous).is(Blocks.LIGHT)) {
                salamander.level().setBlock(previous, Blocks.AIR.defaultBlockState(), 3);
            }
            data.putLong(DATA_PREFIX + "salamander_light_pos", candidate.asLong());
        }
    }

    private static BlockPos findLightPosition(Level level, BlockPos origin) {
        BlockPos[] candidates = {
            origin, origin.above(), origin.above(2), origin.above(3),
            origin.east(), origin.west(), origin.north(), origin.south(),
            origin.east().above(), origin.west().above(), origin.north().above(), origin.south().above(),
            origin.east().above(2), origin.west().above(2), origin.north().above(2), origin.south().above(2)
        };
        for (BlockPos candidate : candidates) {
            if (level.isLoaded(candidate) && level.getBlockState(candidate).isAir()) {
                return candidate.immutable();
            }
        }
        return null;
    }

    private static BlockPos storedLightPos(CompoundTag data) {
        return data.contains(DATA_PREFIX + "salamander_light_pos")
            ? BlockPos.of(data.getLong(DATA_PREFIX + "salamander_light_pos"))
            : null;
    }

    private static void removeOwnedLight(NaturalistMob salamander) {
        CompoundTag data = salamander.getPersistentData();
        BlockPos previous = storedLightPos(data);
        if (previous != null && salamander.level().isLoaded(previous)
            && salamander.level().getBlockState(previous).is(Blocks.LIGHT)) {
            salamander.level().setBlock(previous, Blocks.AIR.defaultBlockState(), 3);
        }
        data.remove(DATA_PREFIX + "salamander_light_pos");
    }

    private static void tickWoodpecker(NaturalistMob bird) {
        CompoundTag data = bird.getPersistentData();
        long now = bird.level().getGameTime();
        if (!data.getBoolean(DATA_PREFIX + "woodpecker_perching")) {
            long nextSeek = data.getLong(DATA_PREFIX + "woodpecker_next_seek");
            if (now < nextSeek || now % 20 != 0) {
                return;
            }
            BlockPos log = findNearestLog(bird.level(), bird.blockPosition(), 2);
            if (log == null) {
                data.putLong(DATA_PREFIX + "woodpecker_next_seek", now + 40);
                return;
            }
            if (bird.distanceToSqr(Vec3.atCenterOf(log)) > 4.0D) {
                bird.getNavigation().moveTo(log.getX() + 0.5D, log.getY() + 1.0D, log.getZ() + 0.5D, 1.0D);
                return;
            }
            Direction face = preferredPerchFace(log, bird.blockPosition());
            BlockPos perch = perchPosition(bird.level(), log, face);
            if (perch == null) {
                data.putLong(DATA_PREFIX + "woodpecker_next_seek", now + 40);
                return;
            }
            bird.teleportTo(perch.getX() + 0.5D, perch.getY(), perch.getZ() + 0.5D);
            bird.getNavigation().stop();
            data.putBoolean(DATA_PREFIX + "woodpecker_perching", true);
            data.putLong(DATA_PREFIX + "woodpecker_perch_pos", log.asLong());
            data.putLong(DATA_PREFIX + "woodpecker_perch_until", now + 120 + bird.getRandom().nextInt(281));
            data.putLong(DATA_PREFIX + "woodpecker_peck_start", now + 30);
            data.putLong(DATA_PREFIX + "woodpecker_peck_end", 0);
            data.putLong(DATA_PREFIX + "woodpecker_peck_next", 0);
            bird.triggerAnim("movement", "perch");
            return;
        }
        long end = data.getLong(DATA_PREFIX + "woodpecker_perch_until");
        if (now >= end) {
            clearPerch(bird, 160);
            return;
        }
        BlockPos log = BlockPos.of(data.getLong(DATA_PREFIX + "woodpecker_perch_pos"));
        if (!isLog(bird.level(), log)) {
            clearPerch(bird, 40);
            return;
        }
        Direction face = preferredPerchFace(log, bird.blockPosition());
        BlockPos perch = perchPosition(bird.level(), log, face);
        if (perch == null) {
            clearPerch(bird, 40);
            return;
        }
        bird.teleportTo(perch.getX() + 0.5D, perch.getY(), perch.getZ() + 0.5D);
        long peckEnd = data.getLong(DATA_PREFIX + "woodpecker_peck_end");
        long peckNext = data.getLong(DATA_PREFIX + "woodpecker_peck_next");
        if (peckEnd == 0 && now >= data.getLong(DATA_PREFIX + "woodpecker_peck_start")) {
            data.putLong(DATA_PREFIX + "woodpecker_peck_end", now + 25);
            bird.triggerAnim("movement", "peck");
        } else if (peckEnd != 0 && now >= peckEnd) {
            data.putLong(DATA_PREFIX + "woodpecker_peck_end", 0);
            if (tapSappyLog(bird, log)) {
                clearPerch(bird, 160);
                return;
            }
            data.putLong(DATA_PREFIX + "woodpecker_peck_next", now + 20 + bird.getRandom().nextInt(61));
            bird.triggerAnim("movement", "perch");
        } else if (peckNext != 0 && now >= peckNext) {
            data.putLong(DATA_PREFIX + "woodpecker_peck_next", 0);
            data.putLong(DATA_PREFIX + "woodpecker_peck_end", now + 25);
            bird.triggerAnim("movement", "peck");
        }
    }

    private static void clearPerch(NaturalistMob bird, int cooldown) {
        CompoundTag data = bird.getPersistentData();
        data.putBoolean(DATA_PREFIX + "woodpecker_perching", false);
        data.remove(DATA_PREFIX + "woodpecker_perch_pos");
        data.remove(DATA_PREFIX + "woodpecker_perch_until");
        data.remove(DATA_PREFIX + "woodpecker_peck_start");
        data.remove(DATA_PREFIX + "woodpecker_peck_end");
        data.remove(DATA_PREFIX + "woodpecker_peck_next");
        data.putLong(DATA_PREFIX + "woodpecker_next_seek", bird.level().getGameTime() + cooldown);
        bird.stopTriggeredAnimation("movement", null);
        bird.getNavigation().stop();
    }

    private static BlockPos findNearestLog(Level level, BlockPos origin, int radius) {
        List<BlockPos> candidates = new ArrayList<>();
        for (int dx = -radius; dx <= radius; dx++) {
            for (int dy = -radius; dy <= radius; dy++) {
                for (int dz = -radius; dz <= radius; dz++) {
                    if (dx * dx + dy * dy + dz * dz > radius * radius) {
                        continue;
                    }
                    BlockPos pos = origin.offset(dx, dy, dz);
                    if (isLog(level, pos)) {
                        candidates.add(pos);
                    }
                }
            }
        }
        return candidates.stream().min(Comparator.comparingDouble(pos -> pos.distSqr(origin))).orElse(null);
    }

    private static boolean isLog(Level level, BlockPos pos) {
        if (!level.isLoaded(pos)) {
            return false;
        }
        BlockState state = level.getBlockState(pos);
        ResourceLocation id = BuiltInRegistries.BLOCK.getKey(state.getBlock());
        return state.is(BlockTags.LOGS) || id != null && id.getPath().endsWith("_log");
    }

    private static Direction preferredPerchFace(BlockPos log, BlockPos bird) {
        int dx = bird.getX() - log.getX();
        int dz = bird.getZ() - log.getZ();
        if (bird.getY() > log.getY() + 1
            && Math.abs(bird.getY() - log.getY()) > Math.max(Math.abs(dx), Math.abs(dz))) {
            return Direction.UP;
        }
        return Math.abs(dx) >= Math.abs(dz)
            ? (dx >= 0 ? Direction.EAST : Direction.WEST)
            : (dz >= 0 ? Direction.SOUTH : Direction.NORTH);
    }

    private static BlockPos perchPosition(Level level, BlockPos log, Direction face) {
        BlockPos feet = face == Direction.UP ? log.above() : log.relative(face).above();
        if (level.isLoaded(feet) && level.getBlockState(feet).isAir()
            && level.getBlockState(feet.above()).isAir()) {
            return feet;
        }
        return null;
    }

    private static boolean tapSappyLog(NaturalistMob bird, BlockPos pos) {
        Level level = bird.level();
        ResourceLocation id = BuiltInRegistries.BLOCK.getKey(level.getBlockState(pos).getBlock());
        if (id == null || !id.equals(new ResourceLocation(NBPort.MOD_ID, "sappy_maple_log"))) {
            return false;
        }
        BlockState state = level.getBlockState(pos);
        Property<?> property = state.getBlock().getStateDefinition().getProperty("tapped");
        if (property instanceof IntegerProperty integerProperty) {
            if (state.getValue(integerProperty) != 0) {
                return false;
            }
            level.setBlock(pos, state.setValue(integerProperty, 1), 3);
        } else if (property instanceof BooleanProperty booleanProperty) {
            if (state.getValue(booleanProperty)) {
                return false;
            }
            level.setBlock(pos, state.setValue(booleanProperty, true), 3);
        } else {
            return false;
        }
        Item syrup = BuiltInRegistries.ITEM.get(new ResourceLocation(NBPort.MOD_ID, "syrup_drop"));
        if (syrup != Items.AIR) {
            bird.spawnAtLocation(syrup);
        }
        return true;
    }







    private static SoundEvent sound(String path) {
        ResourceLocation id = new ResourceLocation(NBPort.MOD_ID, path);
        return BuiltInRegistries.SOUND_EVENT.getOptional(id).orElse(null);
    }

}
