using Vintagestory.API.Common;

namespace TemporalRebirth;

/// <summary>
/// What the server tells clients about a player out of lives, as watched attributes of that player: everyone near sees
/// them, they are saved with the player, and all of them go when the player comes back.
/// </summary>
internal static class ClientState
{
    /// <summary>
    /// How the player looks: a <see cref="Form"/>, except that a zombie is "Drifter" or "Zombie" (tinted) and one that looks
    /// like anyone else is "Player".
    /// </summary>
    internal const string Form = "temporalrebirthForm";

    /// <summary>How other players see a ghost, a <see cref="GhostVisible"/>. Missing when they do not.</summary>
    internal const string GhostLook = "temporalrebirthGhostLook";

    internal const string TimerSeconds = "temporalrebirthSecondsLeft";

    /// <summary>The admin's own text; without it players see the mod's in their language.</summary>
    internal const string TimerText = "temporalrebirthTimerText";

    /// <summary>What limits movement, see <see cref="LeashShape"/>. Missing when nothing does.</summary>
    internal const string Leash = "temporalrebirthLeash";

    /// <summary>The group whose land claims are the zone, and what a walking player may do there.</summary>
    internal const string ZoneGroup = "temporalrebirthZoneGroup";
    internal const string ZoneAccess = "temporalrebirthZoneAccess";

    /// <summary>Where rituals work on this server (a <see cref="RitualPlace"/>), for the gear's description. Every player has it.</summary>
    internal const string RitualWhere = "temporalrebirthRitualWhere";

    /// <summary>What the player really is, a <see cref="Form"/> (<see cref="Form"/> above is how they look), for the timer.</summary>
    internal const string Kind = "temporalrebirthKind";

    /// <summary>Set ("1") for a player out of lives who may not use items: their own client keeps them from swinging them.</summary>
    internal const string NoItems = "temporalrebirthNoItems";

    /// <summary>Set ("1") for a player out of lives who may not hit: their own client keeps them from swinging at creatures.</summary>
    internal const string NoHit = "temporalrebirthNoHit";

    /// <summary>Set by builds before 1.0 for the empty-hand throw; no longer set, only cleared (see <see cref="DrifterStones"/>).</summary>
    internal const string Throw = "temporalrebirthThrow";

    /// <summary>Set ("1") for a zombie whose temporal stability is shown at zero and does nothing (see <see cref="Instability"/>).</summary>
    internal const string Unstable = "temporalrebirthUnstable";

    /// <summary>Set ("1") for a zombie hostile drifters take for one of their own (see <see cref="DrifterKin"/>).</summary>
    internal const string Kin = "temporalrebirthKin";

    /// <summary>How far (0-100) a ghost hanging in a rift is from coming back alone.</summary>
    internal const string SelfRift = "temporalrebirthSelfRift";

    /// <summary>Maximum health given to rifts; stays after coming back, so it is not among the ones cleared.</summary>
    internal const string HealthLost = "temporalrebirthHealthLost";

    private static readonly string[] All = [Form, Kind, NoItems, NoHit, Throw, Unstable, Kin, SelfRift, GhostLook, TimerSeconds, TimerText, Leash, ZoneGroup, ZoneAccess];

    /// <summary>Null removes it. Unchanged values are not sent again.</summary>
    internal static void Set(EntityPlayer entity, string key, string? value)
    {
        if (value == null)
        {
            Remove(entity, key);
        }
        else if (entity.WatchedAttributes.GetString(key) != value)
        {
            entity.WatchedAttributes.SetString(key, value);
        }
    }

    internal static void Set(EntityPlayer entity, string key, int? value)
    {
        if (value == null)
        {
            Remove(entity, key);
        }
        else if (entity.WatchedAttributes.TryGetInt(key) != value)
        {
            entity.WatchedAttributes.SetInt(key, value.Value);
        }
    }

    internal static void Clear(EntityPlayer entity)
    {
        // Its client held temporal stability at zero while the server kept it unchanged; send the real value again.
        if (entity.WatchedAttributes.HasAttribute(Unstable))
        {
            entity.WatchedAttributes.MarkPathDirty("temporalStability");
        }

        foreach (string key in All)
        {
            Remove(entity, key);
        }
    }

    private static void Remove(EntityPlayer entity, string key)
    {
        if (entity.WatchedAttributes.HasAttribute(key))
        {
            entity.WatchedAttributes.RemoveAttribute(key);
            entity.WatchedAttributes.MarkPathDirty(key);
        }
    }
}
