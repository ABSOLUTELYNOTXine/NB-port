package dev.xine.nbport.entity;

import dev.xine.nbport.registry.DodoBirdSounds;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.AgeableMob;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.goal.FloatGoal;
import net.minecraft.world.entity.ai.goal.LookAtPlayerGoal;
import net.minecraft.world.entity.ai.goal.PanicGoal;
import net.minecraft.world.entity.ai.goal.RandomLookAroundGoal;
import net.minecraft.world.entity.ai.goal.WaterAvoidingRandomStrollGoal;
import net.minecraft.world.entity.animal.Animal;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import software.bernie.geckolib.animatable.GeoEntity;
import software.bernie.geckolib.core.animatable.instance.AnimatableInstanceCache;
import software.bernie.geckolib.core.animation.AnimatableManager;
import software.bernie.geckolib.core.animation.AnimationController;
import software.bernie.geckolib.core.animation.RawAnimation;
import software.bernie.geckolib.core.object.PlayState;
import software.bernie.geckolib.util.GeckoLibUtil;

public final class DodoBirdEntity extends Animal implements GeoEntity {
    private static final RawAnimation IDLE =
        RawAnimation.begin().thenLoop("animation.sf_biomes.dodo_bird.idle");
    private static final RawAnimation WALK =
        RawAnimation.begin().thenLoop("animation.sf_biomes.dodo_bird.walk");
    private static final RawAnimation RUN =
        RawAnimation.begin().thenLoop("animation.sf_biomes.dodo_bird.run");
    private static final RawAnimation IDLE_EVENT =
        RawAnimation.begin().thenPlay("animation.sf_biomes.dodo_bird.idle_event");

    private final AnimatableInstanceCache animationCache = GeckoLibUtil.createInstanceCache(this);
    private int idleEventCooldown;
    private int idleEventTicks;

    public DodoBirdEntity(EntityType<? extends DodoBirdEntity> type, Level level) {
        super(type, level);
        this.idleEventCooldown = 160 + level.random.nextInt(281);
    }

    public static AttributeSupplier.Builder createAttributes() {
        return Animal.createMobAttributes()
            .add(Attributes.MAX_HEALTH, 10.0D)
            .add(Attributes.MOVEMENT_SPEED, 0.22D)
            .add(Attributes.FOLLOW_RANGE, 32.0D);
    }

    @Override
    protected void registerGoals() {
        this.goalSelector.addGoal(0, new FloatGoal(this));
        this.goalSelector.addGoal(1, new PanicGoal(this, 1.4D));
        this.goalSelector.addGoal(6, new WaterAvoidingRandomStrollGoal(this, 1.0D));
        this.goalSelector.addGoal(7, new LookAtPlayerGoal(this, Player.class, 6.0F, 0.02F));
        this.goalSelector.addGoal(9, new RandomLookAroundGoal(this));
    }

    @Override
    public void aiStep() {
        super.aiStep();
        if (this.level().isClientSide) {
            return;
        }

        if (this.idleEventTicks > 0) {
            this.idleEventTicks--;
        } else if (--this.idleEventCooldown <= 0) {
            this.triggerAnim("movement", "idle_event");
            this.idleEventTicks = 32;
            this.idleEventCooldown = 160 + this.random.nextInt(281);
        }

        this.setSprinting(this.getDeltaMovement().horizontalDistanceSqr() > 0.035D);
    }

    @Override
    protected void addAdditionalSaveData(CompoundTag tag) {
        super.addAdditionalSaveData(tag);
        tag.putInt("DodoIdleEventCooldown", this.idleEventCooldown);
        tag.putInt("DodoIdleEventTicks", this.idleEventTicks);
    }

    @Override
    protected void readAdditionalSaveData(CompoundTag tag) {
        super.readAdditionalSaveData(tag);
        this.idleEventCooldown = Math.max(1, tag.getInt("DodoIdleEventCooldown"));
        this.idleEventTicks = Math.max(0, Math.min(32, tag.getInt("DodoIdleEventTicks")));
    }

    @Override
    protected SoundEvent getAmbientSound() {
        return DodoBirdSounds.IDLE.get();
    }

    @Override
    protected SoundEvent getHurtSound(DamageSource source) {
        return DodoBirdSounds.HURT.get();
    }

    @Override
    protected SoundEvent getDeathSound() {
        return DodoBirdSounds.DEATH.get();
    }

    @Override
    public void registerControllers(AnimatableManager.ControllerRegistrar controllers) {
        AnimationController<DodoBirdEntity> movement =
            new AnimationController<>(this, "movement", 5, state -> {
                if (state.isMoving()) {
                    state.setAnimation(this.isSprinting() ? RUN : WALK);
                } else {
                    state.setAnimation(IDLE);
                }
                return PlayState.CONTINUE;
            });

        movement.triggerableAnim("idle_event", IDLE_EVENT);
        controllers.add(movement);
    }

    @Override
    public AnimatableInstanceCache getAnimatableInstanceCache() {
        return this.animationCache;
    }

    @Override
    public boolean isFood(ItemStack stack) {
        return false;
    }

    @Override
    public AgeableMob getBreedOffspring(ServerLevel level, AgeableMob partner) {
        return null;
    }
}
