package dev.xine.nbport.feature;

import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.DirectionProperty;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraft.world.level.levelgen.feature.FeaturePlaceContext;

public final class PortSingleBlockFeature extends Feature<PortSingleBlockConfiguration> {
    private record AttachmentResult(boolean valid, Direction autoRotationFace) {
    }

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

        AttachmentResult attachment = findAttachments(context, position, configuration);
        if (!attachment.valid()) {
            return false;
        }

        BlockState state = configuration.toPlace().getState(context.random(), position);
        if (configuration.randomizeRotation()) {
            state = randomizeHorizontalDirection(state, context.random());
        }
        if (configuration.autoRotate()) {
            state = rotateToAttachmentFace(state, attachment.autoRotationFace());
            if (state == null) {
                return false;
            }
        }

        if (configuration.enforceSurvivabilityRules()
            || (configuration.enforcePlacementRules()
                && configuration.mayAttachTo().isEmpty()
                && configuration.sideBlocks().isEmpty())) {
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

    private static AttachmentResult findAttachments(
        FeaturePlaceContext<PortSingleBlockConfiguration> context,
        BlockPos position,
        PortSingleBlockConfiguration configuration
    ) {
        if (configuration.mayAttachTo().isEmpty() && configuration.sideBlocks().isEmpty()) {
            return new AttachmentResult(configuration.minSidesMustAttach() == 0, null);
        }

        Set<Direction> attachedDirections = EnumSet.noneOf(Direction.class);
        for (Map.Entry<String, List<PortSingleBlockConfiguration.AttachmentBlock>> entry
            : configuration.mayAttachTo().entrySet()) {
            Direction direction = direction(entry.getKey());
            if (direction == null) {
                return new AttachmentResult(false, null);
            }
            BlockState support = context.level().getBlockState(position.relative(direction));
            if (matchesAny(support, entry.getValue())) {
                attachedDirections.add(direction);
            }
        }

        if (!configuration.sideBlocks().isEmpty()) {
            for (Direction direction : Direction.values()) {
                BlockState support = context.level().getBlockState(position.relative(direction));
                if (matchesAny(support, configuration.sideBlocks())) {
                    attachedDirections.add(direction);
                }
            }
        }

        if (attachedDirections.size() < configuration.minSidesMustAttach()) {
            return new AttachmentResult(false, null);
        }

        Direction rotationFace = attachedDirections.stream()
            .filter(direction -> direction.getAxis().isHorizontal())
            .sorted((left, right) -> Integer.compare(left.get3DDataValue(), right.get3DDataValue()))
            .findFirst()
            .orElse(null);

        if (configuration.autoRotate() && rotationFace == null) {
            return new AttachmentResult(false, null);
        }
        return new AttachmentResult(true, rotationFace);
    }

    private static boolean matchesAny(
        BlockState state,
        List<PortSingleBlockConfiguration.AttachmentBlock> allowedBlocks
    ) {
        for (PortSingleBlockConfiguration.AttachmentBlock allowed : allowedBlocks) {
            if (!state.is(allowed.block())) {
                continue;
            }
            boolean matchesStates = true;
            for (Map.Entry<String, String> predicate : allowed.states().entrySet()) {
                Property<?> property = state.getBlock().getStateDefinition().getProperty(predicate.getKey());
                if (property == null || !matchesProperty(state, property, predicate.getValue())) {
                    matchesStates = false;
                    break;
                }
            }
            if (matchesStates) {
                return true;
            }
        }
        return false;
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private static boolean matchesProperty(BlockState state, Property property, String expectedValue) {
        Optional<?> expected = property.getValue(expectedValue);
        return expected.isPresent() && Objects.equals(state.getValue(property), expected.get());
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

    private static BlockState rotateToAttachmentFace(BlockState state, Direction face) {
        if (face == null) {
            return null;
        }
        Property<?> property = state.getBlock().getStateDefinition().getProperty("block_face");
        if (!(property instanceof DirectionProperty directionProperty)
            || !directionProperty.getPossibleValues().contains(face)) {
            return null;
        }
        return setDirection(state, directionProperty, face);
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private static BlockState setDirection(BlockState state, DirectionProperty property, Direction direction) {
        return state.setValue(property, direction);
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
                    return setDirection(state, directionProperty, selected);
                }
            }
        }
        return state;
    }
}
