using HarmonyLib;
using TemporalRebirth.Patches;
using Vintagestory.API.Client;
using Vintagestory.API.Common;
using Vintagestory.API.Config;
using Vintagestory.API.Server;

namespace TemporalRebirth;

public sealed class TemporalRebirthModSystem : ModSystem
{
    private const string HarmonyId = "temporalrebirth";
    private const string ConfigFileName = "temporalrebirth.json";
    private const string SinglePlayerPreset = "DontStarve";

    // Harmony patches are static; these are all they can reach. One process runs both sides in singleplayer.
    internal static ServerParts? Server { get; private set; }
    internal static LeashGuard? ClientLeash { get; private set; }
    internal static RitualClient? ClientRitual { get; private set; }

    private Harmony? harmony;
    private ICoreServerAPI? sapi;
    private ICoreClientAPI? capi;
    private Zones? zones;
    private TimerHud? timer;
    private readonly List<IRenderer> renderers = new();
    private long returnTickId;
    private long limitTickId;

    public override void StartClientSide(ICoreClientAPI api)
    {
        harmony = new Harmony(HarmonyId + ".client");
        // Cosmetic only: without it the death screen shows vanilla's life count.
        TryPatch(api, typeof(DeathDialogPatch));
        capi = api;
        var guard = new LeashGuard(api);
        ClientLeash = guard;
        guard.Start();
        // Without it only the server holds players, with jerks.
        TryPatch(api, typeof(LeashStepPatch));
        new ZombieLook(api).Start();
        new BoundHands(api).Start();
        DrifterSwing.RegisterClient(api);
        // Without it a zombie's screen shows its real temporal stability.
        TryPatchOnce(api, typeof(InstabilityPatch));
        // Without it a drifter sees from a player's height.
        TryPatchOnce(api, typeof(DrifterEyesPatch));
        // Without them health lost to rifts makes the bar's pieces fewer instead of marking them.
        TryPatch(api, typeof(LostHealthBarPatch));
        TryPatch(api, typeof(LostHealthDrawPatch));
        var ghosts = new Ghosts(api);
        ghosts.Start();
        new WispLook(api, ghosts).Start();
        new ZonePrediction(api).Start();
        timer = new TimerHud(api);
        ClientRitual = new RitualClient(api, ghosts);
        // Without these a ritual looks like vanilla's "set spawn point" and the hint says "use on ground".
        foreach (Type patch in new[] { typeof(GearClientStartPatch), typeof(GearClientStepPatch), typeof(GearClientStopPatch), typeof(GearClientCancelPatch), typeof(GearClientHelpPatch), typeof(GearClientInfoPatch) })
        {
            TryPatch(api, patch);
        }

        // After the assets: shaders are among them. By then every mod has started, so its patches are in place too.
        Harmony clientPatches = harmony;
        api.Event.BlockTexturesLoaded += () =>
        {
            PatchNeighbours.Warn(api, clientPatches);
            renderers.Add(new LeashLook(api, guard));
            renderers.Add(new EchoLook(api, ghosts));
            renderers.Add(new WispOrb(api, ghosts));
        };
    }

    public override void StartServerSide(ICoreServerAPI api)
    {
        sapi = api;
        // A single-player world (also one opened to LAN or the internet) has nobody to wait for: there the mod starts from
        // DontStarve, where a ghost can come back alone at a rift. Only what the file does not say; a written file wins.
        ConfigPreset? start = api.Server.IsDedicated ? null : ConfigSchema.FindPreset(SinglePlayerPreset);
        var file = new ConfigFile(Path.Combine(GamePaths.ModConfig, ConfigFileName), text => api.Logger.ModError("{0}", text), start);
        bool fresh = !File.Exists(file.FilePath);
        RebirthConfig config = file.Load();
        if (fresh && start is not null)
        {
            api.Logger.ModNotification("Single-player world: {0} written with the {1} preset", ConfigFileName, start.Id);
        }

        WarnAboutMissing(api, config);

        var afterlife = new Afterlife(api, config);
        var messages = new Messages(api, config);
        var control = new PlayerControl(api);
        zones = new Zones(api, afterlife);
        var places = new Places(api, afterlife, zones);
        var leash = new Leash(api, zones, messages);
        var bans = new Bans(api, config, afterlife, messages);
        var returns = new Returns(api, afterlife, control, places, leash, messages);
        var rebirth = new Rebirth(api, config, afterlife, control, places, leash, bans, returns, messages);
        var bargain = new HealthBargain(api, config, afterlife, returns, messages);
        var rituals = new Rituals(api, config, afterlife, returns, messages, bargain);
        var limits = new FormLimits(api, afterlife);
        var throws = new DrifterStones(api, afterlife);
        Server = new ServerParts(config, afterlife, rebirth, bans, rituals, messages, limits, throws);

        api.Event.SaveGameLoaded += afterlife.Load;
        api.Event.SaveGameLoaded += () => afterlife.PinOldEntries(config.Snapshot());
        api.Event.SaveGameLoaded += () => LifeRules.CurrentEpoch = Epochs.Advance(api);
        api.Event.GameWorldSave += rebirth.OnWorldSave;
        api.Event.PlayerDisconnect += rebirth.OnPlayerDisconnect;
        api.Event.PlayerNowPlaying += rebirth.OnPlayerNowPlaying;
        api.Event.PlayerDeath += rebirth.OnPlayerDeath;
        api.Event.PlayerRespawn += rebirth.OnPlayerRespawn;
        returnTickId = api.Event.RegisterGameTickListener(_ => rebirth.CheckReturns(), 5_000);
        limitTickId = api.Event.RegisterGameTickListener(_ => rebirth.EnforceLimits(), 1_000);

        Rights.Register(api);
        zones.Register();
        limits.Register();
        new Commands(api, config, file, afterlife, returns, rituals, zones).Register();
        rituals.Register(api.Network.RegisterChannel(RitualNet.Channel)
            .RegisterMessageType<RitualHintPacket>()
            .RegisterMessageType<ChooserOpenPacket>()
            .RegisterMessageType<ChooserClosePacket>()
            .RegisterMessageType<ChooserPickPacket>()
            .RegisterMessageType<FacePacket>()
            .RegisterMessageType<HandHoldPacket>());
        bargain.Start();
        throws.Register();
        DrifterSwing.RegisterServer(api);

        harmony = new Harmony(HarmonyId + ".server");
        // Without the respawn patch, extra lives would be shown but vanilla would still refuse the respawn.
        if (!TryPatch(api, typeof(RespawnPatch)))
        {
            LifeRules.Disabled = true;
            api.Logger.ModError("Lives, ghosts and rituals are DISABLED until the mod is updated for this game version.");
        }

        TryPatch(api, typeof(TemporalGearPatch));
        // Without them a ritual still happens, but only in worlds where gears may set the spawn point, and unseen by others.
        TryPatch(api, typeof(GearHoldStartPatch));
        TryPatch(api, typeof(GearHoldStepPatch));
        TryPatch(api, typeof(GearHoldCancelPatch));
        TryPatch(api, typeof(PickUpLimitPatch));
        TryPatch(api, typeof(ProtectionPatch));
        // Without these a zombie loses health to instability, draws drifters, and drifters attack it.
        TryPatchOnce(api, typeof(InstabilityPatch));
        TryPatchOnce(api, typeof(DrifterEyesPatch));
        TryPatch(api, typeof(DrifterKinPatch));
        if (!TryPatch(api, typeof(JoinPatch)))
        {
            api.Logger.ModError("Bans do not work until the mod is updated for this game version: players are disconnected but can rejoin.");
        }
        DownedCompat.WarnIfUntested(api);
        // Other mods patch in their own Start methods, so look once all of them have run.
        Harmony serverPatches = harmony;
        api.Event.SaveGameLoaded += () => PatchNeighbours.Warn(api, serverPatches);
    }

    /// <summary>
    /// Patches one class, logging instead of crashing when a game update renamed the target.
    /// Each patch is independent so one broken target does not take the others down.
    /// </summary>
    private static readonly HashSet<Type> PatchedOnce = new();
    private readonly List<Type> ownOnce = new();

    /// <summary>For a patch both sides need: in singleplayer both run in one process and must not patch twice.</summary>
    private bool TryPatchOnce(ICoreAPI api, Type patchClass)
    {
        lock (PatchedOnce)
        {
            if (!PatchedOnce.Add(patchClass))
            {
                return true;
            }

            ownOnce.Add(patchClass);
            return TryPatch(api, patchClass);
        }
    }

    private bool TryPatch(ICoreAPI api, Type patchClass)
    {
        try
        {
            harmony!.CreateClassProcessor(patchClass).Patch();
            return true;
        }
        catch (Exception e)
        {
            api.Logger.ModError("Could not apply {0} (game version {1}): {2}", patchClass.Name, GameVersion.ShortGameVersion, e.Message);
            return false;
        }
    }

    /// <summary>Settings that need something this server does not have.</summary>
    private static void WarnAboutMissing(ICoreServerAPI api, RebirthConfig config)
    {
        if (config.LivesCount != LivesCount.Deaths && !DownedCompat.IsInstalled(api))
        {
            api.Logger.ModWarning("Lives.Count {0} needs the Downed mod; deaths take lives.", config.LivesCount);
        }
    }

    public override void Dispose()
    {
        if (sapi != null && Server is { } server)
        {
            // The game disposes mods before its save on shutdown, so GameWorldSave never reaches us then: what changed since
            // the last save (online time, a landing) goes into the savegame here.
            try
            {
                server.Rebirth.OnWorldSave();
            }
            catch (Exception e)
            {
                sapi.Logger.ModError("Could not save on shutdown: {0}", e);
            }

            sapi.Event.SaveGameLoaded -= server.Afterlife.Load;
            sapi.Event.GameWorldSave -= server.Rebirth.OnWorldSave;
            sapi.Event.PlayerDisconnect -= server.Rebirth.OnPlayerDisconnect;
            sapi.Event.PlayerNowPlaying -= server.Rebirth.OnPlayerNowPlaying;
            sapi.Event.PlayerDeath -= server.Rebirth.OnPlayerDeath;
            sapi.Event.PlayerRespawn -= server.Rebirth.OnPlayerRespawn;
            zones?.Unregister();
            sapi.Event.UnregisterGameTickListener(returnTickId);
            sapi.Event.UnregisterGameTickListener(limitTickId);
            Server = null;
        }

        if (capi != null)
        {
            ClientLeash = null;
            ClientRitual?.Dispose();
            ClientRitual = null;
            renderers.ForEach(r => r.Dispose());
            renderers.Clear();
            timer?.Dispose();
        }

        harmony?.UnpatchAll(harmony.Id);
        lock (PatchedOnce)
        {
            PatchedOnce.ExceptWith(ownOnce);
        }
        harmony = null;
        sapi = null;
        capi = null;
    }
}

/// <summary>The parts of the server side that Harmony patches need.</summary>
internal sealed record ServerParts(RebirthConfig Config, Afterlife Afterlife, Rebirth Rebirth, Bans Bans, Rituals Rituals, Messages Messages, FormLimits Limits, DrifterStones Throws);
