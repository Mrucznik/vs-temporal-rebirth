using HarmonyLib;
using Vintagestory.API.Common;

namespace TemporalRebirth.Patches;

/// <summary>
/// A zombie that looks like a drifter sees from a drifter's eyes: 1.3 blocks up standing (the game's drifter), lower when
/// it crawls. The game sets the eye height every frame from one value shared by all players, so the player's own height is
/// put back before the game's step and scaled after it; the scale itself eases, so crawling lowers the view smoothly.
/// </summary>
[HarmonyPatch(typeof(EntityPlayer), "updateEyeHeight")]
internal static class DrifterEyesPatch
{
    private const string ScaleKey = "temporalrebirth-eyescale";

    /// <summary>The drifter's eye height over a player's 1.7.</summary>
    private const double Standing = 1.3 / 1.7;

    /// <summary>Crawling, over the player's sneaking height (0.8 of standing): about 0.6 blocks up.</summary>
    private const double Crawling = 0.6 / (1.7 * 0.8);

    private static void Prefix(EntityPlayer __instance)
    {
        double scale = __instance.Attributes.GetDouble(ScaleKey, 1);
        if (scale != 1 && scale > 0)
        {
            __instance.LocalEyePos.Y /= scale;
        }
    }

    private static void Postfix(EntityPlayer __instance, float dt)
    {
        double scale = __instance.Attributes.GetDouble(ScaleKey, 1);
        double target = __instance.WatchedAttributes.GetString(ClientState.Form) != "Drifter" ? 1
            : __instance.Controls.Sneak || __instance.ServerControls.Sneak ? Crawling : Standing;
        if (scale == 1 && target == 1)
        {
            // Every frame for every player: an ordinary one needs nothing, not even a new attribute value.
            return;
        }

        scale += (target - scale) * Math.Min(1, 5 * dt);
        if (Math.Abs(scale - target) < 0.001)
        {
            scale = target;
        }

        __instance.Attributes.SetDouble(ScaleKey, scale);
        __instance.LocalEyePos.Y *= scale;
        // Crawling, the eyes go a little ahead too, past the arms; a player's front at yaw y is (sin y, cos y).
        double ahead = scale >= Standing ? 0 : Math.Clamp((Standing - scale) / (Standing - Crawling), 0, 1) * Ahead;
        if (ahead > 0)
        {
            float yaw = __instance.BodyYaw;
            __instance.LocalEyePos.X = Math.Sin(yaw) * ahead;
            __instance.LocalEyePos.Z = Math.Cos(yaw) * ahead;
        }
    }

    /// <summary>How far ahead of the body the eyes are while crawling, in blocks.</summary>
    private const double Ahead = 0.35;
}
