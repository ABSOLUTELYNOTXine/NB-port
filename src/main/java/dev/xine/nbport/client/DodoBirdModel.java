package dev.xine.nbport.client;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.entity.DodoBirdEntity;
import net.minecraft.resources.ResourceLocation;
import software.bernie.geckolib.model.GeoModel;

public final class DodoBirdModel extends GeoModel<DodoBirdEntity> {
    @Override
    public ResourceLocation getModelResource(DodoBirdEntity entity) {
        String model = entity.isBaby()
            ? "geo/entity/dodo_bird_baby.geo.json"
            : "geo/entity/dodo_bird.geo.json";
        return new ResourceLocation(NBPort.MOD_ID, model);
    }

    @Override
    public ResourceLocation getTextureResource(DodoBirdEntity entity) {
        String texture = entity.isBaby()
            ? "textures/entity/dodo_bird_baby.png"
            : "textures/entity/dodo_bird.png";
        return new ResourceLocation(NBPort.MOD_ID, texture);
    }

    @Override
    public ResourceLocation getAnimationResource(DodoBirdEntity entity) {
        return new ResourceLocation(NBPort.MOD_ID, "animations/entity/dodo_bird.animation.json");
    }
}
