using HarmonyLib;
using Vintagestory.API.Client;
using Vintagestory.API.MathTools;
using Vintagestory.Client.NoObf;

namespace TemporalRebirth;

/// <summary>
/// Health given to rifts for good (<see cref="RiftBargain"/>) shows as the end of the health bar in dark rust, instead of a
/// bar cut into fewer pieces: the bar keeps the length of the full health, the part that cannot be healed is marked.
/// </summary>
[HarmonyPatch(typeof(HudStatbar), "UpdateHealth")]
internal static class LostHealthBarPatch
{
    /// <summary>The own health bar and how much of it is lost, for <see cref="LostHealthDrawPatch"/>.</summary>
    internal static GuiElementStatbar? Bar;
    internal static float LostShare;

    private static void Postfix(HudStatbar __instance, ICoreClientAPI ___capi)
    {
        if (Traverse.Create(__instance).Field("healthbar").GetValue() is not GuiElementStatbar bar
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
    private static readonly int Rust = ColorUtil.ToRgba(210, 90, 34, 22);

    private static void Postfix(GuiElementStatbar __instance, ICoreClientAPI ___api)
    {
        if (!ReferenceEquals(__instance, LostHealthBarPatch.Bar) || LostHealthBarPatch.LostShare <= 0 || __instance.HideWhenFull)
        {
            return;
        }

        ElementBounds b = __instance.Bounds;
        double width = b.InnerWidth * LostHealthBarPatch.LostShare;
        ___api.Render.RenderRectangle((float)(b.renderX + b.InnerWidth - width), (float)b.renderY, 50, (float)width, (float)b.InnerHeight, Rust);
    }
}
