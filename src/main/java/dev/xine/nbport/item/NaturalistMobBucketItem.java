package dev.xine.nbport.item;

import dev.xine.nbport.entity.NaturalistMob;
import net.minecraft.core.BlockPos;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.Level;
import net.minecraft.tags.FluidTags;
import net.minecraft.core.particles.ParticleTypes;

import java.util.function.Supplier;

public final class NaturalistMobBucketItem extends Item {
    private final Supplier<? extends EntityType<? extends NaturalistMob>> entityType;
    private final int jellySize;

    public NaturalistMobBucketItem(
        Supplier<? extends EntityType<? extends NaturalistMob>> entityType,
        int jellySize
    ) {
        super(new Item.Properties().stacksTo(1));
        this.entityType = entityType;
        this.jellySize = jellySize;
    }

    @Override
    public InteractionResult useOn(UseOnContext context) {
        Level level = context.getLevel();
        BlockPos clicked = context.getClickedPos();
        BlockPos placement = level.getFluidState(clicked).is(FluidTags.WATER)
            ? clicked
            : clicked.relative(context.getClickedFace());
        if (!level.getFluidState(placement).is(FluidTags.WATER)) {
            return InteractionResult.PASS;
        }
        if (level.isClientSide) {
            return InteractionResult.SUCCESS;
        }

        NaturalistMob mob = this.entityType.get().create(level);
        if (mob == null) {
            return InteractionResult.FAIL;
        }
        if (this.jellySize >= 0) {
            mob.setJellySize(this.jellySize);
        }
        mob.moveTo(
            placement.getX() + 0.5D,
            placement.getY() + 0.1D,
            placement.getZ() + 0.5D,
            context.getPlayer() == null ? 0.0F : context.getPlayer().getYRot(),
            0.0F
        );
        mob.setPersistenceRequired();
        if (!level.addFreshEntity(mob)) {
            mob.discard();
            return InteractionResult.FAIL;
        }

        level.playSound(
            null,
            placement,
            SoundEvents.BUCKET_EMPTY_FISH,
            SoundSource.NEUTRAL,
            1.0F,
            1.0F
        );
        ItemStack held = context.getItemInHand();
        if (context.getPlayer() != null && !context.getPlayer().getAbilities().instabuild) {
            held.shrink(1);
            ItemStack emptyBucket = new ItemStack(Items.BUCKET);
            if (held.isEmpty()) {
                context.getPlayer().setItemInHand(context.getHand(), emptyBucket);
            } else if (!context.getPlayer().getInventory().add(emptyBucket)) {
                context.getPlayer().drop(emptyBucket, false);
            }
        }
        return InteractionResult.sidedSuccess(false);
    }
}
