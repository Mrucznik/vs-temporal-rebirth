using HarmonyLib;
using Vintagestory.API.Common;
using Vintagestory.API.Common.Entities;
using Vintagestory.API.MathTools;
using Vintagestory.API.Server;
using Vintagestory.GameContent;

namespace TemporalRebirth;

/// <summary>
/// Keeps a walking player out of lives (zombie or exile) from what their form forbids: held items, building, blocks such as
/// containers or doors, creatures, picking up, hitting. Dropping items is always allowed.
/// </summary>
internal class FormLimits(ICoreServerAPI api, Afterlife afterlife)
{
    private readonly Dictionary<string, long> lastBlow = new();

    public void Register()
    {
        api.Event.CanUseBlock += (player, _) => !Of(player.PlayerUID).Blocks;
        api.Event.CanPlaceOrBreakBlock += CanPlaceOrBreak;
        api.Event.HandInteract += OnHandInteract;
        api.Event.OnPlayerInteractEntity += OnInteractEntity;
    }

    /// <summary>What this player is kept from now; nothing for the living.</summary>
    public Limits Of(string uid) =>
        afterlife.Get(uid) is { Phase: Phase.Serving } lost ? afterlife.Rules(lost).Limits : Limits.None;

    private bool CanPlaceOrBreak(IServerPlayer player, BlockSelection selection, out string? claimant)
    {
        claimant = null;
        return !Of(player.PlayerUID).Build;
    }

    private void OnInteractEntity(Entity entity, IPlayer player, ItemSlot? slot, Vec3d hit, int mode, ref EnumHandling handling)
    {
        Limits limits = Of(player.PlayerUID);
        // The zombie's own stones count as an empty hand (DrifterStones).
        bool holds = slot?.Empty == false && !DrifterStones.IsOurs(slot.Itemstack);
        bool forbidden = (mode == (int)EnumInteractMode.Attack ? limits.Hit : limits.Creatures) || (holds && limits.Items);
        // A zombie's blows land at the pace of its swing (BoundHands.SwingMs), whatever the client sends.
        if (!forbidden && mode == (int)EnumInteractMode.Attack && afterlife.Get(player.PlayerUID) is { Phase: Phase.Serving } lost
            && afterlife.Rules(lost).Form == Form.Drifter)
        {
            long now = api.World.ElapsedMilliseconds;
            forbidden = now - lastBlow.GetValueOrDefault(player.PlayerUID, long.MinValue / 2) < BoundHands.SwingMs - 100;
            if (!forbidden)
            {
                lastBlow[player.PlayerUID] = now;
                if (player.Entity.WatchedAttributes.GetString(ClientState.Form) == "Drifter" && player is IServerPlayer swinger)
                {
                    DrifterSwing.Tell(api, swinger);
                }
            }
        }

        if (forbidden)
        {
            handling = EnumHandling.PreventSubsequent;
        }
    }

    private void OnHandInteract(IServerPlayer player, EnumHandInteractNw interaction, float seconds, ref EnumHandling handling)
    {
        Limits limits = Of(player.PlayerUID);
        bool heldItem = interaction is EnumHandInteractNw.StartHeldItemUse or EnumHandInteractNw.StepHeldItemUse
            or EnumHandInteractNw.StopHeldItemUse or EnumHandInteractNw.CancelHeldItemUse;
        bool stones = DrifterStones.IsOurs(player.InventoryManager.ActiveHotbarSlot?.Itemstack);
        if (heldItem ? limits.Items && !stones : limits.Blocks)
        {
            handling = EnumHandling.PreventSubsequent;
        }
    }
}

[HarmonyPatch(typeof(EntityBehaviorCollectEntities), nameof(EntityBehaviorCollectEntities.OnFoundCollectible))]
internal static class PickUpLimitPatch
{
    private static bool Prefix(EntityBehaviorCollectEntities __instance, ref bool __result)
    {
        if (__instance.entity is not EntityPlayer player || TemporalRebirthModSystem.Server?.Limits.Of(player.PlayerUID).PickUp != true)
        {
            return true;
        }

        __result = false;
        return false;
    }
}
