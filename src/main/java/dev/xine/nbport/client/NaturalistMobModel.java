package dev.xine.nbport.client;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.entity.NaturalistMob;
import dev.xine.nbport.entity.NaturalistMobDefinition;
import net.minecraft.resources.ResourceLocation;
import software.bernie.geckolib.model.GeoModel;
import software.bernie.geckolib.core.molang.MolangParser;

public final class NaturalistMobModel extends GeoModel<NaturalistMob> {
    @Override
    public ResourceLocation getModelResource(NaturalistMob mob) {
        NaturalistMobDefinition definition = mob.getDefinition();
        String variant = jellyVariant(mob);
        String path = variant == null ? null : definition.geometryVariants().get(variant);
        if (path == null && mob.isBaby()) {
            path = definition.babyModel();
        }
        if (path == null) {
            path = definition.geometryVariants().getOrDefault("default", definition.model());
        }
        return new ResourceLocation(NBPort.MOD_ID, path);
    }

    @Override
    public ResourceLocation getTextureResource(NaturalistMob mob) {
        NaturalistMobDefinition definition = mob.getDefinition();
        String variant = jellyVariant(mob);
        String path = variant == null
            ? definition.textureVariants().get(mob.getSourceTextureVariant())
            : definition.textureVariants().get(variant);
        if (path == null && mob.isBaby()) {
            path = definition.babyTexture();
        }
        if (path == null && mob.isBaby()) {
            path = definition.textureVariants().get("baby");
        }
        if (path == null) {
            path = definition.textureVariants().getOrDefault("default", definition.texture());
        }
        return new ResourceLocation(NBPort.MOD_ID, "textures/" + path + ".png");
    }

    private static String jellyVariant(NaturalistMob mob) {
        if (!"jelly".equals(mob.getDefinition().id())) {
            return null;
        }
        return switch (mob.getJellySize()) {
            case 0 -> "small";
            case 2 -> "large";
            default -> "medium";
        };
    }

    @Override
    public ResourceLocation getAnimationResource(NaturalistMob mob) {
        return new ResourceLocation(NBPort.MOD_ID, mob.getDefinition().animation());
    }

    @Override
    public void applyMolangQueries(NaturalistMob mob, double animTime) {
        super.applyMolangQueries(mob, animTime);
        MolangParser.INSTANCE.setValue(
            "query.nbport_sleeping",
            () -> mob.isSourceSleeping() ? 1.0D : 0.0D
        );
    }
}
