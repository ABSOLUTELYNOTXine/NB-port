package dev.xine.nbport.validation;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import software.bernie.geckolib.core.molang.MolangException;
import software.bernie.geckolib.core.molang.MolangParser;

import java.io.Reader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

public final class MolangValidation {
    private static int expressions;
    private static final List<String> failures = new ArrayList<>();

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected the generated GeckoLib animation directory");
        }
        Path root = Path.of(args[0]);
        if (!Files.isDirectory(root)) {
            throw new IllegalStateException("Generated animation directory does not exist: " + root);
        }

        List<Path> files;
        try (Stream<Path> paths = Files.walk(root)) {
            files = paths.filter(Files::isRegularFile)
                .filter(path -> path.getFileName().toString().endsWith(".json"))
                .sorted(Comparator.naturalOrder())
                .toList();
        }

        for (Path file : files) {
            validateFile(root, file);
        }

        System.out.println("GeckoLib 4.8.6 Molang validation: " + expressions
            + " keyframe expressions checked across " + files.size() + " animation files.");
        if (!failures.isEmpty()) {
            failures.forEach(System.err::println);
            throw new IllegalStateException("GeckoLib rejected " + failures.size() + " animation expressions");
        }
    }

    private static void validateFile(Path root, Path file) throws Exception {
        JsonObject document;
        try (Reader reader = Files.newBufferedReader(file)) {
            document = JsonParser.parseReader(reader).getAsJsonObject();
        }
        JsonObject animations = document.getAsJsonObject("animations");
        if (animations == null) {
            return;
        }
        for (Map.Entry<String, JsonElement> animationEntry : animations.entrySet()) {
            JsonObject animation = animationEntry.getValue().getAsJsonObject();
            JsonObject bones = animation.getAsJsonObject("bones");
            if (bones == null) {
                continue;
            }
            for (Map.Entry<String, JsonElement> boneEntry : bones.entrySet()) {
                JsonObject bone = boneEntry.getValue().getAsJsonObject();
                for (String channel : List.of("rotation", "position", "scale")) {
                    JsonElement value = bone.get(channel);
                    if (value != null) {
                        validateChannel(value, file, animationEntry.getKey(), boneEntry.getKey(), channel);
                    }
                }
            }
        }
    }

    private static void validateChannel(JsonElement element, Path file, String animation, String bone, String channel) {
        if (element.isJsonPrimitive()) {
            parseValue(element, file, animation, bone, channel);
            return;
        }
        if (element.isJsonArray()) {
            validateVector(element.getAsJsonArray(), file, animation, bone, channel);
            return;
        }
        if (!element.isJsonObject()) {
            failures.add(location(file, animation, bone, channel) + " is not a valid keyframe value");
            return;
        }

        JsonObject object = element.getAsJsonObject();
        if (object.has("vector")) {
            validateVector(object.getAsJsonArray("vector"), file, animation, bone, channel);
            return;
        }
        if (object.has("pre") || object.has("post")) {
            if (object.has("pre")) {
                validateVector(object.getAsJsonArray("pre"), file, animation, bone, channel + ".pre");
            }
            if (object.has("post")) {
                validateVector(object.getAsJsonArray("post"), file, animation, bone, channel + ".post");
            }
            return;
        }
        for (Map.Entry<String, JsonElement> frame : object.entrySet()) {
            validateChannel(frame.getValue(), file, animation, bone, channel + "@" + frame.getKey());
        }
    }

    private static void validateVector(JsonArray vector, Path file, String animation, String bone, String channel) {
        if (vector.size() != 3) {
            failures.add(location(file, animation, bone, channel) + " has " + vector.size()
                + " axes instead of three");
            return;
        }
        for (int axis = 0; axis < 3; axis++) {
            parseValue(vector.get(axis), file, animation, bone, channel + "[" + axis + "]");
        }
    }

    private static void parseValue(JsonElement value, Path file, String animation, String bone, String channel) {
        expressions++;
        try {
            MolangParser.parseJson(value);
        } catch (MolangException | RuntimeException error) {
            failures.add(location(file, animation, bone, channel) + ": " + error.getMessage());
        }
    }

    private static String location(Path file, String animation, String bone, String channel) {
        return file.getFileName() + " / " + animation + " / " + bone + " / " + channel;
    }

    private MolangValidation() {
    }
}
