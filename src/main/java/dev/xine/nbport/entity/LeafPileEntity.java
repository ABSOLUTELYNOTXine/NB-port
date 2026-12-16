package dev.xine.nbport.entity;

import dev.xine.nbport.NBPort;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MoverType;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.DirectionProperty;
import net.minecraft.world.level.block.state.properties.IntegerProperty;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.phys.Vec3;
import net.minecraftforge.network.NetworkHooks;
import net.minecraftforge.registries.ForgeRegistries;

public final class LeafPileEntity extends Entity {
    private static final EntityDataAccessor<Integer> LEAF_TYPE =
        SynchedEntityData.defineId(LeafPileEntity.class, EntityDataSerializers.INT);
    private static final EntityDataAccessor<Integer> GROWTH =
        SynchedEntityData.defineId(LeafPileEntity.class, EntityDataSerializers.INT);
    private static final EntityDataAccessor<Integer> DIRECTION =
        SynchedEntityData.defineId(LeafPileEntity.class, EntityDataSerializers.INT);
    private static final EntityDataAccessor<Integer> FADE_TICKS =
        SynchedEntityData.defineId(LeafPileEntity.class, EntityDataSerializers.INT);
    private static final int FADE_DURATION_TICKS = 40;

    public LeafPileEntity(EntityType<? extends LeafPileEntity> type, Level level) {
        super(type, level);
    }

    @Override
    protected void defineSynchedData() {
        this.entityData.define(LEAF_TYPE, 0);
        this.entityData.define(GROWTH, 1);
        this.entityData.define(DIRECTION, 0);
        this.entityData.define(FADE_TICKS, -1);
    }

    @Override
    public void tick() {
        super.tick();
        if (this.level().isClientSide) {
            return;
        }

        int fadeTicks = this.getFadeTicks();
        if (fadeTicks >= 0) {
            int next = fadeTicks + 1;
            this.entityData.set(FADE_TICKS, next);
            if (next >= FADE_DURATION_TICKS) {
                this.dropPileItem();
                this.discard();
            }
            return;
        }

        Vec3 velocity = this.getDeltaMovement();
        double verticalVelocity = Math.max(velocity.y - 0.04D, -0.6D);
        this.setDeltaMovement(velocity.x * 0.98D, verticalVelocity, velocity.z * 0.98D);
        this.move(MoverType.SELF, this.getDeltaMovement());
        if (this.onGround()) {
            Vec3 landedVelocity = this.getDeltaMovement();
            this.setDeltaMovement(landedVelocity.x * 0.65D, 0.0D, landedVelocity.z * 0.65D);
        }

        if (this.level() instanceof net.minecraft.server.level.ServerLevel serverLevel
            && !LeafPilePhysics.hasNearbyPlayer(serverLevel, this, 12.0D)) {
            LeafPilePhysics.settle(this, serverLevel);
        }
    }

    public void setLeafType(int value) {
        this.entityData.set(LEAF_TYPE, Math.max(0, Math.min(8, value)));
    }

    public int getLeafType() {
        return this.entityData.get(LEAF_TYPE);
    }

    public void setGrowth(int value) {
        this.entityData.set(GROWTH, Math.max(1, Math.min(4, value)));
    }

    public int getGrowth() {
        return this.entityData.get(GROWTH);
    }

    public void setDirection(int value) {
        this.entityData.set(DIRECTION, Math.floorMod(value, 4));
    }

    public int getDirection() {
        return this.entityData.get(DIRECTION);
    }

    public int getFadeTicks() {
        return this.entityData.get(FADE_TICKS);
    }

    public void beginFade() {
        if (!this.level().isClientSide && this.getFadeTicks() < 0) {
            this.entityData.set(FADE_TICKS, 0);
            this.setDeltaMovement(Vec3.ZERO);
        }
    }

    @Override
    public boolean hurt(DamageSource source, float amount) {
        if (this.level().isClientSide) {
            return true;
        }
        this.dropPileItem();
        this.discard();
        return true;
    }

    @Override
    public boolean isPushable() {
        return true;
    }

    @Override
    public boolean isPickable() {
        return false;
    }

    @Override
    public float getPickRadius() {
        return 0.0F;
    }

    private void dropPileItem() {
        if (this.level().isClientSide) {
            return;
        }
        String path = LeafPilePhysics.leafTypeId(this.getLeafType()).getPath();
        Item item = ForgeRegistries.ITEMS.getValue(new ResourceLocation(NBPort.MOD_ID, path));
        if (item == null || item == net.minecraft.world.item.Items.AIR) {
            return;
        }
        ItemStack stack = new ItemStack(item);
        ItemEntity itemEntity = new ItemEntity(
            this.level(),
            this.getX(),
            this.getY(),
            this.getZ(),
            stack
        );
        this.level().addFreshEntity(itemEntity);
    }

    @Override
    protected void addAdditionalSaveData(CompoundTag tag) {
        tag.putInt("LeafType", this.getLeafType());
        tag.putInt("Growth", this.getGrowth());
        tag.putInt("Direction", this.getDirection());
        tag.putInt("FadeTicks", this.getFadeTicks());
    }

    @Override
    protected void readAdditionalSaveData(CompoundTag tag) {
        this.setLeafType(tag.getInt("LeafType"));
        this.setGrowth(tag.getInt("Growth"));
        this.setDirection(tag.getInt("Direction"));
        this.entityData.set(FADE_TICKS, tag.contains("FadeTicks") ? tag.getInt("FadeTicks") : -1);
    }

    @Override
    public Packet<?> getAddEntityPacket() {
        return NetworkHooks.getEntitySpawningPacket(this);
    }
}
