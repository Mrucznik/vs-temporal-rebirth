using HarmonyLib;
using Vintagestory.API.Client;
using Vintagestory.API.Common;
using Vintagestory.API.Config;
using Vintagestory.API.MathTools;
using Vintagestory.Client.NoObf;
using Vintagestory.GameContent;

namespace TemporalRebirth;

/// <summary>
/// Client side of rituals: what the server says a gear would do here (for the hint and to refuse a hold that cannot
/// work), the look and sound of a hold that is a ritual, and the chooser. The server decides everything again.
/// </summary>
internal class RitualClient
{
    private const long RefreshMs = 250;
    private const float ShakePerStep = 0.02f;

    private readonly ICoreClientAPI api;
    private readonly IClientNetworkChannel channel;
    private readonly RitualProgressHud progress;
    private readonly RitualHandHud handHint;
    private readonly Ghosts ghosts;

    // A hold without a gear (Ritual.NeedsGear off): when it began, and whether the button must be let go first.
    private long handSince = -1;
    private bool handSpent;

    // A ghost hanging in a rift sees how far it is from coming back.
    private bool selfShown;
    private RitualHintPacket? hint;
    private long hintAtMs;
    private (RitualState, bool, int, bool)? shownKey;
    private RitualChooser? chooser;

    // The hold in progress, when it is a ritual; in the air when aimed at a ghost with no block under the crosshair.
    private Vec3d? holdAt;
    private bool holdInAir;
    private ILoadedSound? sound;
    private long lastMoteMs;

    public RitualClient(ICoreClientAPI api, Ghosts ghosts)
    {
        this.api = api;
        this.ghosts = ghosts;
        progress = new RitualProgressHud(api);
        handHint = new RitualHandHud(api);
        channel = api.Network.RegisterChannel(RitualNet.Channel)
            .RegisterMessageType<RitualHintPacket>()
            .RegisterMessageType<ChooserOpenPacket>()
            .RegisterMessageType<ChooserClosePacket>()
            .RegisterMessageType<ChooserPickPacket>()
            .RegisterMessageType<FacePacket>()
            .RegisterMessageType<HandHoldPacket>()
            .SetMessageHandler<RitualHintPacket>(OnHint)
            .SetMessageHandler<FacePacket>(OnFace)
            .SetMessageHandler<ChooserOpenPacket>(OnOpen)
            .SetMessageHandler<ChooserClosePacket>(_ => chooser?.Dismiss());
        api.Event.RegisterGameTickListener(_ => Refresh(), (int)RefreshMs);
        api.Event.RegisterGameTickListener(_ => HandTick(), 30);
        api.Event.LeaveWorld += () =>
        {
            EndHold();
            hint = null;
        };
    }

    public bool Holding => holdAt != null;

    /// <summary>The hold is aimed at a ghost in the air; vanilla would end it at once for want of a block.</summary>
    public bool HoldingInAir => holdAt != null && holdInAir;

    /// <summary>Brought back by a ritual: turn to whoever did it, body and camera.</summary>
    private void OnFace(FacePacket? packet)
    {
        if (packet == null || api.World.Player?.Entity is not { } self)
        {
            return;
        }

        float yaw = RitualAim.YawTowards(self.Pos.XYZ, new Vec3d(packet.X, packet.Y, packet.Z));
        api.Input.MouseYaw = yaw;
        self.Pos.Yaw = yaw;
        self.BodyYaw = yaw;
    }

    /// <summary>The ghost the own player looks at, as the server will work it out; ranges are the server's to check.</summary>
    private Vec3d? AimedRift(Vec3d? blockHit = null) => api.World.Player?.Entity is { } self ? RitualAim.AimedRift(self, 64, blockHit) : null;

    private Vec3d? AimedGhost()
    {
        if (api.World.Player?.Entity is not { } self)
        {
            return null;
        }

        List<Vec3d> points = ghosts.Visible.Where(g => g.Player.Entity != null && g.Player.Entity != self).Select(g => RitualAim.PointOf(g.Player.Entity)).ToList();
        int i = RitualAim.Pick(RitualAim.Eyes(self), RitualAim.Look(self), points, 64);
        return i < 0 ? null : points[i];
    }

    private static bool IsGear(ItemSlot? slot) => slot?.Itemstack?.Collectible is ItemTemporalGear;

    /// <summary>An empty message (nobody waiting, away from any site) arrives as null, which means the same.</summary>
    private void OnHint(RitualHintPacket? packet)
    {
        hint = packet;
        hintAtMs = api.World.ElapsedMilliseconds;
    }

    /// <summary>
    /// The game shows the held item's help only for a moment after switching to it. When what the gear would do changes
    /// while it is in hand (walking up to a rift), show it again, so the change can be seen.
    /// </summary>
    private void Refresh()
    {
        var key = hint is { } h ? (h.State, h.AtSite, h.Count, h.LookAtGhost) : ((RitualState, bool, int, bool)?)null;
        if (key == shownKey)
        {
            return;
        }

        shownKey = key;
        if (!IsGear(api.World.Player?.InventoryManager?.ActiveHotbarSlot) || !ClientSettings.ShowBlockInteractionHelp)
        {
            return;
        }

        try
        {
            if (api.Gui.LoadedGuis.OfType<HudHotbar>().FirstOrDefault() is { } hotbar)
            {
                Traverse.Create(hotbar).Field("prevIndex").SetValue(-1);
                Traverse.Create(hotbar).Method("RecomposeActiveSlotHoverText", api.World.Player!.InventoryManager.ActiveHotbarSlotNumber).GetValue();
            }
        }
        catch (Exception e)
        {
            // Only the moment the hint shows up depends on this; the hint itself is the patched help.
            api.Logger.ModVerboseDebug("Could not show the gear's help again: {0}", e.Message);
        }
    }

    // ---------- the hint ----------

    /// <summary>The gear's held help with the ritual's line in place of "use on ground". Unchanged with nobody waiting.</summary>
    public WorldInteraction[] Help(WorldInteraction[] vanilla)
    {
        if (hint is not { } h || h.State == RitualState.None)
        {
            return vanilla;
        }

        string vanillaText = Lang.Get("heldhelp-useonground");
        string text = h.State == RitualState.Offer ? Lang.Get((OfferPlace)h.OfferAt switch
            {
                OfferPlace.Anywhere => "temporalrebirth:heldhelp-offer-choose",
                OfferPlace.FixedPlace => "temporalrebirth:heldhelp-offer-place",
                _ => "temporalrebirth:heldhelp-offer",
            }, h.Health)
            : h.State == RitualState.Ready ? Lang.Get(h.LookAtGhost ? "temporalrebirth:heldhelp-ritual-aim" : "temporalrebirth:heldhelp-ritual", h.Count)
                + (h.GearCost > 0 ? Lang.Get("temporalrebirth:heldhelp-ritual-cost", h.GearCost) : "")
            : h.AtSite ? Lang.Get("temporalrebirth:heldhelp-noritual", Reason(h))
            : Lang.Get("temporalrebirth:heldhelp-useonground-why", vanillaText, Reason(h));

        // The text goes in as the lang code: the game shows a code it does not know as it is.
        var line = new WorldInteraction { ActionLangCode = text, MouseButton = EnumMouseButton.Right };
        int i = Array.FindIndex(vanilla, w => w.ActionLangCode == "heldhelp-useonground");
        WorldInteraction[] result = (WorldInteraction[])vanilla.Clone();
        if (i >= 0)
        {
            result[i] = line;
            return result;
        }

        return [line, .. vanilla];
    }

    private string Reason(RitualHintPacket h) => h.State switch
    {
        RitualState.NobodyRevivable => Lang.Get("temporalrebirth:ritual-why-nobody"),
        RitualState.Cooldown => Lang.Get("temporalrebirth:ritual-why-cooldown", TimerHud.Format(Math.Max(0, h.SecondsLeft - ((api.World.ElapsedMilliseconds - hintAtMs) / 1000)))),
        RitualState.TooFarRift => Lang.Get("temporalrebirth:ritual-why-rift"),
        RitualState.TooFarPlace => Lang.Get("temporalrebirth:ritual-why-place"),
        RitualState.TooFarPlayer => Lang.Get("temporalrebirth:ritual-why-player"),
        RitualState.CannotCast => Lang.Get("temporalrebirth:ritual-why-cannot"),
        _ => Lang.Get("temporalrebirth:ritual-why-nobody"),
    };

    // ---------- the hold ----------

    /// <returns>false to skip vanilla's start: the hold is a ritual, or nothing.</returns>
    public bool OnHoldStart(BlockSelection? blockSel, bool firstEvent, ref EnumHandHandling handling)
    {
        if (blockSel == null)
        {
            // Into the air: only a ritual aimed at a ghost, or a gear offered to the rift looked at, begins there.
            if (hint is { State: RitualState.Ready, LookAtGhost: true } && AimedGhost() is { } ghost)
            {
                handling = EnumHandHandling.PreventDefault;
                BeginHold(ghost, true);
                return false;
            }

            if (hint is { State: RitualState.Offer, OfferAt: (int)OfferPlace.Rift } && AimedRift() is { } inAir)
            {
                handling = EnumHandHandling.PreventDefault;
                BeginHold(inAir, true);
                return false;
            }

            return true;
        }

        if (hint is not { } h || h.State == RitualState.None
            || api.World.BlockAccessor.GetBlock(blockSel.Position) is BlockStaticTranslocator)
        {
            return true;
        }

        if (h.State == RitualState.Offer && h.OfferAt != (int)OfferPlace.Rift)
        {
            handling = EnumHandHandling.PreventDefault;
            BeginHold(blockSel.Position.ToVec3d().Add(blockSel.HitPosition), false);
            return false;
        }

        if (h.State == RitualState.Offer)
        {
            // Only looking at the rift: the ground near it would otherwise take the gear (or set the spawn point).
            if (AimedRift(blockSel.Position.ToVec3d().Add(blockSel.HitPosition)) is { } rift)
            {
                handling = EnumHandHandling.PreventDefault;
                BeginHold(rift, false);
            }
            else if (firstEvent)
            {
                api.TriggerIngameError(this, "temporalrebirth-lookatrift", Lang.Get("temporalrebirth:offer-lookatrift"));
            }

            return false;
        }

        if (h.State == RitualState.Ready)
        {
            handling = EnumHandHandling.PreventDefault;
            BeginHold((h.LookAtGhost ? AimedGhost() : null) ?? blockSel.Position.ToVec3d().Add(blockSel.HitPosition), false);
            return false;
        }

        if (!h.AtSite)
        {
            return true;
        }

        // Here the gear would neither bring anyone back nor set the spawn point: the hold should not even begin.
        if (firstEvent)
        {
            api.TriggerIngameError(this, "temporalrebirth-noritual", Lang.Get("temporalrebirth:ritual-blocked", Reason(h)));
        }

        return false;
    }

    private void BeginHold(Vec3d at, bool inAir)
    {
        EndHold();
        holdAt = at;
        holdInAir = inAir;
        sound = api.World.LoadSound(new SoundParams
        {
            Location = new AssetLocation("sounds/effect/translocate-active.ogg"),
            ShouldLoop = true,
            Position = holdAt.ToVec3f(),
            DisposeOnFinish = false,
            Volume = 0.5f,
            Pitch = 0.6f,
        });
        sound?.Start();
        progress.Show();
    }

    /// <summary>Every frame of the hold: the gear spins faster, the sound rises, motes are pulled into the spot.</summary>
    public void StepHold(ItemTemporalGear? gear, float secondsUsed)
    {
        if (holdAt == null)
        {
            return;
        }

        float done = Math.Clamp(secondsUsed / RitualLook.HoldSeconds, 0, 1);
        float spin = GameMath.Mod(api.World.ElapsedMilliseconds / (50f - (secondsUsed * 20f)), 360f);
        if (gear != null)
        {
            gear.FpHandTransform.Rotation.Y = spin;
            gear.TpHandTransform.Rotation.Y = spin;
        }

        sound?.SetPitch(0.6f + (done * 0.9f));
        sound?.SetVolume(0.5f + (done * 0.5f));
        api.World.AddCameraShake(ShakePerStep * done);
        progress.Set(done);

        long now = api.World.ElapsedMilliseconds;
        if (now - lastMoteMs >= 30)
        {
            lastMoteMs = now;
            for (int i = 0; i < 1 + (int)(done * 3); i++)
            {
                api.World.SpawnParticles(RitualLook.Mote(api.World.Rand, holdAt, done));
            }
        }
    }

    public void EndHold()
    {
        holdAt = null;
        sound?.Stop();
        sound?.Dispose();
        sound = null;
        progress.Hide();
    }

    // ---------- without a gear ----------

    /// <summary>
    /// The bare hand where rituals need no gear (Ritual.NeedsGear off): the game has no item to hold, so the button is
    /// watched here. The server is told when the hold begins, is let go and is complete, and decides again.
    /// </summary>
    private void HandTick()
    {
        EntityPlayer? self = api.World.Player?.Entity;
        bool gearInHand = IsGear(api.World.Player?.InventoryManager?.ActiveHotbarSlot);
        bool can = self is { Alive: true } && hint is { ByHand: true } && !gearInHand && api.Input.MouseGrabbed;
        bool down = api.Input.InWorldMouseButton.Right;
        ShowSelfRift(self);

        if (handSince >= 0)
        {
            float seconds = (api.World.ElapsedMilliseconds - handSince) / 1000f;
            if (!can || !down)
            {
                Send(1);
                handSince = -1;
                EndHold();
            }
            else if (seconds >= RitualLook.HoldSeconds)
            {
                Send(2);
                handSince = -1;
                handSpent = true;
                EndHold();
            }
            else
            {
                StepHold(null, seconds);
            }
        }
        else if (can && down && !handSpent && !Holding)
        {
            BeginHold(AimedGhost() ?? AimedRift() ?? RitualAim.Eyes(self!).Add(RitualAim.Look(self!).Mul(2)), false);
            handSince = api.World.ElapsedMilliseconds;
            Send(0);
        }

        if (!down)
        {
            handSpent = false;
        }

        handHint.Show(can && handSince < 0 ? Lang.Get(hint!.Health > 0 ? "temporalrebirth:hand-hint" : "temporalrebirth:hand-hint-free", hint.Health) : null);
    }

    private void Send(int step)
    {
        if (channel.Connected)
        {
            channel.SendPacket(new HandHoldPacket { Step = step });
        }
    }

    /// <summary>A ghost hanging in a rift sees the bar fill until it comes back.</summary>
    private ILoadedSound? selfSound;

    private void ShowSelfRift(EntityPlayer? self)
    {
        int? percent = self?.WatchedAttributes.TryGetInt(ClientState.SelfRift);
        if (percent is { } p)
        {
            if (!selfShown)
            {
                progress.Show();
                selfShown = true;
                // The same rising sound as a ritual's hold: every bar that fills sounds alike.
                selfSound = api.World.LoadSound(new SoundParams
                {
                    Location = new AssetLocation("sounds/effect/translocate-active.ogg"),
                    ShouldLoop = true,
                    RelativePosition = true,
                    DisposeOnFinish = false,
                    Volume = 0.5f,
                    Pitch = 0.6f,
                });
                selfSound?.Start();
            }

            progress.Set(p / 100f);
        }
        else if (selfShown)
        {
            selfShown = false;
            selfSound?.Stop();
            selfSound?.Dispose();
            selfSound = null;
            if (!Holding)
            {
                progress.Hide();
            }
        }
    }

    // ---------- the chooser ----------

    private void OnOpen(ChooserOpenPacket? packet)
    {
        chooser?.Dismiss();
        if (packet == null || (packet.Entries.Count == 0 && packet.OfferHealth <= 0))
        {
            return;
        }

        chooser = new RitualChooser(api, packet, pick =>
        {
            if (channel.Connected)
            {
                channel.SendPacket(pick);
            }
        });
        chooser.TryOpen();
    }

    public void Dispose()
    {
        EndHold();
        chooser?.Dismiss();
        progress.Dispose();
        handHint.Dispose();
    }
}
