using HarmonyLib;
using Vintagestory.API.Client;
using Vintagestory.API.Common;
using Vintagestory.API.MathTools;
using Vintagestory.Client.NoObf;

namespace TemporalRebirth;

/// <summary>
/// Health given to rifts for good (<see cref="HealthBargain"/>) shows as the end of the health bar in purple, instead of a
/// bar cut into fewer pieces: the bar keeps the length of the full health, the part that cannot be healed is marked.
/// </summary>
[HarmonyPatch(typeof(HudStatbar), "UpdateHealth")]
internal static class LostHealthBarPatch
{
    /// <summary>The own health bar and how much of it is lost, for <see cref="LostHealthDrawPatch"/>.</summary>
    internal static GuiElementStatbar? Bar;
    internal static float LostShare;

    // The game updates the health bar every 20 ms: the field is looked up once, not by reflection on each call.
    private static readonly AccessTools.FieldRef<HudStatbar, GuiElementStatbar>? HealthBar =
        AccessTools.DeclaredField(typeof(HudStatbar), "healthbar") is { } field ? AccessTools.FieldRefAccess<HudStatbar, GuiElementStatbar>(field) : null;

    private static void Postfix(HudStatbar __instance, ICoreClientAPI ___capi)
    {
        if (HealthBar?.Invoke(__instance) is not GuiElementStatbar bar
            || ___capi.World.Player?.Entity?.WatchedAttributes is not { } attributes
            || attributes.GetTreeAttribute("health") is not { } health)
        {
            return;
        }

        Bar = bar;
        int lost = attributes.GetInt(ClientState.HealthLost);
        float max = health.GetFloat("maxhealth");
        if (lost <= 0 || max <= 0)
        {
            LostShare = 0;
            return;
        }

        bar.SetValues(health.GetFloat("currenthealth"), 0, max + lost);
        LostShare = lost / (max + lost);
    }
}

[HarmonyPatch(typeof(GuiElementStatbar), nameof(GuiElementStatbar.RenderInteractiveElements))]
internal static class LostHealthDrawPatch
{
    // RenderRectangle draws nothing in the GUI pass; the bar itself is textures, so is this: white, tinted purple,
    // a little see-through so the bar's pieces still show.
    private static readonly AssetLocation White = new("temporalrebirth", "textures/gui/white.png");
    private static readonly Vec4f Lost = new(0.45f, 0.14f, 0.55f, 0.9f);
    private static int texture;

    private static void Postfix(GuiElementStatbar __instance, ICoreClientAPI ___api)
    {
        if (!ReferenceEquals(__instance, LostHealthBarPatch.Bar) || LostHealthBarPatch.LostShare <= 0)
        {
            return;
        }

        if (texture == 0)
        {
            texture = ___api.Render.GetOrLoadTexture(White);
        }

        ElementBounds b = __instance.Bounds;
        double pad = GuiElement.scaled(2);
        double inner = b.OuterWidth - (2 * pad);
        double width = inner * LostHealthBarPatch.LostShare;
        ___api.Render.RenderTexture(texture, b.renderX + pad + inner - width, b.renderY + pad, width, b.OuterHeight - (2 * pad), 50f, Lost);
    }
}
