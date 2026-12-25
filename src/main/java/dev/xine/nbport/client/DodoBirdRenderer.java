package dev.xine.nbport.client;

import dev.xine.nbport.entity.DodoBirdEntity;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import software.bernie.geckolib.renderer.GeoEntityRenderer;

public final class DodoBirdRenderer extends GeoEntityRenderer<DodoBirdEntity> {
    public DodoBirdRenderer(EntityRendererProvider.Context context) {
        super(context, new DodoBirdModel());
        this.shadowRadius = 0.35F;
    }
}
