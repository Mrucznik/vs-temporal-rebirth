using System.Runtime.CompilerServices;
using System.Reflection;
using HarmonyLib;
using Vintagestory.API.Common;
using Vintagestory.API.Common.Entities;
using Vintagestory.GameContent;

namespace TemporalRebirth.Patches;

/// <summary>
/// A zombie with <c>Drifter.Unstable</c>: its own client shows temporal stability at zero, with the game's glitches, fog and
/// sounds, while the server keeps it at full. So it loses no health to instability and creatures that come closer to
/// unstable players (drifters) do not, because the server decides both from its own value.
/// </summary>
[HarmonyPatch(typeof(EntityBehaviorTemporalStabilityAffected), nameof(EntityBehaviorTemporalStabilityAffected.OnGameTick))]
internal static class InstabilityPatch
{
    // The game eases its fog and glitches out over several seconds; a player just back from being a drifter would walk out
    // of the rift still in red fog, so they are put out at once.
    private static readonly string[] Effects = ["glitchEffectStrength", "fogEffectStrength", "rustPrecipColorStrength"];

    // Client: entities whose stability this patch holds at zero, to hand it back when that ends.
    private static readonly ConditionalWeakTable<Entity, object> Held = new();

    private static bool Prefix(EntityBehaviorTemporalStabilityAffected __instance)
    {
        Entity entity = __instance.entity;
        if (entity is not EntityPlayer)
        {
            return true;
        }

        if (entity.WatchedAttributes.GetString(ClientState.Unstable) == null)
        {
            if (entity.World.Side == EnumAppSide.Client && Held.Remove(entity))
            {
                // The server kept it whole the whole time (below); the value it sends again may come later than this.
                __instance.OwnStability = 1;
                foreach (string field in Effects)
                {
                    Traverse.Create(__instance).Field(field).SetValue(0.0);
                }
            }

            return true;
        }

        if (entity.World.Side == EnumAppSide.Server)
        {
            if (__instance.OwnStability < 1)
            {
                __instance.OwnStability = 1;
            }

            return false;
        }

        // Client: the server's 1 arrives once (it does not change after that), this holds it at zero for the effects.
        Held.AddOrUpdate(entity, Held);
        __instance.OwnStability = 0;
        return true;
    }
}

/// <summary>A zombie with <c>Drifter.DriftersIgnore</c> is no target for drifters: they neither seek, hit, throw at nor flee it.</summary>
[HarmonyPatch]
internal static class DrifterKinPatch
{
    private static readonly AccessTools.FieldRef<AiTaskBaseR, EntityAgent> EntityOfR = AccessTools.FieldRefAccess<AiTaskBaseR, EntityAgent>("entity");

    private static IEnumerable<MethodBase> TargetMethods()
    {
        yield return AccessTools.Method(typeof(AiTaskBaseTargetable), nameof(AiTaskBaseTargetable.IsTargetableEntity), [typeof(Entity), typeof(float)]);
        foreach (Type type in new[] { typeof(AiTaskBaseTargetableR), typeof(AiTaskMeleeAttackR), typeof(AiTaskShootAtEntityR) })
        {
            if (AccessTools.DeclaredMethod(type, "IsTargetableEntity", [typeof(Entity), typeof(float)]) is { } method)
            {
                yield return method;
            }
        }
    }

    private static void Postfix(object __instance, Entity? __0, ref bool __result)
    {
        if (!__result || __0 is not EntityPlayer target || target.WatchedAttributes.GetString(ClientState.Kin) == null)
        {
            return;
        }

        Entity? self = __instance switch
        {
            AiTaskBase task => task.entity,
            AiTaskBaseR task => EntityOfR(task),
            _ => null,
        };
        if (self?.Code?.Path.StartsWith("drifter", StringComparison.Ordinal) == true)
        {
            __result = false;
        }
    }
}
