package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.registry.GeneratedNaturalistEntities;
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
import net.minecraft.world.entity.EntityType;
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
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.event.entity.living.LivingDeathEvent;
import net.minecraftforge.event.entity.living.LivingHurtEvent;
import net.minecraftforge.event.entity.player.PlayerInteractEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;

@Mod.EventBusSubscriber(modid = NBPort.MOD_ID, bus = Mod.EventBusSubscriber.Bus.FORGE)
public final class NaturalistSpeciesBehavior {
    private static final String DATA_PREFIX = "nbport_species_";
    private static final Set<String> MOTHLIGHTS = Set.of(
        "minecraft:torch",
        "minecraft:soul_torch",
        "minecraft:redstone_torch",
        "minecraft:lantern",
        "minecraft:soul_lantern",
        "minecraft:glowstone",
        "minecraft:sea_lantern",
        "minecraft:lit_redstone_lamp",
        "minecraft:lit_pumpkin",
        "minecraft:shroomlight",
        "minecraft:end_rod",
        "minecraft:ochre_froglight",
        "minecraft:verdant_froglight",
        "minecraft:pearlescent_froglight"
    );
    private static final Map<ServerLevel, List<PendingJellySplit>> JELLY_SPLITS = new HashMap<>();

    private NaturalistSpeciesBehavior() {}

    public static void tick(NaturalistMob mob) {
        if (mob.level().isClientSide || mob.tickCount % 2 != 0) {
            return;
        }
        switch (mob.getDefinition().id()) {
            case "wooly_rhino" -> tickRhino(mob);
            case "salamander" -> tickSalamander(mob);
            case "woodpecker" -> tickWoodpecker(mob);
            case "moth" -> tickMoth(mob);
            case "jelly" -> tickJelly(mob);
            case "giant_squid" -> tickGiantSquid(mob);
            case "crocodile" -> tickCrocodile(mob);
            case "tumbleweed" -> tickTumbleweed(mob);
            case "sea_lion", "leatherback_sea_turtle" -> tickAmphibianTransition(mob);
            case "billy_goat" -> tickBillyGoat(mob);
            case "buffalo", "gazelle", "okapi" -> tickHerdAnimal(mob);
            case "dodo_bird" -> tickTimedIdle(mob, 160, 440, 32, "idle_event");
            case "sabertooth_tiger" -> tickSabertooth(mob);
            case "lava_snail" -> tickLavaSnail(mob);
        }
    }

    @SubscribeEvent
    public static void onLivingHurt(LivingHurtEvent event) {
        handleRhinoRamHit(event);
        if (!(event.getEntity() instanceof NaturalistMob mob)) {
            return;
        }
        String id = mob.getDefinition().id();
        if ("tumbleweed".equals(id)) {
            event.setCanceled(true);
            shatterTumbleweed(mob, false, true);
            return;
        }
        if ("billy_goat".equals(id)) {
            startGoatFaint(mob);
        } else if ("buffalo".equals(id) || "gazelle".equals(id) || "okapi".equals(id)) {
            startHerdPanic(mob);
        } else if ("wooly_rhino".equals(id)) {
            angerRhinoHerd(mob, event.getSource().getEntity());
        } else if ("giant_squid".equals(id)) {
            provokeGiantSquid(mob, event);
        } else if ("woodpecker".equals(id)
            && mob.getPersistentData().getBoolean(DATA_PREFIX + "woodpecker_perching")) {
            clearPerch(mob, 160);
        }
    }

    @SubscribeEvent
    public static void onLivingDeath(LivingDeathEvent event) {
        Entity killer = event.getSource().getEntity();
        if (killer instanceof NaturalistMob crocodile && "crocodile".equals(crocodile.getDefinition().id())) {
            beginCrocodileCooldown(crocodile);
        }
        if (!(event.getEntity() instanceof NaturalistMob mob)) {
            return;
        }
        String id = mob.getDefinition().id();
        if ("jelly".equals(id) && mob.level() instanceof ServerLevel level) {
            int size = mob.getJellySize();
            if (size > 0) {
                JELLY_SPLITS.computeIfAbsent(level, ignored -> new ArrayList<>()).add(
                    new PendingJellySplit(level.getGameTime() + 20, mob.blockPosition(), size - 1)
                );
            }
        } else if ("salamander".equals(id)) {
            removeOwnedLight(mob);
        } else if ("tumbleweed".equals(id)) {
            if (!mob.getPersistentData().getBoolean(DATA_PREFIX + "tumbleweed_shattered")) {
                dropSticks(mob, true);
            }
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
        if (("coelacanth".equals(id) || "silverside".equals(id)) && held.is(Items.WATER_BUCKET)) {
            String bucketId = "coelacanth".equals(id) ? "coelacanth_bucket" : "silverside_bucket";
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
        if ("jelly".equals(id) && held.is(Items.WATER_BUCKET)) {
            String bucketName = switch (mob.getJellySize()) {
                case 0 -> "bucket_jelly_small";
                case 2 -> "bucket_jelly_large";
                default -> "bucket_jelly";
            };
            Item bucket = BuiltInRegistries.ITEM.get(new ResourceLocation(NBPort.MOD_ID, bucketName));
            if (bucket == Items.AIR) {
                return;
            }
            ItemStack bucketStack = new ItemStack(bucket);
            Player player = event.getEntity();
            if (player.getAbilities().instabuild) {
                if (!player.getInventory().add(bucketStack)) {
                    player.drop(bucketStack, false);
                }
            } else {
                player.setItemInHand(event.getHand(), bucketStack);
            }
            mob.discard();
            event.setCanceled(true);
            player.swing(event.getHand());
        }
    }

    @SubscribeEvent
    public static void onLevelTick(TickEvent.LevelTickEvent event) {
        if (event.phase != TickEvent.Phase.END || !(event.level instanceof ServerLevel level)) {
            return;
        }
        List<PendingJellySplit> pending = JELLY_SPLITS.get(level);
        if (pending == null || pending.isEmpty()) {
            return;
        }
        Iterator<PendingJellySplit> iterator = pending.iterator();
        while (iterator.hasNext()) {
            PendingJellySplit split = iterator.next();
            if (level.getGameTime() < split.dueTick()) {
                continue;
            }
            iterator.remove();
            int count = 2 + level.random.nextInt(3);
            for (int i = 0; i < count; i++) {
                spawnJelly(level, split.position(), split.childSize());
            }
        }
        if (pending.isEmpty()) {
            JELLY_SPLITS.remove(level);
        }
    }

    private static void spawnJelly(ServerLevel level, BlockPos position, int size) {
        EntityType<NaturalistMob> type = GeneratedNaturalistEntities.types().get("jelly").get();
        NaturalistMob jelly = type.create(level);
        if (jelly == null) {
            return;
        }
        jelly.setJellySize(size);
        jelly.moveTo(position.getX() + 0.5D, position.getY(), position.getZ() + 0.5D, level.random.nextFloat() * 360.0F, 0.0F);
        level.addFreshEntity(jelly);
    }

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

    private static void provokeGiantSquid(NaturalistMob squid, LivingHurtEvent event) {
        double remainingHealth = squid.getHealth() - event.getAmount();
        double threshold = squid.getMaxHealth() / 3.0D;
        Entity attacker = event.getSource().getEntity();
        if (remainingHealth <= threshold) {
            squid.getPersistentData().putLong(DATA_PREFIX + "squid_flee_until", squid.level().getGameTime() + 120);
            if (attacker != null) {
                squid.getPersistentData().putDouble(DATA_PREFIX + "squid_flee_x", attacker.getX());
                squid.getPersistentData().putDouble(DATA_PREFIX + "squid_flee_z", attacker.getZ());
            }
            squid.setTarget(null);
            squid.getNavigation().stop();
        } else if (attacker instanceof LivingEntity living) {
            squid.setTarget(living);
        }
    }






    private static void tickJelly(NaturalistMob jelly) {
        if (jelly.isInWaterOrBubble() || !jelly.onGround()) {
            return;
        }
        CompoundTag data = jelly.getPersistentData();
        long now = jelly.level().getGameTime();
        long nextJump = data.getLong(DATA_PREFIX + "jelly_next_jump");
        if (now < nextJump) {
            return;
        }

        LivingEntity target = jelly.getTarget();
        boolean aggressive = target != null && target.isAlive();
        int delay = aggressive
            ? 3 + jelly.getRandom().nextInt(8)
            : 10 + jelly.getRandom().nextInt(21);
        data.putLong(DATA_PREFIX + "jelly_next_jump", now + delay);

        double jumpPower = switch (jelly.getJellySize()) {
            case 0 -> 0.42D;
            case 2 -> 0.62D;
            default -> 0.50D;
        };
        Vec3 horizontal;
        if (aggressive) {
            horizontal = new Vec3(target.getX() - jelly.getX(), 0.0D, target.getZ() - jelly.getZ());
            if (horizontal.lengthSqr() > 1.0E-5D) {
                horizontal = horizontal.normalize().scale(0.14D + jelly.getJellySize() * 0.035D);
            }
        } else {
            horizontal = new Vec3(
                jelly.getRandom().nextDouble() - 0.5D,
                0.0D,
                jelly.getRandom().nextDouble() - 0.5D
            ).normalize().scale(0.08D + jelly.getJellySize() * 0.025D);
        }
        Vec3 current = jelly.getDeltaMovement();
        jelly.setDeltaMovement(horizontal.x, Math.max(current.y, jumpPower), horizontal.z);
        jelly.hasImpulse = true;
    }

    private static void tickLavaSnail(NaturalistMob snail) {
        CompoundTag data = snail.getPersistentData();
        long now = snail.level().getGameTime();
        long hiddenUntil = data.getLong(DATA_PREFIX + "snail_hidden_until");
        if (hiddenUntil > now) {
            return;
        }
        if (hiddenUntil != 0L) {
            data.remove(DATA_PREFIX + "snail_hidden_until");
            snail.triggerAnim("movement", "unhide");
        }
        long nextHide = data.getLong(DATA_PREFIX + "snail_next_hide");
        if (now < nextHide) {
            return;
        }
        data.putLong(DATA_PREFIX + "snail_next_hide", now + 20L + snail.getRandom().nextInt(31));
        data.putLong(DATA_PREFIX + "snail_hidden_until", now + 80L + snail.getRandom().nextInt(61));
        snail.triggerAnim("movement", "hide");
    }

    private static void tickBillyGoat(NaturalistMob goat) {
        CompoundTag data = goat.getPersistentData();
        long now = goat.level().getGameTime();
        String eligibleKey = DATA_PREFIX + "goat_faint_eligible";
        if (!data.contains(eligibleKey)) {
            data.putBoolean(eligibleKey, goat.getRandom().nextFloat() < 0.05F);
        }
        long faintUntil = data.getLong(DATA_PREFIX + "goat_faint_until");
        if (faintUntil > now) {
            goat.getNavigation().stop();
            goat.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.MOVEMENT_SPEED).setBaseValue(0.0D);
            if (now + 20 >= faintUntil) {
                goat.triggerAnim("movement", "faint_loop");
            }
            return;
        }
        if (faintUntil != 0L) {
            data.remove(DATA_PREFIX + "goat_faint_until");
            data.putBoolean(eligibleKey, true);
            goat.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.MOVEMENT_SPEED)
                .setBaseValue(goat.getDefinition().speed());
            goat.stopTriggeredAnimation("movement", null);
        }
        tickTimedIdle(goat, 240, 600, 80, "grazing");
    }

    private static void startGoatFaint(NaturalistMob goat) {
        CompoundTag data = goat.getPersistentData();
        String eligibleKey = DATA_PREFIX + "goat_faint_eligible";
        if (!data.getBoolean(eligibleKey) || data.getLong(DATA_PREFIX + "goat_faint_until") > goat.level().getGameTime()) {
            return;
        }
        data.putBoolean(eligibleKey, false);
        data.putLong(DATA_PREFIX + "goat_faint_until", goat.level().getGameTime() + 100L);
        goat.getNavigation().stop();
        goat.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.MOVEMENT_SPEED).setBaseValue(0.0D);
        goat.triggerAnim("movement", "faint");
    }

    private static void startHerdPanic(NaturalistMob animal) {
        animal.getPersistentData().putLong(DATA_PREFIX + "herd_panic_until", animal.level().getGameTime() + 100L);
        animal.triggerAnim("movement", "panic");
    }

    private static void tickHerdAnimal(NaturalistMob animal) {
        CompoundTag data = animal.getPersistentData();
        long now = animal.level().getGameTime();
        long panicUntil = data.getLong(DATA_PREFIX + "herd_panic_until");
        if (panicUntil > now) {
            double radius = "gazelle".equals(animal.getDefinition().id()) ? 10.0D : 16.0D;
            AABB area = animal.getBoundingBox().inflate(radius);
            List<LivingEntity> threats = animal.level().getEntitiesOfClass(
                LivingEntity.class,
                area,
                candidate -> isHerdThreat(animal, candidate)
            );
            if (!threats.isEmpty()) {
                LivingEntity threat = threats.stream()
                    .min(Comparator.comparingDouble(animal::distanceToSqr))
                    .orElse(null);
                if (threat != null) {
                    Vec3 away = animal.position().subtract(threat.position());
                    away = new Vec3(away.x, 0.0D, away.z);
                    if (away.lengthSqr() > 1.0E-5D) {
                        away = away.normalize().scale(animal.getDefinition().speed() * 1.4D);
                        Vec3 current = animal.getDeltaMovement();
                        animal.setDeltaMovement(away.x, current.y, away.z);
                        animal.hasImpulse = true;
                    }
                }
            }
        } else if (panicUntil != 0L) {
            data.remove(DATA_PREFIX + "herd_panic_until");
            animal.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.MOVEMENT_SPEED)
                .setBaseValue(animal.getDefinition().speed());
            animal.stopTriggeredAnimation("movement", "panic");
        }
        long minCooldown = "buffalo".equals(animal.getDefinition().id()) ? 300L
            : "gazelle".equals(animal.getDefinition().id()) ? 240L : 300L;
        long maxCooldown = "buffalo".equals(animal.getDefinition().id()) ? 700L
            : "gazelle".equals(animal.getDefinition().id()) ? 600L : 700L;
        tickTimedIdle(animal, (int)minCooldown, (int)maxCooldown, 54, "idle_event");
        if (now % 100L == 0L && animal.getTarget() == null) {
            if (animal.getRandom().nextFloat() < 0.08F) {
                animal.triggerAnim("movement", "grazing");
            }
        }
    }

    private static boolean isHerdThreat(NaturalistMob animal, LivingEntity candidate) {
        if (candidate == animal || !candidate.isAlive()) {
            return false;
        }
        String id = animal.getDefinition().id();
        if ("buffalo".equals(id) || "okapi".equals(id)) {
            return candidate instanceof NaturalistMob other
                && id.equals(other.getDefinition().id());
        }
        if (candidate instanceof Player) {
            return true;
        }
        if (candidate instanceof NaturalistMob other) {
            return other.getDefinition().families().contains("predator")
                || "crocodile".equals(other.getDefinition().id());
        }
        return candidate instanceof net.minecraft.world.entity.animal.Wolf;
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

    private static void tickTumbleweed(NaturalistMob tumbleweed) {
        if (tumbleweed.isInWaterOrBubble()) {
            shatterTumbleweed(tumbleweed, true, false);
            return;
        }
        AABB contactArea = tumbleweed.getBoundingBox().inflate(1.0D);
        List<Player> players = tumbleweed.level().getEntitiesOfClass(Player.class, contactArea);
        boolean scratched = false;
        for (Player player : players) {
            if (player.distanceToSqr(tumbleweed) <= 1.0D) {
                player.hurt(tumbleweed.level().damageSources().generic(), 2.0F);
                scratched = true;
            }
        }
        if (scratched) {
            shatterTumbleweed(tumbleweed, true, true);
        }
    }

    private static void shatterTumbleweed(NaturalistMob tumbleweed, boolean withSound, boolean withDrops) {
        CompoundTag data = tumbleweed.getPersistentData();
        if (data.getBoolean(DATA_PREFIX + "tumbleweed_shattered")) {
            return;
        }
        data.putBoolean(DATA_PREFIX + "tumbleweed_shattered", true);
        if (withDrops) {
            dropSticks(tumbleweed, true);
        }
        if (withSound) {
            tumbleweed.level().playSound(
                null,
                tumbleweed.blockPosition(),
                SoundEvents.GRASS_BREAK,
                SoundSource.BLOCKS,
                0.8F,
                0.9F + tumbleweed.getRandom().nextFloat() * 0.2F
            );
        }
        tumbleweed.discard();
    }

    private static void dropSticks(NaturalistMob tumbleweed, boolean randomAmount) {
        int count = randomAmount ? 1 + tumbleweed.getRandom().nextInt(3) : 1;
        for (int i = 0; i < count; i++) {
            tumbleweed.spawnAtLocation(Items.STICK);
        }
    }

    private static void tickGiantSquid(NaturalistMob squid) {
        CompoundTag data = squid.getPersistentData();
        long until = data.getLong(DATA_PREFIX + "squid_flee_until");
        if (until <= squid.level().getGameTime()) {
            if (until != 0) {
                data.remove(DATA_PREFIX + "squid_flee_until");
                data.remove(DATA_PREFIX + "squid_flee_x");
                data.remove(DATA_PREFIX + "squid_flee_z");
            }
            return;
        }
        double dx = squid.getX() - data.getDouble(DATA_PREFIX + "squid_flee_x");
        double dz = squid.getZ() - data.getDouble(DATA_PREFIX + "squid_flee_z");
        Vec3 away = new Vec3(dx, 0, dz);
        if (away.lengthSqr() < 1.0E-4D) {
            away = new Vec3(squid.getRandom().nextDouble() - 0.5D, 0, squid.getRandom().nextDouble() - 0.5D);
        }
        away = away.normalize().scale(0.28D);
        Vec3 velocity = squid.getDeltaMovement();
        squid.setDeltaMovement(away.x, velocity.y, away.z);
        squid.hasImpulse = true;
        squid.getNavigation().stop();
    }

    public static boolean isCrocodileHunting(NaturalistMob crocodile) {
        CompoundTag data = crocodile.getPersistentData();
        return data.getLong(DATA_PREFIX + "crocodile_hunt_until") > crocodile.level().getGameTime()
            && data.getLong(DATA_PREFIX + "crocodile_cooldown_until") <= crocodile.level().getGameTime();
    }

    private static void beginCrocodileCooldown(NaturalistMob crocodile) {
        long now = crocodile.level().getGameTime();
        crocodile.getPersistentData().remove(DATA_PREFIX + "crocodile_hunt_until");
        crocodile.getPersistentData().putLong(
            DATA_PREFIX + "crocodile_cooldown_until",
            now + 900L + crocodile.getRandom().nextInt(901)
        );
        crocodile.setTarget(null);
        crocodile.getNavigation().stop();
    }

    private static void tickCrocodile(NaturalistMob crocodile) {
        CompoundTag data = crocodile.getPersistentData();
        long now = crocodile.level().getGameTime();
        long huntUntil = data.getLong(DATA_PREFIX + "crocodile_hunt_until");
        long cooldownUntil = data.getLong(DATA_PREFIX + "crocodile_cooldown_until");
        if (huntUntil == 0L && cooldownUntil == 0L) {
            data.putLong(DATA_PREFIX + "crocodile_hunt_until", now + 600L + crocodile.getRandom().nextInt(601));
            return;
        }
        if (huntUntil > 0L && now >= huntUntil) {
            beginCrocodileCooldown(crocodile);
            return;
        }
        if (cooldownUntil > now) {
            crocodile.setTarget(null);
            if (crocodile.getNavigation().isDone() && now % 40L == 0L) {
                BlockPos land = findNearbyLand(crocodile);
                if (land != null) {
                    crocodile.getNavigation().moveTo(land.getX() + 0.5D, land.getY(), land.getZ() + 0.5D, 0.8D);
                }
            }
            return;
        }
        if (cooldownUntil > 0L) {
            data.remove(DATA_PREFIX + "crocodile_cooldown_until");
            data.putLong(DATA_PREFIX + "crocodile_hunt_until", now + 600L + crocodile.getRandom().nextInt(601));
            huntUntil = data.getLong(DATA_PREFIX + "crocodile_hunt_until");
        }
        if (huntUntil > now && crocodile.getNavigation().isDone() && now % 40L == 0L) {
            BlockPos water = findNearbyWater(crocodile);
            if (water != null) {
                crocodile.getNavigation().moveTo(water.getX() + 0.5D, water.getY(), water.getZ() + 0.5D, 0.8D);
            }
        }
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

    private static void tickMoth(NaturalistMob moth) {
        CompoundTag data = moth.getPersistentData();
        long dayTime = moth.level().getDayTime() % 24000L;
        boolean night = dayTime >= 13000L && dayTime < 23000L;
        long now = moth.level().getGameTime();
        if (!night) {
            clearMothOrbit(moth);
            data.remove(DATA_PREFIX + "moth_next_search");
            data.putLong(DATA_PREFIX + "moth_cooldown", now + 100 + moth.getRandom().nextInt(101));
            return;
        }
        long orbitEnd = data.getLong(DATA_PREFIX + "moth_orbit_end");
        if (orbitEnd > now) {
            BlockPos light = BlockPos.of(data.getLong(DATA_PREFIX + "moth_light_pos"));
            if (!isMothLight(moth.level(), light)) {
                clearMothOrbit(moth);
                data.putLong(DATA_PREFIX + "moth_cooldown", now + 100 + moth.getRandom().nextInt(101));
                return;
            }
            double cx = data.getDouble(DATA_PREFIX + "moth_orbit_x");
            double cy = data.getDouble(DATA_PREFIX + "moth_orbit_y");
            double cz = data.getDouble(DATA_PREFIX + "moth_orbit_z");
            double radius = data.getDouble(DATA_PREFIX + "moth_orbit_radius");
            double angle = data.getDouble(DATA_PREFIX + "moth_orbit_angle") + Math.PI * 4.0D / 80.0D;
            data.putDouble(DATA_PREFIX + "moth_orbit_angle", angle);
            moth.teleportTo(cx + Math.cos(angle) * radius, cy + Math.sin(angle * 2.0D) * 0.1D, cz + Math.sin(angle) * radius);
            moth.setYRot((float)(angle * 180.0D / Math.PI));
            moth.setDeltaMovement(Vec3.ZERO);
            return;
        }
        if (now < data.getLong(DATA_PREFIX + "moth_cooldown")
            || now < data.getLong(DATA_PREFIX + "moth_next_search")) {
            return;
        }
        data.putLong(DATA_PREFIX + "moth_next_search", now + 20L);
        if (moth.getRandom().nextFloat() >= 0.5F) {
            return;
        }
        BlockPos light = findNearbyMothLight(moth.level(), moth.blockPosition(), 12, 6);
        if (light == null) {
            return;
        }
        double x = light.getX() + 0.5D;
        double y = light.getY() + 1.5D;
        double z = light.getZ() + 0.5D;
        if (moth.distanceToSqr(x, y, z) > 2.25D) {
            moth.getNavigation().moveTo(x, y, z, 1.0D);
            return;
        }
        if (!hasMothHoverSpace(moth.level(), light)) {
            data.putLong(DATA_PREFIX + "moth_cooldown", now + 100 + moth.getRandom().nextInt(101));
            return;
        }
        double radius = hasMothOrbitSpace(moth.level(), light) ? 0.85D : 0.0D;
        data.putLong(DATA_PREFIX + "moth_light_pos", light.asLong());
        data.putLong(DATA_PREFIX + "moth_orbit_end", now + 160 + moth.getRandom().nextInt(161));
        data.putDouble(DATA_PREFIX + "moth_orbit_x", x);
        data.putDouble(DATA_PREFIX + "moth_orbit_y", y);
        data.putDouble(DATA_PREFIX + "moth_orbit_z", z);
        data.putDouble(DATA_PREFIX + "moth_orbit_radius", radius);
        data.putDouble(DATA_PREFIX + "moth_orbit_angle", moth.getRandom().nextDouble() * Math.PI * 2.0D);
        moth.getNavigation().stop();
    }

    private static BlockPos findNearbyMothLight(Level level, BlockPos origin, int radius, int verticalRadius) {
        BlockPos best = null;
        double bestDistance = Double.MAX_VALUE;
        for (int dy = -verticalRadius; dy <= verticalRadius; dy++) {
            for (int dx = -radius; dx <= radius; dx++) {
                for (int dz = -radius; dz <= radius; dz++) {
                    BlockPos pos = origin.offset(dx, dy, dz);
                    if (!isMothLight(level, pos)) {
                        continue;
                    }
                    double distance = pos.distSqr(origin);
                    if (distance < bestDistance) {
                        bestDistance = distance;
                        best = pos;
                    }
                }
            }
        }
        return best;
    }

    private static boolean isMothLight(Level level, BlockPos pos) {
        if (!level.isLoaded(pos)) {
            return false;
        }
        ResourceLocation id = BuiltInRegistries.BLOCK.getKey(level.getBlockState(pos).getBlock());
        return id != null && MOTHLIGHTS.contains(id.toString());
    }

    private static boolean hasMothHoverSpace(Level level, BlockPos light) {
        BlockPos above = light.above();
        return level.isLoaded(above) && level.getBlockState(above).isAir();
    }

    private static boolean hasMothOrbitSpace(Level level, BlockPos light) {
        BlockPos above = light.above();
        if (!hasMothHoverSpace(level, light)) {
            return false;
        }
        for (int dx = -1; dx <= 1; dx++) {
            for (int dz = -1; dz <= 1; dz++) {
                if (dx == 0 && dz == 0) {
                    continue;
                }
                BlockPos side = above.offset(dx, 0, dz);
                if (!level.isLoaded(side) || !level.getBlockState(side).isAir()) {
                    return false;
                }
            }
        }
        return true;
    }

    private static void clearMothOrbit(NaturalistMob moth) {
        CompoundTag data = moth.getPersistentData();
        for (String key : List.of("orbit_end", "orbit_x", "orbit_y", "orbit_z", "orbit_radius", "orbit_angle", "light_pos")) {
            data.remove(DATA_PREFIX + "moth_" + key);
        }
        moth.getNavigation().stop();
    }

    private static SoundEvent sound(String path) {
        ResourceLocation id = new ResourceLocation(NBPort.MOD_ID, path);
        return BuiltInRegistries.SOUND_EVENT.getOptional(id).orElse(null);
    }

    private record PendingJellySplit(long dueTick, BlockPos position, int childSize) {}
}
