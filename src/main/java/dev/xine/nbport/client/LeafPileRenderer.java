package dev.xine.nbport.client;

import dev.xine.nbport.NBPort;
import dev.xine.nbport.entity.LeafPileEntity;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.resources.ResourceLocation;

public final class LeafPileRenderer extends EntityRenderer<LeafPileEntity> {
    private static final ResourceLocation[] TEXTURES = {
        texture("fading_aspen_piled_leaves"),
        texture("fading_green_autumn_piled_leaves"),
        texture("fading_orange_autumn_piled_leaves"),
        texture("fading_red_autumn_piled_leaves"),
        texture("fading_yellow_wisteria_petals"),
        texture("fading_purple_wisteria_petals"),
        texture("fading_blue_wisteria_petals"),
        texture("fading_pink_wisteria_petals"),
        texture("fading_white_wisteria_petals")
    };

    public LeafPileRenderer(EntityRendererProvider.Context context) {
        super(context);
        this.shadowRadius = 0.0F;
    }

    @Override
    public void render(
        LeafPileEntity entity,
        float entityYaw,
        float partialTick,
        PoseStack poseStack,
        MultiBufferSource buffer,
        int packedLight
    ) {
        poseStack.pushPose();
        poseStack.translate(0.0D, 0.002D, 0.0D);
        poseStack.mulPose(Axis.YP.rotationDegrees(entity.getFacingIndex() * 90.0F));

        int growth = entity.getGrowth();
        int frame = entity.getFadeTicks() < 0
            ? 0
            : Math.min(127, (int) ((entity.getFadeTicks() + partialTick) * 127.0F / 40.0F));
        float uMin = growth <= 2 ? 0.0F : 0.5F;
        float uMax = uMin + 0.5F;
        float vOffset = frame / 128.0F;
        float vMin = vOffset + ((growth == 1 || growth == 4) ? 0.0F : 0.5F / 128.0F);
        float vMax = vMin + 0.5F / 128.0F;

        VertexConsumer consumer = buffer.getBuffer(RenderType.entityCutoutNoCull(this.getTextureLocation(entity)));
        PoseStack.Pose pose = poseStack.last();
        vertex(consumer, pose, -0.25F, 0.0F, -0.25F, uMax, vMax, packedLight);
        vertex(consumer, pose, -0.25F, 0.0F, 0.25F, uMax, vMin, packedLight);
        vertex(consumer, pose, 0.25F, 0.0F, 0.25F, uMin, vMin, packedLight);
        vertex(consumer, pose, 0.25F, 0.0F, -0.25F, uMin, vMax, packedLight);

        poseStack.popPose();
        super.render(entity, entityYaw, partialTick, poseStack, buffer, packedLight);
    }

    @Override
    public ResourceLocation getTextureLocation(LeafPileEntity entity) {
        int index = Math.max(0, Math.min(TEXTURES.length - 1, entity.getLeafType()));
        return TEXTURES[index];
    }

    private static ResourceLocation texture(String name) {
        return new ResourceLocation(NBPort.MOD_ID, "textures/sf/biomes/entity/" + name + ".png");
    }

    private static void vertex(
        VertexConsumer consumer,
        PoseStack.Pose pose,
        float x,
        float y,
        float z,
        float u,
        float v,
        int packedLight
    ) {
        consumer.vertex(pose.pose(), x, y, z)
            .color(255, 255, 255, 255)
            .uv(u, v)
            .overlayCoords(OverlayTexture.NO_OVERLAY)
            .uv2(packedLight)
            .normal(pose.normal(), 0.0F, 1.0F, 0.0F)
            .endVertex();
    }
}
