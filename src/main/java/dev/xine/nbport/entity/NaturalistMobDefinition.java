package dev.xine.nbport.entity;

import java.util.List;

public record NaturalistMobDefinition(
    String id, double width, double height, double health, double speed, double attackDamage,
    boolean aquatic, boolean amphibious, boolean flying, boolean panic, boolean hurtByTarget,
    boolean melee, boolean targetPlayers, boolean breed, boolean tempt, boolean randomStroll,
    boolean lookAtPlayer, boolean randomLook, boolean swim, List<String> foodItems,
    String model, String babyModel, String texture, String babyTexture, String animation,
    String idleAnimation, String walkAnimation, String runAnimation, String flyAnimation,
    String lootTable, boolean spawnEgg
) {
    public NaturalistMobDefinition {
        foodItems = List.copyOf(foodItems);
    }
}
