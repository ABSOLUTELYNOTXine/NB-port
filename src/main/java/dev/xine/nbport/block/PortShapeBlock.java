package dev.xine.nbport.block;

import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.core.BlockPos;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.VoxelShape;

public final class PortShapeBlock extends Block {
    private final VoxelShape collisionShape;
    private final VoxelShape outlineShape;

    public PortShapeBlock(Properties properties, VoxelShape collisionShape, VoxelShape outlineShape) {
        super(properties);
        this.collisionShape = collisionShape;
        this.outlineShape = outlineShape;
    }

    @Override
    public VoxelShape getShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
        return this.outlineShape;
    }

    @Override
    public VoxelShape getCollisionShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
        return this.collisionShape;
    }

    @Override
    public VoxelShape getOcclusionShape(BlockState state, BlockGetter level, BlockPos pos) {
        return this.collisionShape;
    }
}
