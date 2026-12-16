package dev.xine.nbport.feature;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.Optional;
import java.util.stream.Stream;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraft.world.level.levelgen.feature.FeaturePlaceContext;
import net.minecraft.world.level.levelgen.placement.PlacementContext;
import net.minecraft.world.level.levelgen.placement.PlacementModifier;
import net.minecraft.world.level.levelgen.placement.PlacedFeature;

public final class PortSequenceFeature extends Feature<PortSequenceConfiguration> {
    public PortSequenceFeature() {
        super(PortSequenceConfiguration.CODEC);
    }

    @Override
    public boolean place(FeaturePlaceContext<PortSequenceConfiguration> context) {
        if (context.config().steps().isEmpty()) {
            return false;
        }

        PlacementContext placementContext = new PlacementContext(
            context.level(),
            context.chunkGenerator(),
            Optional.empty()
        );
        BlockPos currentPosition = context.origin();

        for (PlacedFeature step : context.config().steps()) {
            Stream<BlockPos> positions = Stream.of(currentPosition);
            for (PlacementModifier modifier : step.placement()) {
                Stream<BlockPos> previous = positions;
                positions = previous.flatMap(position ->
                    modifier.getPositions(placementContext, context.random(), position)
                );
            }

            boolean placedAny = false;
            BlockPos lastSuccessfulPosition = currentPosition;
            try (Stream<BlockPos> candidates = positions) {
                Iterator<BlockPos> iterator = candidates.iterator();
                while (iterator.hasNext()) {
                    BlockPos candidate = iterator.next();
                    PortFeaturePosition.Capture capture = PortFeaturePosition.begin(candidate);
                    boolean placed;
                    try {
                        placed = step.feature().value().place(
                            context.level(),
                            context.chunkGenerator(),
                            context.random(),
                            candidate
                        );
                    } catch (RuntimeException | Error exception) {
                        PortFeaturePosition.finish(capture, false);
                        throw exception;
                    }

                    BlockPos outputPosition = PortFeaturePosition.finish(capture, placed);
                    if (placed) {
                        placedAny = true;
                        lastSuccessfulPosition = outputPosition;
                    }
                }
            }

            if (!placedAny) {
                return false;
            }
            currentPosition = lastSuccessfulPosition;
        }

        PortFeaturePosition.record(currentPosition);
        return true;
    }
}

final class PortFeaturePosition {
    static final class Capture {
        private final BlockPos fallback;
        private BlockPos lastSuccessful;

        private Capture(BlockPos fallback) {
            this.fallback = fallback.immutable();
        }
    }

    private static final ThreadLocal<Deque<Capture>> CAPTURES =
        ThreadLocal.withInitial(ArrayDeque::new);

    private PortFeaturePosition() {
    }

    static Capture begin(BlockPos fallback) {
        Capture capture = new Capture(fallback);
        CAPTURES.get().push(capture);
        return capture;
    }

    static void record(BlockPos position) {
        Deque<Capture> captures = CAPTURES.get();
        if (!captures.isEmpty()) {
            captures.peek().lastSuccessful = position.immutable();
        }
    }

    static BlockPos finish(Capture capture, boolean successful) {
        Deque<Capture> captures = CAPTURES.get();
        if (captures.isEmpty() || captures.peek() != capture) {
            throw new IllegalStateException("Feature position captures must finish in reverse start order");
        }

        captures.pop();
        BlockPos result = successful && capture.lastSuccessful != null
            ? capture.lastSuccessful
            : capture.fallback;
        if (successful && !captures.isEmpty()) {
            captures.peek().lastSuccessful = result;
        }
        if (captures.isEmpty()) {
            CAPTURES.remove();
        }
        return result;
    }
}
