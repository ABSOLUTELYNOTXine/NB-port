package dev.xine.nbport.feature;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraft.world.level.levelgen.feature.FeaturePlaceContext;

public final class PortSearchFeature extends Feature<PortSearchConfiguration> {
    public PortSearchFeature() {
        super(PortSearchConfiguration.CODEC);
    }

    @Override
    public boolean place(FeaturePlaceContext<PortSearchConfiguration> context) {
        PortSearchConfiguration configuration = context.config();
        int[] minimum = configuration.min().stream().mapToInt(Integer::intValue).toArray();
        int[] maximum = configuration.max().stream().mapToInt(Integer::intValue).toArray();

        for (int index = 0; index < 3; index++) {
            if (minimum[index] > maximum[index]) {
                return false;
            }
        }

        Direction axis = configuration.searchAxis();
        int axisIndex = axis.getAxis() == Direction.Axis.X ? 0
            : axis.getAxis() == Direction.Axis.Y ? 1 : 2;
        int firstIndex = -1;
        int secondIndex = -1;
        for (int index = 0; index < 3; index++) {
            if (index == axisIndex) {
                continue;
            }
            if (firstIndex < 0) {
                firstIndex = index;
            } else {
                secondIndex = index;
            }
        }

        int step = axis.getAxisDirection() == Direction.AxisDirection.POSITIVE ? 1 : -1;
        int axisStart = step > 0 ? minimum[axisIndex] : maximum[axisIndex];
        int axisEnd = step > 0 ? maximum[axisIndex] : minimum[axisIndex];
        int successes = 0;

        for (int axisCoordinate = axisStart; step > 0 ? axisCoordinate <= axisEnd : axisCoordinate >= axisEnd; axisCoordinate += step) {
            for (int firstCoordinate = minimum[firstIndex]; firstCoordinate <= maximum[firstIndex]; firstCoordinate++) {
                for (int secondCoordinate = minimum[secondIndex]; secondCoordinate <= maximum[secondIndex]; secondCoordinate++) {
                    int[] relative = new int[3];
                    relative[axisIndex] = axisCoordinate;
                    relative[firstIndex] = firstCoordinate;
                    relative[secondIndex] = secondCoordinate;

                    BlockPos candidate = context.origin().offset(relative[0], relative[1], relative[2]);
                    boolean placed = configuration.feature().value().place(
                        context.level(),
                        context.chunkGenerator(),
                        context.random(),
                        candidate
                    );
                    if (placed) {
                        successes++;
                        if (successes >= configuration.requiredSuccesses()) {
                            return true;
                        }
                    }
                }
            }
        }
        return false;
    }
}
