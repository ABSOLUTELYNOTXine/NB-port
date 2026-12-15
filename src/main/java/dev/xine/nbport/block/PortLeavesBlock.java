package dev.xine.nbport.block;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.LevelAccessor;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.LeavesBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.FluidState;
import net.minecraft.world.level.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.VoxelShape;

public class PortLeavesBlock extends LeavesBlock {
    private final VoxelShape collisionShape;
    private final VoxelShape outlineShape;
    private final int flammability;
    private final int fireSpreadSpeed;
    private final int lightDampening;
    private final boolean breaksOnLiquid;

    public PortLeavesBlock(Properties properties, VoxelShape collisionShape, VoxelShape outlineShape,
                           int flammability, int fireSpreadSpeed, int lightDampening, boolean breaksOnLiquid) {
        super(properties);
        this.collisionShape = collisionShape;
        this.outlineShape = outlineShape;
        this.flammability = flammability;
        this.fireSpreadSpeed = fireSpreadSpeed;
        this.lightDampening = Math.max(0, Math.min(15, lightDampening));
        this.breaksOnLiquid = breaksOnLiquid;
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

    @Override
    public int getLightBlock(BlockState state, BlockGetter level, BlockPos pos) {
        return this.lightDampening;
    }

    @Override
    public int getFlammability(BlockState state, BlockGetter level, BlockPos pos, Direction direction) {
        return this.flammability;
    }

    @Override
    public int getFireSpreadSpeed(BlockState state, BlockGetter level, BlockPos pos, Direction direction) {
        return this.fireSpreadSpeed;
    }

    @Override
    public BlockState updateShape(BlockState state, Direction direction, BlockState neighborState,
                                  LevelAccessor level, BlockPos pos, BlockPos neighborPos) {
        FluidState neighborFluid = level.getFluidState(neighborPos);
        if (this.breaksOnLiquid && !neighborFluid.isEmpty()) {
            return Blocks.AIR.defaultBlockState();
        }
        return super.updateShape(state, direction, neighborState, level, pos, neighborPos);
    }
}
