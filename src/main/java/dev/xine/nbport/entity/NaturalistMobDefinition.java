package dev.xine.nbport.entity;

import java.util.List;
import java.util.Map;

public record NaturalistMobDefinition(
    String id,
    double width,
    double height,
    double health,
    double speed,
    double attackDamage,
    double babySpawnChance,
    double babyHealth,
    int babyAgeTicks,
    boolean aquatic,
    boolean amphibious,
    boolean flying,
    boolean panic,
    boolean hurtByTarget,
    boolean melee,
    boolean targetPlayers,
    boolean breed,
    boolean followParent,
    boolean tempt,
    boolean randomStroll,
    boolean lookAtPlayer,
    boolean randomLook,
    boolean swim,
    List<String> breedItems,
    List<String> temptItems,
    List<String> families,
    List<String> targetFamilies,
    List<String> targetBabyFamilies,
    String model,
    String babyModel,
    String texture,
    String babyTexture,
    Map<String, String> geometryVariants,
    Map<String, String> textureVariants,
    String animation,
    String idleAnimation,
    String walkAnimation,
    String runAnimation,
    String flyAnimation,
    Map<String, String> animationAliases,
    Map<String, String> soundEffects,
    String lootTable,
    boolean spawnEgg
) {
    public NaturalistMobDefinition {
        breedItems = List.copyOf(breedItems);
        temptItems = List.copyOf(temptItems);
        families = List.copyOf(families);
        targetFamilies = List.copyOf(targetFamilies);
        targetBabyFamilies = List.copyOf(targetBabyFamilies);
        geometryVariants = Map.copyOf(geometryVariants);
        textureVariants = Map.copyOf(textureVariants);
        animationAliases = Map.copyOf(animationAliases);
        soundEffects = Map.copyOf(soundEffects);
    }
}
