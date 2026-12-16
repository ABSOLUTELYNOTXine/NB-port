package dev.xine.nbport.client;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.xine.nbport.entity.NaturalistMob;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import software.bernie.geckolib.cache.object.BakedGeoModel;
import software.bernie.geckolib.renderer.GeoEntityRenderer;

public final class NaturalistMobRenderer extends GeoEntityRenderer<NaturalistMob> {
    public NaturalistMobRenderer(EntityRendererProvider.Context context) {
        super(context, new NaturalistMobModel());
        this.shadowRadius = 0.45F;
    }

    @Override
    public void preRender(
        PoseStack poseStack,
        NaturalistMob animatable,
        BakedGeoModel model,
        MultiBufferSource bufferSource,
        VertexConsumer buffer,
        boolean isReRender,
        float partialTick,
        int packedLight,
        int packedOverlay,
        float red,
        float green,
        float blue,
        float alpha
    ) {
        float scale = animatable.getJellyScale();
        if (scale != 1.0F) {
            poseStack.scale(scale, scale, scale);
        }
        super.preRender(
            poseStack, animatable, model, bufferSource, buffer, isReRender,
            partialTick, packedLight, packedOverlay, red, green, blue, alpha
        );
    }
}
