package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.registry.GeneratedNaturalistEntities;
import dev.xine.nbport.registry.GeneratedNaturalistSounds;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.AgeableMob;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EntityDimensions;
import net.minecraft.world.entity.Pose;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.control.FlyingMoveControl;
import net.minecraft.world.entity.ai.goal.BreedGoal;
import net.minecraft.world.entity.ai.goal.FloatGoal;
import net.minecraft.world.entity.ai.goal.FollowParentGoal;
import net.minecraft.world.entity.ai.goal.LookAtPlayerGoal;
import net.minecraft.world.entity.ai.goal.MeleeAttackGoal;
import net.minecraft.world.entity.ai.goal.PanicGoal;
import net.minecraft.world.entity.ai.goal.RandomLookAroundGoal;
import net.minecraft.world.entity.ai.goal.RandomSwimmingGoal;
import net.minecraft.world.entity.ai.goal.WaterAvoidingRandomFlyingGoal;
import net.minecraft.world.entity.ai.goal.WaterAvoidingRandomStrollGoal;
import net.minecraft.world.entity.ai.goal.target.HurtByTargetGoal;
import net.minecraft.world.entity.ai.goal.target.NearestAttackableTargetGoal;
import net.minecraft.world.entity.ai.navigation.AmphibiousPathNavigation;
import net.minecraft.world.entity.ai.navigation.FlyingPathNavigation;
import net.minecraft.world.entity.ai.navigation.GroundPathNavigation;
import net.minecraft.world.entity.ai.navigation.PathNavigation;
import net.minecraft.world.entity.ai.navigation.WaterBoundPathNavigation;
import net.minecraft.world.entity.animal.AbstractFish;
import net.minecraft.world.entity.animal.Animal;
import net.minecraft.world.entity.animal.Rabbit;
import net.minecraft.world.entity.animal.Sheep;
import net.minecraft.world.entity.monster.Monster;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraftforge.registries.RegistryObject;
import software.bernie.geckolib.animatable.GeoEntity;
import software.bernie.geckolib.core.animatable.instance.AnimatableInstanceCache;
import software.bernie.geckolib.core.animation.AnimatableManager;
import software.bernie.geckolib.core.animation.AnimationController;
import software.bernie.geckolib.core.animation.RawAnimation;
import software.bernie.geckolib.core.object.PlayState;
import software.bernie.geckolib.util.GeckoLibUtil;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class NaturalistMob extends Animal implements GeoEntity {
    private static final Map<String, RawAnimation> ANIMATION_CACHE = new ConcurrentHashMap<>();
    private static final EntityDataAccessor<Integer> JELLY_SIZE = SynchedEntityData.defineId(NaturalistMob.class, EntityDataSerializers.INT);
    private static final EntityDataAccessor<String> CLIMATE_VARIANT = SynchedEntityData.defineId(NaturalistMob.class, EntityDataSerializers.STRING);
    private static final EntityDataAccessor<String> HORN_VARIANT = SynchedEntityData.defineId(NaturalistMob.class, EntityDataSerializers.STRING);
    private static final EntityDataAccessor<Integer> TEMPERATE_VARIANT = SynchedEntityData.defineId(NaturalistMob.class, EntityDataSerializers.INT);
    private static final EntityDataAccessor<Boolean> SALAMANDER_FUELED = SynchedEntityData.defineId(NaturalistMob.class, EntityDataSerializers.BOOLEAN);
    private static final EntityDataAccessor<Boolean> SOURCE_SLEEPING = SynchedEntityData.defineId(NaturalistMob.class, EntityDataSerializers.BOOLEAN);

    private final AnimatableInstanceCache animationCache = GeckoLibUtil.createInstanceCache(this);
    private final NaturalistMobDefinition definition;
    private boolean juvenileProfileApplied;
    private boolean sourceVariantsInitialized;

    public NaturalistMob(EntityType<? extends NaturalistMob> type, Level level) {
        super(type, level);
        ResourceLocation key = BuiltInRegistries.ENTITY_TYPE.getKey(type);
        String id = key == null ? "" : key.getPath();
        this.definition = GeneratedNaturalistEntities.definition(id);
        if (this.definition == null) {
            throw new IllegalStateException("Missing generated Naturalist mob definition for " + id);
        }
        if ("jelly".equals(this.definition.id())) {
            int roll = level.random.nextInt(6);
            setJellySize(roll < 2 ? 0 : roll < 5 ? 1 : 2);
        }
        if (this.definition.babySpawnChance() > 0.0D
            && level.random.nextFloat() < this.definition.babySpawnChance()) {
            this.setAge(-this.definition.babyAgeTicks());
            this.juvenileProfileApplied = false;
        }
        if (this.definition.flying()) {
            this.moveControl = new FlyingMoveControl(this, 20, true);
            this.setNoGravity(true);
        }
        this.navigation = createNavigation(level);
    }

    private NaturalistMobDefinition definitionData() {
        if (this.definition != null) {
            return this.definition;
        }
        ResourceLocation key = BuiltInRegistries.ENTITY_TYPE.getKey(this.getType());
        return key == null ? null : GeneratedNaturalistEntities.definition(key.getPath());
    }

    public NaturalistMobDefinition getDefinition() {
        return definitionData();
    }


    @Override
    protected void defineSynchedData() {
        super.defineSynchedData();
        this.entityData.define(JELLY_SIZE, 1);
        this.entityData.define(CLIMATE_VARIANT, "temperate");
        this.entityData.define(HORN_VARIANT, "straight");
        this.entityData.define(TEMPERATE_VARIANT, 0);
        this.entityData.define(SALAMANDER_FUELED, false);
        this.entityData.define(SOURCE_SLEEPING, false);
    }

    public int getJellySize() {
        return this.entityData.get(JELLY_SIZE);
    }


    public String getClimateVariant() {
        return this.entityData.get(CLIMATE_VARIANT);
    }

    public void setClimateVariant(String variant) {
        String value = switch (variant == null ? "" : variant) {
            case "warm", "cold" -> variant;
            default -> "temperate";
        };
        this.entityData.set(CLIMATE_VARIANT, value);
    }

    public String getHornVariant() {
        return this.entityData.get(HORN_VARIANT);
    }

    public void setHornVariant(String variant) {
        String value = switch (variant == null ? "" : variant) {
            case "curly", "none", "big" -> variant;
            default -> "straight";
        };
        this.entityData.set(HORN_VARIANT, value);
    }

    public int getTemperateVariant() {
        return this.entityData.get(TEMPERATE_VARIANT);
    }

    public void setTemperateVariant(int variant) {
        this.entityData.set(TEMPERATE_VARIANT, Math.floorMod(variant, 3));
    }

    public boolean isSalamanderFueled() {
        return this.entityData.get(SALAMANDER_FUELED);
    }

    public void setSalamanderFueled(boolean fueled) {
        if ("salamander".equals(this.definition.id())) {
            this.entityData.set(SALAMANDER_FUELED, fueled);
        }
    }

    public boolean isSourceSleeping() {
        return this.entityData.get(SOURCE_SLEEPING);
    }

    public void setSourceSleeping(boolean sleeping) {
        this.entityData.set(SOURCE_SLEEPING, sleeping);
    }

    public String getSourceTextureVariant() {
        String id = this.definition.id();
        if ("billy_goat".equals(id)) {
            String prefix = isBaby() ? "baby_" : "";
            if ("temperate".equals(getClimateVariant())) {
                return prefix + "temperate_" + (getTemperateVariant() + 1);
            }
            return prefix + getClimateVariant();
        }
        if ("buffalo".equals(id)) {
            return (isBaby() ? "baby_" : "") + getClimateVariant();
        }
        if ("salamander".equals(id)) {
            return isSalamanderFueled() ? "fueled" : "default";
        }
        return isBaby() ? "baby" : "default";
    }

    private void initializeSourceVariants() {
        String id = this.definition.id();
        if (!"billy_goat".equals(id) && !"buffalo".equals(id)) {
            this.sourceVariantsInitialized = true;
            return;
        }
        float temperature = this.level().getBiome(this.blockPosition()).value().getBaseTemperature();
        String climate = temperature >= 1.0F ? "warm" : temperature <= 0.15F ? "cold" : "temperate";
        setClimateVariant(climate);
        if ("billy_goat".equals(id)) {
            setTemperateVariant(this.getRandom().nextInt(3));
            setHornVariant("warm".equals(climate) ? "big" : switch (this.getRandom().nextInt(3)) {
                case 1 -> "curly";
                case 2 -> "none";
                default -> "straight";
            });
        }
        this.sourceVariantsInitialized = true;
    }

    public float getJellyScale() {
        NaturalistMobDefinition current = definitionData();
        if (current == null || !"jelly".equals(current.id())) {
            return 1.0F;
        }
        return switch (getJellySize()) {
            case 0 -> 0.5833333F;
            case 2 -> 1.4166667F;
            default -> 1.0F;
        };
    }

    public void setJellySize(int size) {
        NaturalistMobDefinition current = definitionData();
        if (current == null || !"jelly".equals(current.id())) {
            return;
        }
        int value = Math.max(0, Math.min(2, size));
        this.entityData.set(JELLY_SIZE, value);
        double health = value == 0 ? 1.0D : value == 2 ? 16.0D : 4.0D;
        double speed = value == 0 ? 0.35D : value == 2 ? 0.25D : 0.30D;
        double damage = value == 0 ? 0.0D : value == 2 ? 4.0D : 2.0D;
        getAttribute(Attributes.MAX_HEALTH).setBaseValue(health);
        getAttribute(Attributes.MOVEMENT_SPEED).setBaseValue(speed);
        getAttribute(Attributes.ATTACK_DAMAGE).setBaseValue(damage);
        getAttribute(Attributes.KNOCKBACK_RESISTANCE).setBaseValue(value == 2 ? 1.0D : 0.0D);
        setHealth((float)health);
        refreshDimensions();
    }

    @Override
    public EntityDimensions getDimensions(Pose pose) {
        EntityDimensions dimensions = super.getDimensions(pose);
        NaturalistMobDefinition current = definitionData();
        return current != null && "jelly".equals(current.id())
            ? dimensions.scale(getJellyScale())
            : dimensions;
    }

    @Override
    public void aiStep() {
        super.aiStep();
        if ("jelly".equals(this.definition.id())) {
            this.setNoGravity(this.isInWaterOrBubble());
        }
        if (!this.level().isClientSide && !this.sourceVariantsInitialized) {
            initializeSourceVariants();
        }
        if (!this.juvenileProfileApplied && this.isBaby()) {
            applyJuvenileProfile();
        } else if (this.juvenileProfileApplied && !this.isBaby()) {
            applyAdultProfile();
        }
        NaturalistSpeciesBehavior.tick(this);
    }

    private void applyJuvenileProfile() {
        double babyHealth = this.definition.babyHealth() > 0.0D
            ? this.definition.babyHealth()
            : this.definition.health();
        this.getAttribute(Attributes.MAX_HEALTH).setBaseValue(babyHealth);
        this.setHealth((float)Math.min(this.getHealth(), babyHealth));
        this.juvenileProfileApplied = true;
        this.refreshDimensions();
    }

    private void applyAdultProfile() {
        this.getAttribute(Attributes.MAX_HEALTH).setBaseValue(this.definition.health());
        this.setHealth((float)Math.min(this.getHealth(), this.definition.health()));
        this.juvenileProfileApplied = false;
        this.refreshDimensions();
    }

    private static List<Item> resolveFoodItems(List<String> identifiers) {
        List<Item> result = new ArrayList<>();
        for (String identifier : identifiers) {
            ResourceLocation id = ResourceLocation.tryParse(identifier);
            if (id == null) {
                continue;
            }
            BuiltInRegistries.ITEM.getOptional(id)
                .filter(item -> item != Items.AIR)
                .ifPresent(result::add);
        }
        return List.copyOf(result);
    }

    public static AttributeSupplier.Builder createAttributes(NaturalistMobDefinition definition) {
        AttributeSupplier.Builder attributes = Animal.createMobAttributes()
            .add(Attributes.MAX_HEALTH, definition.health())
            .add(Attributes.MOVEMENT_SPEED, definition.speed())
            .add(Attributes.ATTACK_DAMAGE, definition.attackDamage())
            .add(Attributes.FOLLOW_RANGE, 32.0D)
            .add(Attributes.KNOCKBACK_RESISTANCE, 0.0D);
        if (definition.flying()) {
            attributes.add(Attributes.FLYING_SPEED, definition.speed());
        }
        return attributes;
    }

    @Override
    protected void registerGoals() {
        NaturalistMobDefinition definition = definitionData();
        if (definition == null) {
            return;
        }

        List<Item> breedingFood = resolveFoodItems(definition.breedItems());
        List<Item> temptationFood = resolveFoodItems(definition.temptItems());
        this.goalSelector.addGoal(0, new FloatGoal(this));

        if (definition.panic()) {
            this.goalSelector.addGoal(1, new PanicGoal(this, 1.45D));
        }
        if (definition.melee()) {
            this.goalSelector.addGoal(2, new MeleeAttackGoal(this, 1.2D, true));
        }
        if (definition.breed() && !breedingFood.isEmpty()) {
            this.goalSelector.addGoal(3, new BreedGoal(this, 1.0D));
        }
        if (definition.followParent()) {
            this.goalSelector.addGoal(4, new FollowParentGoal(this, 1.1D));
        }
        if (definition.tempt() && !temptationFood.isEmpty()) {
            Item[] ingredientItems = temptationFood.toArray(Item[]::new);
            this.goalSelector.addGoal(4, new net.minecraft.world.entity.ai.goal.TemptGoal(
                this,
                1.1D,
                net.minecraft.world.item.crafting.Ingredient.of(ingredientItems),
                false
            ));
        }
        if (definition.swim() || "silverside".equals(definition.id())) {
            this.goalSelector.addGoal(5, new RandomSwimmingGoal(this, Math.max(0.1D, definition.speed()), 40));
        }
        if (definition.flying()) {
            this.goalSelector.addGoal(6, new WaterAvoidingRandomFlyingGoal(this, 1.0D));
        } else if (definition.randomStroll()) {
            this.goalSelector.addGoal(6, new WaterAvoidingRandomStrollGoal(this, 1.0D));
        }
        if (definition.lookAtPlayer()) {
            this.goalSelector.addGoal(7, new LookAtPlayerGoal(this, Player.class, 8.0F));
        }
        if (definition.randomLook()) {
            this.goalSelector.addGoal(8, new RandomLookAroundGoal(this));
        }

        if (definition.hurtByTarget()) {
            this.targetSelector.addGoal(1, new HurtByTargetGoal(this));
        }
        if (!definition.targetFamilies().isEmpty()) {
            this.targetSelector.addGoal(2, new NearestAttackableTargetGoal<>(
                this,
                LivingEntity.class,
                10,
                true,
                false,
                this::matchesTargetFamily
            ));
        }
    }

    private boolean matchesTargetFamily(LivingEntity target) {
        NaturalistMobDefinition definition = definitionData();
        if (definition == null || target == this || !target.isAlive()) {
            return false;
        }
        if ("jelly".equals(definition.id()) && target instanceof Player
            && this.level().getDifficulty() == net.minecraft.world.Difficulty.PEACEFUL) {
            return false;
        }

        ResourceLocation targetKey = BuiltInRegistries.ENTITY_TYPE.getKey(target.getType());
        String targetId = targetKey == null ? "" : targetKey.toString();

        for (String family : definition.targetFamilies()) {
            boolean matches;
            switch (family) {
                case "player" -> matches = target instanceof Player;
                case "fish" -> matches = target instanceof AbstractFish || hasNaturalistFamily(target, family);
                case "rabbit" -> matches = target instanceof Rabbit || hasNaturalistFamily(target, family);
                case "sheep" -> matches = target instanceof Sheep || hasNaturalistFamily(target, family);
                case "animal" -> matches = target instanceof Animal || hasNaturalistFamily(target, family);
                case "mob" -> matches = target instanceof Mob || hasNaturalistFamily(target, family);
                case "monster" -> matches = target instanceof Monster || hasNaturalistFamily(target, family);
                default -> {
                    String expectedPath = family.startsWith("nbport:")
                        ? family.substring("nbport:".length())
                        : family;
                    matches = targetId.equals(family)
                        || target instanceof NaturalistMob naturalist
                            && naturalist.getDefinition() != null
                            && (naturalist.getDefinition().id().equals(expectedPath)
                                || naturalist.getDefinition().families().contains(family));
                }
            }

            if (!matches) {
                continue;
            }
            if (definition.targetBabyFamilies().contains(family)
                && (!(target instanceof AgeableMob ageable) || !ageable.isBaby())) {
                continue;
            }
            if ("wooly_rhino".equals(definition.id())
                && target instanceof Player
                && this.level().getMaxLocalRawBrightness(this.blockPosition()) >= 8) {
                continue;
            }
            return true;
        }
        return false;
    }

    private static boolean hasNaturalistFamily(LivingEntity target, String family) {
        if (!(target instanceof NaturalistMob naturalist)) {
            return false;
        }
        NaturalistMobDefinition targetDefinition = naturalist.getDefinition();
        if (targetDefinition == null) {
            return false;
        }
        return targetDefinition.families().contains(family);
    }

    @Override
    protected PathNavigation createNavigation(Level level) {
        NaturalistMobDefinition definition = definitionData();
        if (definition == null) {
            return new GroundPathNavigation(this, level);
        }
        if ("jelly".equals(definition.id())) {
            return new AmphibiousPathNavigation(this, level);
        }
        if (definition.flying()) {
            return new FlyingPathNavigation(this, level);
        }
        if (definition.aquatic() && !definition.amphibious()) {
            return new WaterBoundPathNavigation(this, level);
        }
        if (definition.amphibious()) {
            return new AmphibiousPathNavigation(this, level);
        }
        return new GroundPathNavigation(this, level);
    }

    @Override
    @SuppressWarnings("deprecation")
    public boolean canBreatheUnderwater() {
        NaturalistMobDefinition definition = definitionData();
        return definition != null && (definition.aquatic() || definition.amphibious());
    }

    @Override
    public boolean isFood(ItemStack stack) {
        ResourceLocation itemId = BuiltInRegistries.ITEM.getKey(stack.getItem());
        return itemId != null && this.definition.breedItems().contains(itemId.toString());
    }

    @Override
    public AgeableMob getBreedOffspring(ServerLevel level, AgeableMob partner) {
        Entity offspring = this.getType().create(level);
        if (offspring instanceof NaturalistMob naturalistBaby) {
            naturalistBaby.setAge(-this.definition.babyAgeTicks());
            naturalistBaby.applyJuvenileProfile();
            if ("billy_goat".equals(this.definition.id()) || "buffalo".equals(this.definition.id())) {
                naturalistBaby.setClimateVariant(getClimateVariant());
                naturalistBaby.setTemperateVariant(getTemperateVariant());
                naturalistBaby.setHornVariant(getHornVariant());
                naturalistBaby.sourceVariantsInitialized = true;
            }
            return naturalistBaby;
        }
        return null;
    }

    @Override
    public boolean causeFallDamage(float fallDistance, float multiplier, DamageSource source) {
        if ("jelly".equals(this.definition.id())) {
            return false;
        }
        return super.causeFallDamage(fallDistance, multiplier, source);
    }

    @Override
    protected ResourceLocation getDefaultLootTable() {
        if (this.definition.lootTable() != null) {
            return new ResourceLocation(NBPort.MOD_ID, this.definition.lootTable());
        }
        return super.getDefaultLootTable();
    }

    private SoundEvent soundFor(String alias) {
        NaturalistMobDefinition definition = definitionData();
        if (definition == null || alias == null) {
            return null;
        }
        String soundId = definition.soundEffects().get(alias);
        if (soundId == null && alias.indexOf(':') >= 0) {
            soundId = alias;
        }
        ResourceLocation id = ResourceLocation.tryParse(soundId == null ? "" : soundId);
        if (id == null) {
            return null;
        }
        RegistryObject<SoundEvent> registered = GeneratedNaturalistSounds.get(id.toString());
        return registered == null ? BuiltInRegistries.SOUND_EVENT.getOptional(id).orElse(null) : registered.get();
    }

    @Override
    protected SoundEvent getAmbientSound() {
        SoundEvent sound = soundFor("ambient");
        if (sound == null) {
            sound = soundFor("idle");
        }
        return sound == null ? soundFor("default") : sound;
    }

    @Override
    protected SoundEvent getHurtSound(DamageSource source) {
        return soundFor("hurt");
    }

    @Override
    protected SoundEvent getDeathSound() {
        return soundFor("death");
    }

    @Override
    public void registerControllers(AnimatableManager.ControllerRegistrar controllers) {
        AnimationController<NaturalistMob> controller = new AnimationController<>(this, "movement", 5, state -> {
            String animation = selectAnimation(state.isMoving());
            if (animation == null) {
                return PlayState.STOP;
            }
            RawAnimation raw = ANIMATION_CACHE.computeIfAbsent(
                animation,
                key -> RawAnimation.begin().thenLoop(key)
            );
            state.setAnimation(raw);
            return PlayState.CONTINUE;
        });
        for (Map.Entry<String, String> animationEntry : this.definition.animationAliases().entrySet()) {
            String alias = animationEntry.getKey();
            String animation = animationEntry.getValue();
            RawAnimation raw = RawAnimation.begin().thenPlay(animation);
            controller.triggerableAnim(alias, raw);
        }
        controller.setSoundKeyframeHandler(event -> {
            SoundEvent sound = soundFor(event.getKeyframeData().getSound());
            if (sound != null) {
                this.level().playSound(
                    null,
                    this.blockPosition(),
                    sound,
                    SoundSource.NEUTRAL,
                    1.0F,
                    1.0F
                );
            }
        });
        controllers.add(controller);
    }

    private String animationAlias(String... aliases) {
        for (String alias : aliases) {
            String animation = this.definition.animationAliases().get(alias);
            if (animation != null) {
                return animation;
            }
        }
        return null;
    }

    private String selectAnimation(boolean moving) {
        String id = this.definition.id();
        if (this.isBaby()) {
            if (moving) {
                String babyMove = animationAlias("baby_walk", "baby_run", "baby_move");
                if (babyMove != null) {
                    return babyMove;
                }
            } else {
                String babyIdle = animationAlias("baby_idle", "baby_idle_event");
                if (babyIdle != null) {
                    return babyIdle;
                }
            }
        }

        if ("jelly".equals(id)) {
            if (this.isInWaterOrBubble()) {
                return animationAlias(moving ? "squid_swim" : "idle_water", "idle_water");
            }
            return animationAlias(moving ? "bounce" : "idle_ground", "idle_ground", "fall");
        }
        if ("leatherback_sea_turtle".equals(id)) {
            if (this.isInWaterOrBubble()) {
                return animationAlias(moving ? "swim" : "idle_water", "idle_water", "tilt");
            }
            return animationAlias(moving ? "walk" : "idle_land", "idle_land");
        }
        if ("sea_lion".equals(id) && this.isInWaterOrBubble()) {
            return animationAlias(moving ? "swim" : "face_idle", "idle", "face_idle");
        }
        if (moving) {
            if (this.isSprinting()) {
                String run = animationAlias("run", "run_UB", "fly");
                if (run != null) {
                    return run;
                }
            }
            if (this.isInWaterOrBubble()) {
                String swim = animationAlias("swim", "walk_UB", "walk");
                if (swim != null) {
                    return swim;
                }
            }
            String walk = animationAlias("walk", "fly", "flap");
            if (walk != null) {
                return walk;
            }
            return this.definition.walkAnimation() != null
                ? this.definition.walkAnimation()
                : this.definition.flyAnimation();
        }

        String idle = animationAlias("idle", "idle_land", "idle_water", "face_idle");
        if (idle != null) {
            return idle;
        }
        return this.definition.idleAnimation() != null
            ? this.definition.idleAnimation()
            : this.definition.walkAnimation();
    }

    @Override
    public boolean fireImmune() {
        return "lava_snail".equals(this.definition.id()) || super.fireImmune();
    }

    @Override
    public boolean doHurtTarget(Entity target) {
        boolean hit = super.doHurtTarget(target);
        if (hit) {
            String alias = this.definition.animationAliases().containsKey("bite") ? "bite" : "attack";
            if (this.definition.animationAliases().containsKey(alias)) {
                triggerAnim("movement", alias);
            }
        }
        return hit;
    }

    @Override
    public AnimatableInstanceCache getAnimatableInstanceCache() {
        return this.animationCache;
    }
}
