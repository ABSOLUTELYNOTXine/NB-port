package dev.xine.nbport.client;
import dev.xine.nbport.entity.LeatherbackSeaTurtleEntity;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import software.bernie.geckolib.renderer.GeoEntityRenderer;
public final class LeatherbackSeaTurtleRenderer extends GeoEntityRenderer<LeatherbackSeaTurtleEntity> {
    public LeatherbackSeaTurtleRenderer(EntityRendererProvider.Context context) {
        super(context, new LeatherbackSeaTurtleModel());
        this.shadowRadius = 0.7F;
    }
}
