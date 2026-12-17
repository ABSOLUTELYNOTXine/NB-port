package dev.xine.nbport.placement;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;
import net.minecraft.core.BlockPos;
import net.minecraft.util.RandomSource;
import net.minecraft.util.valueproviders.IntProvider;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.levelgen.placement.PlacementContext;
import net.minecraft.world.level.levelgen.placement.PlacementModifier;
import net.minecraft.world.level.levelgen.placement.PlacementModifierType;

public final class PortBedrockScatterPlacement extends PlacementModifier {
    public record Axis(String distribution, int min, int max, int stepSize, int gridOffset) {
        public static final Codec<Axis> CODEC = RecordCodecBuilder.create(instance -> instance.group(
            Codec.STRING.fieldOf("distribution").forGetter(Axis::distribution),
            Codec.INT.fieldOf("min").forGetter(Axis::min),
            Codec.INT.fieldOf("max").forGetter(Axis::max),
            Codec.intRange(1, 4096).optionalFieldOf("step_size", 1).forGetter(Axis::stepSize),
            Codec.INT.optionalFieldOf("grid_offset", 0).forGetter(Axis::gridOffset)
        ).apply(instance, Axis::new));

        public Axis {
            if (!List.of("fixed", "uniform", "uniform_inclusive", "gaussian", "inverse_gaussian", "triangle", "fixed_grid", "jittered_grid", "heightmap").contains(distribution)) {
                throw new IllegalArgumentException("Unsupported Bedrock coordinate distribution: " + distribution);
            }
            if (min > max) {
                throw new IllegalArgumentException("Bedrock coordinate minimum exceeds maximum");
            }
            stepSize = Math.max(1, stepSize);
        }

        int gridMinimum() {
            int projected = Math.max(this.min, Math.min(0, this.max));
            return this.min - projected + this.gridOffset;
        }

        int gridMaximum() {
            int projected = Math.max(this.min, Math.min(0, this.max));
            return this.max - projected + this.gridOffset;
        }

        int gridSize() {
            return (gridMaximum() - gridMinimum()) / this.stepSize + 1;
        }
    }

    public static final Codec<PortBedrockScatterPlacement> CODEC = RecordCodecBuilder.create(instance -> instance.group(
        IntProvider.CODEC.fieldOf("iterations").forGetter(PortBedrockScatterPlacement::iterations),
        Codec.STRING.optionalFieldOf("iterations_expression", "").forGetter(PortBedrockScatterPlacement::iterationsExpression),
        Codec.STRING.optionalFieldOf("coordinate_eval_order", "xzy").forGetter(PortBedrockScatterPlacement::coordinateEvalOrder),
        Axis.CODEC.fieldOf("x").forGetter(PortBedrockScatterPlacement::x),
        Axis.CODEC.fieldOf("y").forGetter(PortBedrockScatterPlacement::y),
        Axis.CODEC.fieldOf("z").forGetter(PortBedrockScatterPlacement::z)
    ).apply(instance, PortBedrockScatterPlacement::new));

    private final IntProvider iterations;
    private final String iterationsExpression;
    private final String coordinateEvalOrder;
    private final Axis x;
    private final Axis y;
    private final Axis z;

    public PortBedrockScatterPlacement(IntProvider iterations, String coordinateEvalOrder, Axis x, Axis y, Axis z) {
        this(iterations, "", coordinateEvalOrder, x, y, z);
    }

    public PortBedrockScatterPlacement(IntProvider iterations, String iterationsExpression,
                                       String coordinateEvalOrder, Axis x, Axis y, Axis z) {
        this.iterations = iterations;
        this.iterationsExpression = iterationsExpression;
        this.coordinateEvalOrder = coordinateEvalOrder;
        this.x = x;
        this.y = y;
        this.z = z;
    }

    public IntProvider iterations() {
        return this.iterations;
    }

    public String iterationsExpression() {
        return this.iterationsExpression;
    }

    public String coordinateEvalOrder() {
        return this.coordinateEvalOrder;
    }

    public Axis x() {
        return this.x;
    }

    public Axis y() {
        return this.y;
    }

    public Axis z() {
        return this.z;
    }

    @Override
    public Stream<BlockPos> getPositions(PlacementContext context, RandomSource random, BlockPos origin) {
        double sampledIterations = this.iterationsExpression.isBlank()
            ? this.iterations.sample(random)
            : PortMolangExpression.evaluate(this.iterationsExpression, origin, context, random);
        int count = Math.max(0, Math.min(16384, (int) Math.floor(sampledIterations)));
        List<AxisStep> gridAxes = new ArrayList<>();
        for (int index = 0; index < this.coordinateEvalOrder.length(); index++) {
            char coordinate = this.coordinateEvalOrder.charAt(index);
            Axis axis = axis(coordinate);
            if (axis.distribution().equals("fixed_grid") || axis.distribution().equals("jittered_grid")) {
                gridAxes.add(new AxisStep(coordinate, axis, gridAxes.stream().mapToLong(step -> step.axis().gridSize()).reduce(1L, (left, right) -> left * right)));
            }
        }

        List<BlockPos> positions = new ArrayList<>(Math.min(count, 4096));
        for (int iteration = 0; iteration < count; iteration++) {
            int xOffset = 0;
            int yOffset = 0;
            int zOffset = 0;
            for (int index = 0; index < this.coordinateEvalOrder.length(); index++) {
                char coordinate = this.coordinateEvalOrder.charAt(index);
                int worldX = origin.getX() + xOffset;
                int worldZ = origin.getZ() + zOffset;
                int value = coordinateValue(axis(coordinate), coordinate, iteration, gridAxes,
                    context, random, origin, worldX, worldZ);
                switch (coordinate) {
                    case 'x' -> xOffset = value;
                    case 'y' -> yOffset = value;
                    case 'z' -> zOffset = value;
                    default -> throw new IllegalArgumentException("Invalid coordinate evaluation order: " + this.coordinateEvalOrder);
                }
            }
            positions.add(origin.offset(xOffset, yOffset, zOffset));
        }
        return positions.stream();
    }

    private record AxisStep(char coordinate, Axis axis, long stride) {
    }

    private Axis axis(char coordinate) {
        return switch (coordinate) {
            case 'x' -> this.x;
            case 'y' -> this.y;
            case 'z' -> this.z;
            default -> throw new IllegalArgumentException("Invalid coordinate in Bedrock evaluation order: " + coordinate);
        };
    }

    private int coordinateValue(Axis axis, char coordinate, int iteration, List<AxisStep> gridAxes,
                                PlacementContext context, RandomSource random, BlockPos origin) {
        return coordinateValue(axis, coordinate, iteration, gridAxes, context, random, origin,
            origin.getX(), origin.getZ());
    }

    private int coordinateValue(Axis axis, char coordinate, int iteration, List<AxisStep> gridAxes,
                                PlacementContext context, RandomSource random, BlockPos origin,
                                int worldX, int worldZ) {
        return switch (axis.distribution()) {
            case "fixed" -> axis.min();
            case "uniform" -> axis.min() + (axis.max() > axis.min()
                ? random.nextInt(axis.max() - axis.min())
                : 0);
            case "uniform_inclusive" -> axis.min() + (axis.max() > axis.min()
                ? random.nextInt(axis.max() - axis.min() + 1)
                : 0);
            case "gaussian" -> gaussianValue(axis, random);
            case "inverse_gaussian" -> inverseGaussianValue(axis, random);
            case "triangle" -> triangleValue(axis, random);
            case "fixed_grid", "jittered_grid" -> {
                AxisStep step = gridAxes.stream().filter(value -> value.coordinate() == coordinate).findFirst().orElseThrow();
                int index = (int) ((iteration / step.stride()) % axis.gridSize());
                int cellStart = axis.gridMinimum() + index * axis.stepSize();
                if (axis.distribution().equals("fixed_grid")) {
                    yield cellStart;
                }
                int cellEnd = Math.min(axis.gridMaximum(), cellStart + axis.stepSize() - 1);
                yield cellStart + (cellEnd > cellStart ? random.nextInt(cellEnd - cellStart + 1) : 0);
            }
            case "heightmap" -> context.getLevel().getHeight(Heightmap.Types.WORLD_SURFACE_WG, worldX, worldZ) - origin.getY() + axis.min();
            default -> throw new IllegalStateException("Unsupported coordinate distribution: " + axis.distribution());
        };
    }

    private static int gaussianValue(Axis axis, RandomSource random) {
        if (axis.max() <= axis.min() + 1) {
            return axis.min();
        }
        double center = (axis.min() + axis.max() - 1) / 2.0;
        double deviation = Math.max(1.0 / 6.0, (axis.max() - axis.min()) / 6.0);
        for (int attempt = 0; attempt < 32; attempt++) {
            double sample = center + random.nextGaussian() * deviation;
            if (sample >= axis.min() && sample < axis.max()) {
                return (int) Math.floor(sample);
            }
        }
        return Math.max(axis.min(), Math.min(axis.max() - 1, (int) Math.round(center)));
    }

    private static int inverseGaussianValue(Axis axis, RandomSource random) {
        if (axis.max() <= axis.min() + 1) {
            return axis.min();
        }
        int edge = random.nextBoolean() ? axis.min() : axis.max() - 1;
        double deviation = Math.max(1.0 / 6.0, (axis.max() - axis.min()) / 6.0);
        double inward = Math.abs(random.nextGaussian()) * deviation;
        int sample = edge == axis.min()
            ? (int) Math.floor(edge + inward)
            : (int) Math.ceil(edge - inward);
        return Math.max(axis.min(), Math.min(axis.max() - 1, sample));
    }

    private static int triangleValue(Axis axis, RandomSource random) {
        if (axis.max() <= axis.min()) {
            return axis.min();
        }
        double sample = (random.nextDouble() + random.nextDouble()) / 2.0;
        int value = axis.min() + (int) Math.floor(sample * (axis.max() - axis.min()));
        return Math.max(axis.min(), Math.min(axis.max() - 1, value));
    }

    @Override
    public PlacementModifierType<?> type() {
        return PortPlacementModifiers.BEDROCK_SCATTER.get();
    }
}
