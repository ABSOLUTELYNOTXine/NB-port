package dev.xine.nbport.feature;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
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
        if (!hasRequiredAttachments(context, position, configuration)) {
            return false;
        }

        BlockState state = configuration.toPlace().getState(context.random(), position);
        if (configuration.randomizeRotation()) {
            state = randomizeHorizontalDirection(state, context.random());
        }

        if (configuration.enforceSurvivabilityRules()
            || (configuration.enforcePlacementRules() && configuration.mayAttachTo().isEmpty())) {
            if (!state.canSurvive(context.level(), position)) {
                return false;
            }
        }

        boolean placed = context.level().setBlock(position, state, 2);
        if (placed) {
            PortFeaturePosition.record(position);
        }
        return placed;
    }

    private static boolean hasRequiredAttachments(
        FeaturePlaceContext<PortSingleBlockConfiguration> context,
        BlockPos position,
        PortSingleBlockConfiguration configuration
    ) {
        if (configuration.mayAttachTo().isEmpty()) {
            return configuration.minSidesMustAttach() == 0;
        }

        int attachedSides = 0;
        for (Map.Entry<String, List<net.minecraft.world.level.block.Block>> entry
            : configuration.mayAttachTo().entrySet()) {
            Direction direction = direction(entry.getKey());
            if (direction == null) {
                return false;
            }
            BlockState support = context.level().getBlockState(position.relative(direction));
            if (entry.getValue().contains(support.getBlock())) {
                attachedSides++;
            }
        }
        return attachedSides >= configuration.minSidesMustAttach();
    }

    private static Direction direction(String name) {
        return switch (name) {
            case "bottom" -> Direction.DOWN;
            case "top" -> Direction.UP;
            case "north" -> Direction.NORTH;
            case "south" -> Direction.SOUTH;
            case "east" -> Direction.EAST;
            case "west" -> Direction.WEST;
            default -> null;
        };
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
