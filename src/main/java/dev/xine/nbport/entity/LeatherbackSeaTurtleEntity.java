package dev.xine.nbport.entity;
import dev.xine.nbport.registry.LeatherbackSeaTurtleSounds;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.AgeableMob;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.goal.FloatGoal;
import net.minecraft.world.entity.ai.goal.LookAtPlayerGoal;
import net.minecraft.world.entity.ai.goal.MoveToBlockGoal;
import net.minecraft.world.entity.ai.goal.PanicGoal;
import net.minecraft.world.entity.ai.goal.RandomLookAroundGoal;
import net.minecraft.world.entity.ai.goal.RandomSwimmingGoal;
import net.minecraft.world.entity.ai.goal.WaterAvoidingRandomStrollGoal;
import net.minecraft.world.entity.ai.navigation.AmphibiousPathNavigation;
import net.minecraft.world.entity.ai.navigation.PathNavigation;
import net.minecraft.world.entity.animal.Animal;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.LevelReader;
import net.minecraft.world.level.block.state.BlockState;
import software.bernie.geckolib.animatable.GeoEntity;
import software.bernie.geckolib.core.animatable.instance.AnimatableInstanceCache;
import software.bernie.geckolib.core.animation.AnimatableManager;
import software.bernie.geckolib.core.animation.AnimationController;
import software.bernie.geckolib.core.animation.RawAnimation;
import software.bernie.geckolib.core.object.PlayState;
import software.bernie.geckolib.util.GeckoLibUtil;
public final class LeatherbackSeaTurtleEntity extends Animal implements GeoEntity {
    private static final RawAnimation IDLE_LAND = RawAnimation.begin().thenLoop("animation.sf_biomes.leatherback_sea_turtle.idle_land");
    private static final RawAnimation WALK = RawAnimation.begin().thenLoop("animation.sf_biomes.leatherback_sea_turtle.walk");
    private static final RawAnimation IDLE_WATER = RawAnimation.begin().thenLoop("animation.sf_biomes.leatherback_sea_turtle.idle_water");
    private static final RawAnimation SWIM = RawAnimation.begin().thenLoop("animation.sf_biomes.leatherback_sea_turtle.swim");
    private static final RawAnimation DIG = RawAnimation.begin().thenLoop("animation.sf_biomes.leatherback_sea_turtle.dig");
    private final AnimatableInstanceCache animationCache = GeckoLibUtil.createInstanceCache(this);
    private boolean waterMovement;
    public LeatherbackSeaTurtleEntity(EntityType<? extends LeatherbackSeaTurtleEntity> type, Level level) {
        super(type, level);
        this.waterMovement = this.isInWater();
    }
    public static AttributeSupplier.Builder createAttributes() {
        return Animal.createMobAttributes().add(Attributes.MAX_HEALTH, 20.0D).add(Attributes.MOVEMENT_SPEED, 0.08D).add(Attributes.FOLLOW_RANGE, 32.0D);
    }
    @Override protected PathNavigation createNavigation(Level level) { return new AmphibiousPathNavigation(this, level); }
    @Override protected void registerGoals() {
        this.goalSelector.addGoal(0, new FloatGoal(this));
        this.goalSelector.addGoal(1, new PanicGoal(this, 1.5D));
        this.goalSelector.addGoal(3, new MoveToWaterGoal(this));
        this.goalSelector.addGoal(3, new MoveToLandGoal(this));
        this.goalSelector.addGoal(7, new WaterAvoidingRandomStrollGoal(this, 0.8D, 40));
        this.goalSelector.addGoal(7, new RandomSwimmingGoal(this, 1.0D, 40));
        this.goalSelector.addGoal(8, new LookAtPlayerGoal(this, Player.class, 8.0F, 0.02F));
        this.goalSelector.addGoal(9, new RandomLookAroundGoal(this));
    }
    @Override public void aiStep() {
        super.aiStep();
        if (this.level().isClientSide) return;
        boolean inWater = this.isInWater();
        if (inWater != this.waterMovement) {
            this.getAttribute(Attributes.MOVEMENT_SPEED).setBaseValue(inWater ? 0.12D : 0.08D);
            this.waterMovement = inWater;
        }
    }
    @Override public boolean canBreatheUnderwater() { return true; }
    @Override public boolean causeFallDamage(float fallDistance, float damageMultiplier, DamageSource damageSource) { return false; }
    @Override protected void playStepSound(BlockPos position, BlockState blockState) {
        this.playSound(LeatherbackSeaTurtleSounds.WALK.get(), 0.18F, 0.85F + this.random.nextFloat() * 0.25F);
    }
    @Override protected SoundEvent getAmbientSound() { return LeatherbackSeaTurtleSounds.IDLE.get(); }
    @Override protected SoundEvent getHurtSound(DamageSource source) { return LeatherbackSeaTurtleSounds.HURT.get(); }
    @Override protected SoundEvent getDeathSound() { return LeatherbackSeaTurtleSounds.DEATH.get(); }
    @Override public void registerControllers(AnimatableManager.ControllerRegistrar controllers) {
        AnimationController<LeatherbackSeaTurtleEntity> movement = new AnimationController<>(this, "movement", 5, state -> {
            if (this.isInWater()) state.setAnimation(state.isMoving() ? SWIM : IDLE_WATER);
            else state.setAnimation(state.isMoving() ? WALK : IDLE_LAND);
            return PlayState.CONTINUE;
        });
        AnimationController<LeatherbackSeaTurtleEntity> actions = new AnimationController<>(this, "actions", 0, state -> PlayState.STOP);
        actions.triggerableAnim("dig", DIG);
        controllers.add(movement);
        controllers.add(actions);
    }
    public void triggerDigAnimation() { if (!this.level().isClientSide) this.triggerAnim("actions", "dig"); }
    @Override public AnimatableInstanceCache getAnimatableInstanceCache() { return this.animationCache; }
    @Override public boolean isFood(ItemStack stack) { return false; }
    @Override public AgeableMob getBreedOffspring(ServerLevel level, AgeableMob partner) { return null; }
    private static final class MoveToWaterGoal extends MoveToBlockGoal {
        private final LeatherbackSeaTurtleEntity turtle;
        private MoveToWaterGoal(LeatherbackSeaTurtleEntity turtle) { super(turtle, 1.0D, 24, 5); this.turtle = turtle; }
        @Override public boolean canUse() { return !this.turtle.isInWater() && super.canUse(); }
        @Override public boolean canContinueToUse() { return !this.turtle.isInWater() && super.canContinueToUse(); }
        @Override protected boolean isValidTarget(LevelReader level, BlockPos position) { return level.getFluidState(position).is(FluidTags.WATER); }
    }
    private static final class MoveToLandGoal extends MoveToBlockGoal {
        private final LeatherbackSeaTurtleEntity turtle;
        private MoveToLandGoal(LeatherbackSeaTurtleEntity turtle) { super(turtle, 1.0D, 32, 32); this.turtle = turtle; }
        @Override public boolean canUse() { return this.turtle.isInWater() && super.canUse(); }
        @Override public boolean canContinueToUse() { return this.turtle.isInWater() && super.canContinueToUse(); }
        @Override protected boolean isValidTarget(LevelReader level, BlockPos position) {
            BlockPos floor = position.below();
            return level.getFluidState(position).isEmpty() && level.getBlockState(position).isAir()
                && level.getBlockState(floor).isFaceSturdy(level, floor, Direction.UP);
        }
    }
}
