package dev.xine.nbport.placement;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.BlockPos;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.levelgen.placement.PlacementContext;

public final class PortMolangExpression {
    private PortMolangExpression() {
    }

    public static double evaluate(String source, BlockPos origin, PlacementContext placementContext, RandomSource random) {
        if (source == null || source.isBlank() || source.length() > 16384) {
            return 0.0;
        }
        State state = new State(origin, placementContext, random);
        return new Parser(source, state).evaluate();
    }

    @FunctionalInterface
    private interface Node {
        double evaluate(State state);
    }

    private static final class State {
        private final BlockPos origin;
        private final PlacementContext placementContext;
        private final RandomSource random;
        private final Map<String, Double> variables = new HashMap<>();

        private State(BlockPos origin, PlacementContext placementContext, RandomSource random) {
            this.origin = origin;
            this.placementContext = placementContext;
            this.random = random;
            this.variables.put("v.originx", (double) origin.getX());
            this.variables.put("v.originy", (double) origin.getY());
            this.variables.put("v.originz", (double) origin.getZ());
            this.variables.put("v.worldx", (double) origin.getX());
            this.variables.put("v.worldy", (double) origin.getY());
            this.variables.put("v.worldz", (double) origin.getZ());
        }

        private double variable(String name) {
            if (name.equals("pi") || name.equals("math.pi")) {
                return Math.PI;
            }
            if (name.equals("true")) {
                return 1.0;
            }
            if (name.equals("false")) {
                return 0.0;
            }
            return this.variables.getOrDefault(name, 0.0);
        }

        private double function(String name, List<Double> arguments) {
            double a = argument(arguments, 0);
            double b = argument(arguments, 1);
            return switch (name) {
                case "math.abs" -> Math.abs(a);
                case "math.floor" -> Math.floor(a);
                case "math.ceil" -> Math.ceil(a);
                case "math.round" -> Math.floor(a + 0.5);
                case "math.sqrt" -> Math.sqrt(Math.max(0.0, a));
                case "math.sin" -> Math.sin(a);
                case "math.cos" -> Math.cos(a);
                case "math.tan" -> Math.tan(a);
                case "math.asin" -> Math.asin(a);
                case "math.acos" -> Math.acos(a);
                case "math.atan" -> Math.atan(a);
                case "math.pow" -> Math.pow(a, b);
                case "math.mod" -> b == 0.0 ? 0.0 : a - Math.floor(a / b) * b;
                case "math.min" -> Math.min(a, b);
                case "math.max" -> Math.max(a, b);
                case "math.random_integer" -> randomInteger(a, b);
                case "q.noise", "query.noise" -> simplexNoise(a, b);
                case "q.heightmap", "query.heightmap" -> this.placementContext.getLevel().getHeight(
                    Heightmap.Types.WORLD_SURFACE_WG,
                    (int) Math.floor(a),
                    (int) Math.floor(b)
                );
                default -> 0.0;
            };
        }

        private double randomInteger(double first, double second) {
            int minimum = (int) Math.ceil(Math.min(first, second));
            int maximum = (int) Math.floor(Math.max(first, second));
            if (maximum <= minimum) {
                return minimum;
            }
            long width = (long) maximum - minimum + 1L;
            if (width > Integer.MAX_VALUE) {
                return minimum + this.random.nextInt(Integer.MAX_VALUE);
            }
            return minimum + this.random.nextInt((int) width);
        }

        private static double argument(List<Double> arguments, int index) {
            return index < arguments.size() ? arguments.get(index) : 0.0;
        }
    }

    private static final class Parser {
        private final List<String> tokens;
        private final State state;
        private int index;

        private Parser(String source, State state) {
            this.tokens = tokenize(source);
            this.state = state;
        }

        private double evaluate() {
            double result = 0.0;
            int statementCount = 0;
            while (this.index < this.tokens.size() && statementCount++ < 1024) {
                if (match(";")) {
                    continue;
                }
                if (match("return")) {
                    Node expression = parseConditional();
                    result = expression.evaluate(this.state);
                    break;
                }
                if (isIdentifier(peek()) && "=".equals(peek(1))) {
                    String name = consume();
                    consume();
                    result = parseConditional().evaluate(this.state);
                    this.state.variables.put(name, result);
                } else {
                    result = parseConditional().evaluate(this.state);
                }
                match(";");
            }
            return Double.isFinite(result) ? result : 0.0;
        }

        private Node parseConditional() {
            Node condition = parseOr();
            if (!match("?")) {
                return condition;
            }
            Node whenTrue = parseConditional();
            expect(":");
            Node whenFalse = parseConditional();
            return state -> truth(condition.evaluate(state))
                ? whenTrue.evaluate(state)
                : whenFalse.evaluate(state);
        }

        private Node parseOr() {
            Node left = parseAnd();
            while (match("||")) {
                Node first = left;
                Node right = parseAnd();
                left = state -> truth(first.evaluate(state)) || truth(right.evaluate(state)) ? 1.0 : 0.0;
            }
            return left;
        }

        private Node parseAnd() {
            Node left = parseEquality();
            while (match("&&")) {
                Node first = left;
                Node right = parseEquality();
                left = state -> truth(first.evaluate(state)) && truth(right.evaluate(state)) ? 1.0 : 0.0;
            }
            return left;
        }

        private Node parseEquality() {
            Node left = parseComparison();
            while (true) {
                if (match("==")) {
                    Node first = left;
                    Node right = parseComparison();
                    left = state -> first.evaluate(state) == right.evaluate(state) ? 1.0 : 0.0;
                } else if (match("!=")) {
                    Node first = left;
                    Node right = parseComparison();
                    left = state -> first.evaluate(state) != right.evaluate(state) ? 1.0 : 0.0;
                } else {
                    return left;
                }
            }
        }

        private Node parseComparison() {
            Node left = parseAdditive();
            while (true) {
                if (match(">")) {
                    Node first = left;
                    Node right = parseAdditive();
                    left = state -> first.evaluate(state) > right.evaluate(state) ? 1.0 : 0.0;
                } else if (match(">=")) {
                    Node first = left;
                    Node right = parseAdditive();
                    left = state -> first.evaluate(state) >= right.evaluate(state) ? 1.0 : 0.0;
                } else if (match("<")) {
                    Node first = left;
                    Node right = parseAdditive();
                    left = state -> first.evaluate(state) < right.evaluate(state) ? 1.0 : 0.0;
                } else if (match("<=")) {
                    Node first = left;
                    Node right = parseAdditive();
                    left = state -> first.evaluate(state) <= right.evaluate(state) ? 1.0 : 0.0;
                } else {
                    return left;
                }
            }
        }

        private Node parseAdditive() {
            Node left = parseMultiplicative();
            while (true) {
                if (match("+")) {
                    Node first = left;
                    Node right = parseMultiplicative();
                    left = state -> first.evaluate(state) + right.evaluate(state);
                } else if (match("-")) {
                    Node first = left;
                    Node right = parseMultiplicative();
                    left = state -> first.evaluate(state) - right.evaluate(state);
                } else {
                    return left;
                }
            }
        }

        private Node parseMultiplicative() {
            Node left = parsePower();
            while (true) {
                if (match("*")) {
                    Node first = left;
                    Node right = parsePower();
                    left = state -> first.evaluate(state) * right.evaluate(state);
                } else if (match("/")) {
                    Node first = left;
                    Node right = parsePower();
                    left = state -> {
                        double divisor = right.evaluate(state);
                        return divisor == 0.0 ? 0.0 : first.evaluate(state) / divisor;
                    };
                } else if (match("%")) {
                    Node first = left;
                    Node right = parsePower();
                    left = state -> {
                        double divisor = right.evaluate(state);
                        return divisor == 0.0 ? 0.0 : first.evaluate(state) % divisor;
                    };
                } else {
                    return left;
                }
            }
        }

        private Node parsePower() {
            Node left = parseUnary();
            if (match("^")) {
                Node right = parsePower();
                return state -> Math.pow(left.evaluate(state), right.evaluate(state));
            }
            return left;
        }

        private Node parseUnary() {
            if (match("!")) {
                Node value = parseUnary();
                return state -> truth(value.evaluate(state)) ? 0.0 : 1.0;
            }
            if (match("-")) {
                Node value = parseUnary();
                return state -> -value.evaluate(state);
            }
            if (match("+")) {
                return parseUnary();
            }
            return parsePrimary();
        }

        private Node parsePrimary() {
            if (match("(")) {
                Node value = parseConditional();
                expect(")");
                return value;
            }
            String token = consume();
            if (token == null) {
                return state -> 0.0;
            }
            if (isNumber(token)) {
                double number;
                try {
                    number = Double.parseDouble(token);
                } catch (NumberFormatException ignored) {
                    number = 0.0;
                }
                double parsedNumber = number;
                return state -> parsedNumber;
            }
            if (isIdentifier(token)) {
                if (!match("(")) {
                    return state -> state.variable(token);
                }
                List<Node> arguments = new ArrayList<>();
                if (!match(")")) {
                    do {
                        arguments.add(parseConditional());
                    } while (match(","));
                    expect(")");
                }
                return state -> {
                    List<Double> values = new ArrayList<>(arguments.size());
                    for (Node argument : arguments) {
                        values.add(argument.evaluate(state));
                    }
                    return state.function(token, values);
                };
            }
            return state -> 0.0;
        }

        private boolean match(String token) {
            if (token.equals(peek())) {
                this.index++;
                return true;
            }
            return false;
        }

        private void expect(String token) {
            if (!match(token)) {
                throw new IllegalArgumentException("Expected Molang token " + token + " but found " + peek());
            }
        }

        private String consume() {
            return this.index < this.tokens.size() ? this.tokens.get(this.index++) : null;
        }

        private String peek() {
            return peek(0);
        }

        private String peek(int offset) {
            int position = this.index + offset;
            return position >= 0 && position < this.tokens.size() ? this.tokens.get(position) : null;
        }
    }

    private static boolean truth(double value) {
        return value != 0.0 && !Double.isNaN(value);
    }

    private static boolean isNumber(String token) {
        return token != null && (Character.isDigit(token.charAt(0)) || token.charAt(0) == '.');
    }

    private static boolean isIdentifier(String token) {
        return token != null && !token.isEmpty()
            && (Character.isLetter(token.charAt(0)) || token.charAt(0) == '_');
    }

    private static List<String> tokenize(String source) {
        List<String> tokens = new ArrayList<>();
        for (int index = 0; index < source.length();) {
            char current = source.charAt(index);
            if (Character.isWhitespace(current)) {
                index++;
                continue;
            }
            if (Character.isDigit(current) || current == '.') {
                int start = index++;
                while (index < source.length()) {
                    char next = source.charAt(index);
                    if (Character.isDigit(next) || next == '.') {
                        index++;
                    } else if ((next == 'e' || next == 'E') && index + 1 < source.length()) {
                        index++;
                        if (source.charAt(index) == '+' || source.charAt(index) == '-') {
                            index++;
                        }
                    } else {
                        break;
                    }
                }
                tokens.add(source.substring(start, index));
                continue;
            }
            if (Character.isLetter(current) || current == '_') {
                int start = index++;
                while (index < source.length()) {
                    char next = source.charAt(index);
                    if (Character.isLetterOrDigit(next) || next == '_' || next == '.') {
                        index++;
                    } else {
                        break;
                    }
                }
                tokens.add(source.substring(start, index));
                continue;
            }
            if (index + 1 < source.length()) {
                String pair = source.substring(index, index + 2);
                if (pair.equals("&&") || pair.equals("||") || pair.equals(">=")
                        || pair.equals("<=") || pair.equals("==") || pair.equals("!=")) {
                    tokens.add(pair);
                    index += 2;
                    continue;
                }
            }
            tokens.add(Character.toString(current));
            index++;
            if (tokens.size() > 8192) {
                throw new IllegalArgumentException("Molang expression has too many tokens");
            }
        }
        return tokens;
    }

    private static double simplexNoise(double x, double z) {
        final double f2 = 0.5 * (Math.sqrt(3.0) - 1.0);
        final double g2 = (3.0 - Math.sqrt(3.0)) / 6.0;
        double skew = (x + z) * f2;
        int i = fastFloor(x + skew);
        int j = fastFloor(z + skew);
        double unskew = (i + j) * g2;
        double x0 = x - (i - unskew);
        double z0 = z - (j - unskew);
        int i1;
        int j1;
        if (x0 > z0) {
            i1 = 1;
            j1 = 0;
        } else {
            i1 = 0;
            j1 = 1;
        }
        double x1 = x0 - i1 + g2;
        double z1 = z0 - j1 + g2;
        double x2 = x0 - 1.0 + 2.0 * g2;
        double z2 = z0 - 1.0 + 2.0 * g2;
        double n0 = contribution(i, j, x0, z0);
        double n1 = contribution(i + i1, j + j1, x1, z1);
        double n2 = contribution(i + 1, j + 1, x2, z2);
        return Math.max(-1.0, Math.min(1.0, 70.0 * (n0 + n1 + n2)));
    }

    private static double contribution(int x, int z, double dx, double dz) {
        double attenuation = 0.5 - dx * dx - dz * dz;
        if (attenuation < 0.0) {
            return 0.0;
        }
        int hash = x * 374761393 + z * 668265263 + 0x5bd1e995;
        hash = (hash ^ (hash >>> 13)) * 1274126177;
        hash ^= hash >>> 16;
        int gradient = hash & 7;
        double dot = switch (gradient) {
            case 0 -> dx + dz;
            case 1 -> -dx + dz;
            case 2 -> dx - dz;
            case 3 -> -dx - dz;
            case 4 -> dx;
            case 5 -> -dx;
            case 6 -> dz;
            default -> -dz;
        };
        attenuation *= attenuation;
        return attenuation * attenuation * dot;
    }

    private static int fastFloor(double value) {
        int integer = (int) value;
        return value < integer ? integer - 1 : integer;
    }
}
