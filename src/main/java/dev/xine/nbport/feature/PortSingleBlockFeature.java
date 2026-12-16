package dev.xine.nbport.feature;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.DirectionProperty;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraft.world.level.levelgen.feature.FeaturePlaceContext;

public final class PortSingleBlockFeature extends Feature<PortSingleBlockConfiguration> {
    public PortSingleBlockFeature() {
        super(PortSingleBlockConfiguration.CODEC);
    }

    @Override
    public boolean place(FeaturePlaceContext<PortSingleBlockConfiguration> context) {
        PortSingleBlockConfiguration configuration = context.config();
        BlockPos position = context.origin();
        BlockState existing = context.level().getBlockState(position);

        if (!configuration.mayReplace().isEmpty()
            && !configuration.mayReplace().contains(existing.getBlock())) {
            return false;
        }

        BlockState state = configuration.toPlace().getState(context.random(), position);
        if (configuration.randomizeRotation()) {
            state = randomizeHorizontalDirection(state, context.random());
        }

        if ((configuration.enforcePlacementRules() || configuration.enforceSurvivabilityRules())
            && !state.canSurvive(context.level(), position)) {
            return false;
        }

        return context.level().setBlock(position, state, 2);
    }

    private static BlockState randomizeHorizontalDirection(BlockState state, net.minecraft.util.RandomSource random) {
        for (Property<?> property : state.getProperties()) {
            if (property instanceof DirectionProperty directionProperty) {
                List<Direction> validDirections = new ArrayList<>();
                for (Direction direction : directionProperty.getPossibleValues()) {
                    if (direction.getAxis().isHorizontal()) {
                        validDirections.add(direction);
                    }
                }
                if (!validDirections.isEmpty()) {
                    Direction selected = validDirections.get(random.nextInt(validDirections.size()));
                    return state.setValue(directionProperty, selected);
                }
            }
        }
        return state;
    }
}
