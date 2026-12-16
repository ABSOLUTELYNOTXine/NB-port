package dev.xine.nbport.client;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.entity.NaturalistMob;
import dev.xine.nbport.entity.NaturalistMobDefinition;
import net.minecraft.resources.ResourceLocation;
import software.bernie.geckolib.model.GeoModel;

public final class NaturalistMobModel extends GeoModel<NaturalistMob> {
    @Override
    public ResourceLocation getModelResource(NaturalistMob mob) {
        NaturalistMobDefinition definition = mob.getDefinition();
        String path = mob.isBaby() && definition.babyModel() != null ? definition.babyModel() : definition.model();
        return new ResourceLocation(NBPort.MOD_ID, path);
    }

    @Override
    public ResourceLocation getTextureResource(NaturalistMob mob) {
        NaturalistMobDefinition definition = mob.getDefinition();
        String path = mob.isBaby() && definition.babyTexture() != null ? definition.babyTexture() : definition.texture();
        return new ResourceLocation(NBPort.MOD_ID, "textures/" + path + ".png");
    }

    @Override
    public ResourceLocation getAnimationResource(NaturalistMob mob) {
        return new ResourceLocation(NBPort.MOD_ID, mob.getDefinition().animation());
    }
}
