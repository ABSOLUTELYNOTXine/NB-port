package dev.xine.nbport.block;

import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.world.phys.shapes.VoxelShape;

public final class PortStatefulBlock extends PortShapeBlock {
    private final Property<?>[] stateProperties;

    public PortStatefulBlock(Properties properties, VoxelShape collisionShape, VoxelShape outlineShape,
                              int flammability, int fireSpreadSpeed, Property<?>[] stateProperties) {
        super(properties, collisionShape, outlineShape, flammability, fireSpreadSpeed);
        this.stateProperties = stateProperties.clone();
    }

    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<net.minecraft.world.level.block.Block, BlockState> builder) {
        super.createBlockStateDefinition(builder);
        builder.add(this.stateProperties);
    }
}
