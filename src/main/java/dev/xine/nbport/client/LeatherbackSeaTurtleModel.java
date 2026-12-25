package dev.xine.nbport.client;
import dev.xine.nbport.NBPort;
import dev.xine.nbport.entity.LeatherbackSeaTurtleEntity;
import net.minecraft.resources.ResourceLocation;
import software.bernie.geckolib.model.GeoModel;
public final class LeatherbackSeaTurtleModel extends GeoModel<LeatherbackSeaTurtleEntity> {
    @Override public ResourceLocation getModelResource(LeatherbackSeaTurtleEntity entity) {
        return new ResourceLocation(NBPort.MOD_ID, entity.isBaby() ? "geo/entity/leatherback_sea_turtle_baby.geo.json" : "geo/entity/leatherback_sea_turtle.geo.json");
    }
    @Override public ResourceLocation getTextureResource(LeatherbackSeaTurtleEntity entity) {
        return new ResourceLocation(NBPort.MOD_ID, entity.isBaby() ? "textures/entity/leatherback_sea_turtle_baby.png" : "textures/entity/leatherback_sea_turtle.png");
    }
    @Override public ResourceLocation getAnimationResource(LeatherbackSeaTurtleEntity entity) {
        return new ResourceLocation(NBPort.MOD_ID, "animations/entity/leatherback_sea_turtle.animation.json");
    }
}
