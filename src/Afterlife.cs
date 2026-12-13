using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Text.Json.Serialization;
using Vintagestory.API.MathTools;
using Vintagestory.API.Server;

namespace TemporalRebirth;

/// <summary>Where a player is between losing the last life and being back. Saved, so any moment survives a relog or restart.</summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
internal enum Phase
{
    /// <summary>The last death was counted; the player has not been turned into anything yet.</summary>
    Dying,

    /// <summary>Out of lives: ghost, zombie, banned...</summary>
    Serving,

    /// <summary>Time is up or someone helped; not yet alive at the destination.</summary>
    Returning,
}

[JsonConverter(typeof(JsonStringEnumConverter))]
internal enum ReturnReason { Time, Ritual, Admin, Released }

/// <summary>How and where a player comes back.</summary>
internal sealed class Return
{
    public ReturnReason Reason { get; set; }

    /// <summary>Who helped, for the message; null when a player came back alone (Ritual.Self).</summary>
    public string? Helper { get; set; }

    /// <summary>Came back alone at the marked place, not at a rift.</summary>
    public bool AtPlace { get; set; }

    /// <summary>Where a ritual brings them; null means wherever they are.</summary>
    public double[]? Destination { get; set; }

    /// <summary>To their spawn point instead, which is only known while they are online.</summary>
    public bool ToSpawn { get; set; }

    /// <summary>Lives to come back with, when an admin chose a number.</summary>
    public int? Lives { get; set; }

    [JsonIgnore]
    public Vec3d? DestinationVec => LostPlayer.Unpack(Destination);
}

/// <summary>A player who ran out of lives.</summary>
internal sealed class LostPlayer
{
    public string Name { get; set; } = "";
    public DateTime DiedAtUtc { get; set; }

    /// <summary>Null for ghosts from before 0.2.0.</summary>
    public double[]? DeathPos { get; set; }

    /// <summary>Entries written by 0.6.x have no phase; those players are ghosts already.</summary>
    public Phase Phase { get; set; } = Phase.Serving;

    /// <summary>The settings at the time of death, see <see cref="RebirthConfig.Snapshot"/>. Null for 0.6.x entries.</summary>
    public string? Settings { get; set; }

    /// <summary>Where they stay; the distance limit counts from here.</summary>
    public double[]? Start { get; set; }

    /// <summary>On the way to <see cref="Start"/>, not yet let loose there.</summary>
    public bool Travelling { get; set; }

    /// <summary>When a walking player was last let loose; dying again right after means the place is deadly.</summary>
    public DateTime? LandedAtUtc { get; set; }

    /// <summary>Moved to their spawn point, because where they died is no place to be.</summary>
    public bool AtSpawn { get; set; }

    /// <summary>Seconds spent online while out of lives; the wait when time does not run offline.</summary>
    public double OnlineSeconds { get; set; }

    /// <summary>How they come back, from <see cref="Phase.Returning"/> on.</summary>
    public Return? Return { get; set; }

    [JsonIgnore]
    public Vec3d? StartVec => Unpack(Start);

    [JsonIgnore]
    public Vec3d? DeathVec => Unpack(DeathPos);

    public static double[] Pack(Vec3d p) => [p.X, p.Y, p.Z];

    public static Vec3d? Unpack(double[]? p) => p is { Length: 3 } ? new Vec3d(p[0], p[1], p[2]) : null;
}

/// <summary>What the mod keeps in the savegame: players out of lives, marked places, ritual cooldowns.</summary>
internal class Afterlife(ICoreServerAPI api, RebirthConfig config)
{
    private const string PlayersKey = "temporalrebirth-ghosts";
    private const string PointsKey = "temporalrebirth-points";
    private const string RitualsKey = "temporalrebirth-rituals";

    private Dictionary<string, LostPlayer> players = new();
    private Dictionary<string, double[]> points = new();
    private Dictionary<string, DateTime> rituals = new();

    /// <summary>
    /// Keys whose saved value could not be read. They are never written in this session: an empty collection stored over
    /// them would lose every entry at the next save of the world, and an admin could not get them back.
    /// </summary>
    private readonly HashSet<string> unreadable = new();

    /// <summary>Nothing is written before the savegame was read: it would be empty collections over what is there.</summary>
    private bool loaded;

    /// <summary>When the online time of each player was last counted; not saved.</summary>
    private readonly Dictionary<string, DateTime> counted = new();

    private static readonly TimeSpan MaxGap = TimeSpan.FromSeconds(10);

    /// <summary>Rules put together for a player, with what they were put together from.</summary>
    private readonly ConditionalWeakTable<LostPlayer, BoundRules> bound = new();

    private sealed class BoundRules
    {
        public object? From;
        public string? Settings;
        public RebirthConfig? Rules;
    }

    public IReadOnlyDictionary<string, LostPlayer> Players => players;

    public IReadOnlyDictionary<string, double[]> Points => points;

    /// <summary>Whether the players out of lives could not be read: the mod then stays off until the save is fixed.</summary>
    public bool PlayersUnreadable => unreadable.Contains(PlayersKey);

    public void Load()
    {
        unreadable.Clear();
        counted.Clear();
        players = Read<LostPlayer>(PlayersKey);
        points = Read<double[]>(PointsKey);
        rituals = Read<DateTime>(RitualsKey);
        loaded = true;
        // Without the list nobody can be told apart from a player who never lost their lives: ghosts would be let off,
        // bans lifted, and new entries lost at the next restart. Lives work as if unlimited instead.
        LifeRules.SaveUnreadable = PlayersUnreadable;
        // A quick relog in 0.6.x could leave entries without a name, and older ones Name null.
        foreach (string uid in players.Where(p => string.IsNullOrEmpty(p.Value.Name)).Select(p => p.Key).ToList())
        {
            players[uid].Name = api.PlayerData.GetPlayerDataByUid(uid)?.LastKnownPlayername ?? uid;
        }
    }

    /// <summary>Entries of 0.6.x have no settings of their own; from now on they keep <paramref name="settings"/>.</summary>
    public void PinOldEntries(string settings)
    {
        foreach (LostPlayer lost in players.Values)
        {
            lost.Settings ??= settings;
        }

        Save();
    }

    public void Save()
    {
        if (!loaded)
        {
            return;
        }

        Store(PlayersKey, players);
        Store(PointsKey, points);
        Store(RitualsKey, rituals);
    }

    /// <summary>
    /// The settings this time out of lives is bound to; the rest as they are now. Asked every second and on every use of a
    /// block, so they are only put together again after a change.
    /// </summary>
    public RebirthConfig Rules(LostPlayer lost)
    {
        BoundRules b = bound.GetOrCreateValue(lost);
        if (b.Rules == null || !ReferenceEquals(b.From, config.Values) || b.Settings != lost.Settings)
        {
            (b.Rules, b.From, b.Settings) = (config.With(lost.Settings), config.Values, lost.Settings);
        }

        return b.Rules;
    }

    /// <summary>
    /// When it ends by itself, or null when it never does. When time does not run offline, the moment it would end if the
    /// player stayed online from now on.
    /// </summary>
    public DateTime? EndUtc(LostPlayer lost)
    {
        RebirthConfig rules = Rules(lost);
        if (rules.Duration.EndUtc(lost.DiedAtUtc) is not { } end)
        {
            return null;
        }

        return rules.TimeOffline || rules.Form == Form.Ban
            ? end
            : DateTime.UtcNow + (end - lost.DiedAtUtc) - TimeSpan.FromSeconds(lost.OnlineSeconds);
    }

    /// <summary>
    /// Adds the time since the last count for a player who is online now. A gap longer than <see cref="MaxGap"/> (a stalled
    /// server) counts as that much only. Counted every few seconds, when they leave and when the world is saved, so a
    /// short visit counts whole.
    /// </summary>
    public void CountOnline(string uid, LostPlayer lost)
    {
        DateTime now = DateTime.UtcNow;
        if (lost.Phase == Phase.Serving && counted.TryGetValue(uid, out DateTime last))
        {
            lost.OnlineSeconds += Math.Clamp((now - last).TotalSeconds, 0, MaxGap.TotalSeconds);
        }

        counted[uid] = now;
    }

    /// <summary>A login starts a new count from now: the time away is not online time.</summary>
    public void StartCount(string uid) => counted[uid] = DateTime.UtcNow;

    /// <summary>Counts the rest of a visit; until the next login nothing more is counted.</summary>
    public void StopCount(string uid)
    {
        if (players.TryGetValue(uid, out LostPlayer? lost))
        {
            CountOnline(uid, lost);
        }

        counted.Remove(uid);
    }

    public bool Contains(string uid) => players.ContainsKey(uid);

    public LostPlayer? Get(string uid) => players.GetValueOrDefault(uid);

    public KeyValuePair<string, LostPlayer>? FindByName(string name)
    {
        foreach (var pair in players)
        {
            if (pair.Value.Name.Equals(name, StringComparison.OrdinalIgnoreCase))
            {
                return pair;
            }
        }

        return null;
    }

    public void Add(string uid, string name, Vec3d deathPos, string settings)
    {
        players[uid] = new LostPlayer { Name = name, DiedAtUtc = DateTime.UtcNow, DeathPos = LostPlayer.Pack(deathPos), Phase = Phase.Dying, Settings = settings };
        Save();
    }

    public void Remove(string uid)
    {
        if (players.Remove(uid))
        {
            Save();
        }
    }

    public Vec3d? Point(string name) => LostPlayer.Unpack(points.GetValueOrDefault(name));

    /// <summary>The places marked for rites: where a ritual works, where one comes back alone, where a gear buys health back.</summary>
    internal static readonly string[] SitePoints = ["ritual", "self", "offer"];

    /// <summary>A rite's place; one not marked is the first of the others that is, so marking one is enough.</summary>
    public Vec3d? SitePoint(string name) => Point(name) ?? SitePoints.Select(Point).FirstOrDefault(p => p != null);

    public void SetPoint(string name, Vec3d? pos)
    {
        if (pos == null)
        {
            points.Remove(name);
        }
        else
        {
            points[name] = LostPlayer.Pack(pos);
        }

        Save();
    }

    public DateTime? LastRitual(string uid) => rituals.TryGetValue(uid, out DateTime at) ? at : null;

    public void RitualDone(string uid)
    {
        rituals[uid] = DateTime.UtcNow;
        Save();
    }

    /// <summary>
    /// What is saved under <paramref name="key"/>; empty in a new world. A value that cannot be read (broken JSON, a
    /// <c>null</c>, an entry that is <c>null</c>, a name of a later version of the mod) is left in the savegame as it is.
    /// </summary>
    private Dictionary<string, T> Read<T>(string key)
    {
        byte[]? data = api.WorldManager.SaveGame.GetData(key);
        if (data == null)
        {
            return new();
        }

        string problem;
        try
        {
            if (JsonSerializer.Deserialize<Dictionary<string, T>>(data) is { } read && read.Values.All(v => v != null))
            {
                return read;
            }

            problem = "null where entries were expected";
        }
        catch (Exception e) when (e is JsonException or NotSupportedException or ArgumentException)
        {
            problem = e.Message;
        }

        unreadable.Add(key);
        api.Logger.ModError(
            "Could not read {0} from the savegame ({1}). It is kept as it was and nothing is written over it until the server restarts. {2}"
            + " Put back a backup of the world made by the same or an earlier version of the mod, or a version of the mod that can read it.",
            key, problem, key == PlayersKey
                ? "Lives, ghosts, bans and rituals are OFF until then: who is out of lives is not known."
                : "Changes to it made now are lost at the restart.");
        return new();
    }

    private void Store<T>(string key, Dictionary<string, T> data)
    {
        if (!unreadable.Contains(key))
        {
            api.WorldManager.SaveGame.StoreData(key, JsonSerializer.SerializeToUtf8Bytes(data));
        }
    }
}
