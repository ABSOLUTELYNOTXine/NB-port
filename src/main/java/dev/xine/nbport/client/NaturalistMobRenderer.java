package dev.xine.nbport.client;

import dev.xine.nbport.entity.NaturalistMob;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import software.bernie.geckolib.renderer.GeoEntityRenderer;

public final class NaturalistMobRenderer extends GeoEntityRenderer<NaturalistMob> {
    public NaturalistMobRenderer(EntityRendererProvider.Context context) {
        super(context, new NaturalistMobModel());
        this.shadowRadius = 0.45F;
    }
}
