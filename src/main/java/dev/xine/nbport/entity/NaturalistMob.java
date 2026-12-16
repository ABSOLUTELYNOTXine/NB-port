package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.registry.GeneratedNaturalistEntities;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.AgeableMob;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.goal.BreedGoal;
import net.minecraft.world.entity.ai.goal.FloatGoal;
import net.minecraft.world.entity.ai.goal.LookAtPlayerGoal;
import net.minecraft.world.entity.ai.goal.MeleeAttackGoal;
import net.minecraft.world.entity.ai.goal.PanicGoal;
import net.minecraft.world.entity.ai.goal.RandomLookAroundGoal;
import net.minecraft.world.entity.ai.goal.RandomSwimmingGoal;
import net.minecraft.world.entity.ai.goal.WaterAvoidingRandomStrollGoal;
import net.minecraft.world.entity.ai.goal.target.HurtByTargetGoal;
import net.minecraft.world.entity.ai.goal.target.NearestAttackableTargetGoal;
import net.minecraft.world.entity.ai.navigation.AmphibiousPathNavigation;
import net.minecraft.world.entity.ai.navigation.FlyingPathNavigation;
import net.minecraft.world.entity.ai.navigation.GroundPathNavigation;
import net.minecraft.world.entity.ai.navigation.PathNavigation;
import net.minecraft.world.entity.ai.navigation.WaterBoundPathNavigation;
import net.minecraft.world.entity.animal.Animal;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemLike;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.pathfinder.PathType;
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

    private final AnimatableInstanceCache animationCache = GeckoLibUtil.createInstanceCache(this);
    private final NaturalistMobDefinition definition;
    private final List<ItemLike> foodItems;

    public NaturalistMob(EntityType<? extends NaturalistMob> type, Level level) {
        super(type, level);
        ResourceLocation key = BuiltInRegistries.ENTITY_TYPE.getKey(type);
        String id = key == null ? "" : key.getPath();
        this.definition = GeneratedNaturalistEntities.definition(id);
        if (this.definition == null) {
            throw new IllegalStateException("Missing generated Naturalist mob definition for " + id);
        }
        this.foodItems = resolveFoodItems(this.definition.foodItems());
        this.setPathfindingMalus(PathType.WATER, this.definition.aquatic() || this.definition.amphibious() ? 0.0F : 8.0F);
        this.setPathfindingMalus(PathType.LAVA, 8.0F);
    }

    private static List<ItemLike> resolveFoodItems(List<String> identifiers) {
        List<ItemLike> result = new ArrayList<>();
        for (String identifier : identifiers) {
            ResourceLocation id = ResourceLocation.tryParse(identifier);
            if (id == null) {
                continue;
            }
            BuiltInRegistries.ITEM.getOptional(id).filter(item -> item != Items.AIR).ifPresent(result::add);
        }
        return List.copyOf(result);
    }

    public NaturalistMobDefinition getDefinition() {
        return this.definition;
    }

    public static AttributeSupplier.Builder createAttributes(NaturalistMobDefinition definition) {
        return Animal.createMobAttributes()
            .add(Attributes.MAX_HEALTH, definition.health())
            .add(Attributes.MOVEMENT_SPEED, definition.speed())
            .add(Attributes.ATTACK_DAMAGE, definition.attackDamage())
            .add(Attributes.FOLLOW_RANGE, 32.0D);
    }

    @Override
    protected void registerGoals() {
        this.goalSelector.addGoal(0, new FloatGoal(this));
        if (this.definition.panic()) {
            this.goalSelector.addGoal(1, new PanicGoal(this, 1.45D));
        }
        if (this.definition.melee()) {
            this.goalSelector.addGoal(2, new MeleeAttackGoal(this, 1.2D, true));
        }
        if (this.definition.breed() && !this.foodItems.isEmpty()) {
            this.goalSelector.addGoal(3, new BreedGoal(this, 1.0D));
        }
        if (this.definition.tempt() && !this.foodItems.isEmpty()) {
            ItemLike[] ingredientItems = this.foodItems.toArray(ItemLike[]::new);
            this.goalSelector.addGoal(4, new net.minecraft.world.entity.ai.goal.TemptGoal(
                this, 1.1D, net.minecraft.world.item.crafting.Ingredient.of(ingredientItems), false
            ));
        }
        if (this.definition.swim()) {
            this.goalSelector.addGoal(5, new RandomSwimmingGoal(this, Math.max(0.1D, this.definition.speed()), 40));
        }
        if (this.definition.randomStroll()) {
            this.goalSelector.addGoal(6, new WaterAvoidingRandomStrollGoal(this, 1.0D));
        }
        if (this.definition.lookAtPlayer()) {
            this.goalSelector.addGoal(7, new LookAtPlayerGoal(this, Player.class, 8.0F));
        }
        if (this.definition.randomLook()) {
            this.goalSelector.addGoal(8, new RandomLookAroundGoal(this));
        }
        if (this.definition.hurtByTarget()) {
            this.targetSelector.addGoal(1, new HurtByTargetGoal(this));
        }
        if (this.definition.targetPlayers()) {
            this.targetSelector.addGoal(2, new NearestAttackableTargetGoal<>(this, Player.class, true));
        }
    }

    @Override
    protected PathNavigation createNavigation(Level level) {
        if (this.definition.flying()) {
            return new FlyingPathNavigation(this, level);
        }
        if (this.definition.aquatic() && !this.definition.amphibious()) {
            return new WaterBoundPathNavigation(this, level);
        }
        if (this.definition.amphibious()) {
            return new AmphibiousPathNavigation(this, level);
        }
        return new GroundPathNavigation(this, level);
    }

    @Override
    public boolean isFood(ItemStack stack) {
        ResourceLocation itemId = BuiltInRegistries.ITEM.getKey(stack.getItem());
        return itemId != null && this.definition.foodItems().contains(itemId.toString());
    }

    @Override
    public AgeableMob getBreedOffspring(ServerLevel level, AgeableMob partner) {
        Entity offspring = this.getType().create(level);
        if (offspring instanceof NaturalistMob naturalistBaby) {
            naturalistBaby.setBaby(true);
            return naturalistBaby;
        }
        return null;
    }

    @Override
    protected ResourceLocation getDefaultLootTable() {
        if (this.definition.lootTable() != null) {
            return new ResourceLocation(NBPort.MOD_ID, this.definition.lootTable());
        }
        return super.getDefaultLootTable();
    }

    @Override
    public void registerControllers(AnimatableManager.ControllerRegistrar controllers) {
        controllers.add(new AnimationController<>(this, "movement", 5, state -> {
            String animation = selectAnimation(state.isMoving());
            if (animation == null) {
                return PlayState.STOP;
            }
            RawAnimation raw = ANIMATION_CACHE.computeIfAbsent(
                animation, key -> RawAnimation.begin().thenLoop(key)
            );
            state.setAnimation(raw);
            return PlayState.CONTINUE;
        }));
    }

    private String selectAnimation(boolean moving) {
        if (moving) {
            if (this.isInWater() && this.definition.walkAnimation() != null) {
                return this.definition.walkAnimation();
            }
            if (this.isSprinting() && this.definition.runAnimation() != null) {
                return this.definition.runAnimation();
            }
            if (this.definition.flying() && this.definition.flyAnimation() != null) {
                return this.definition.flyAnimation();
            }
            if (this.definition.walkAnimation() != null) {
                return this.definition.walkAnimation();
            }
            if (this.definition.flyAnimation() != null) {
                return this.definition.flyAnimation();
            }
        }
        if (this.definition.idleAnimation() != null) {
            return this.definition.idleAnimation();
        }
        return this.definition.walkAnimation();
    }

    @Override
    public AnimatableInstanceCache getAnimatableInstanceCache() {
        return this.animationCache;
    }
}
