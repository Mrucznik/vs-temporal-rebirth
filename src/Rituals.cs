using TemporalRebirth.Patches;
using Vintagestory.API.Common;
using Vintagestory.API.Config;
using Vintagestory.API.MathTools;
using Vintagestory.API.Server;
using Vintagestory.GameContent;

namespace TemporalRebirth;

/// <summary>A normal, living player offers a temporal gear to bring back someone who is out of lives.</summary>
internal class Rituals(ICoreServerAPI api, RebirthConfig config, Afterlife afterlife, Returns returns, Messages messages, HealthBargain bargain)
{
    /// <summary>Caster uid -> when a hold without a gear began (Ritual.NeedsGear off).</summary>
    private readonly Dictionary<string, long> handHolds = new();

    /// <summary>
    /// Caster uid -> who was chosen with /rebirth target: the uid and that time out of lives, so a choice does not outlive
    /// it. Not persisted; a restart clears choices.
    /// </summary>
    private readonly Dictionary<string, (string Uid, LostPlayer Lost)> targets = new();

    /// <summary>Caster uid -> the chooser that caster has open. The gear is only taken when a choice comes back.</summary>
    private readonly Dictionary<string, Pending> pending = new();

    /// <summary>Caster uid -> the last hint sent and when, so an unchanged one is not sent again.</summary>
    private readonly Dictionary<string, (RitualHintPacket Hint, long SentMs)> hints = new();

    /// <summary>
    /// Caster uid -> a hold that is a ritual: where it is aimed, when particles were last sent for it, and whether it is
    /// aimed at a ghost in the air (no block under the crosshair, which vanilla would not hold).
    /// </summary>
    private readonly Dictionary<string, (Vec3d At, long LastMs, bool InAir)> holds = new();

    private const string CooldownSinceKey = "temporalrebirth-cooldownsince";

    /// <summary>The cooldown setting as last seen, and since when (UTC) it has been on; rituals before that do not count.</summary>
    private double seenCooldownHours = -1;
    private DateTime cooldownSinceUtc = DateTime.MinValue;

    private IServerNetworkChannel? channel;

    private sealed record Candidate(string Uid, LostPlayer Lost, IServerPlayer? Player);

    /// <summary>
    /// What was offered: the same time out of lives, not just the same player, must still be waiting. ByHand: opened by a
    /// hold without a gear. OfferHealth: the gear can also be given for this much health (Ritual.Offer Anywhere).
    /// </summary>
    private sealed record Pending(BlockPos Pos, Vec3d From, long UntilMs, List<(string Uid, LostPlayer Lost)> Offered, bool AllowBind, bool ByHand = false, int OfferHealth = 0);

    /// <summary>Hints only matter to whoever holds a gear; a second is quick enough for walking up to a rift.</summary>
    private const int HintIntervalMs = 1000;
    private const int ParticleIntervalMs = 150;

    public void Register(IServerNetworkChannel net)
    {
        channel = net;
        net.SetMessageHandler<ChooserPickPacket>(OnPick);
        net.SetMessageHandler<HandHoldPacket>(OnHandHold);
        api.Event.RegisterGameTickListener(_ => StepHandHolds(), ParticleIntervalMs);
        api.Event.RegisterGameTickListener(_ => SendHints(), HintIntervalMs);
        api.Event.RegisterGameTickListener(_ => CheckPending(), 500);
        // Switching to a gear shows its hint at once, not up to a second later with whatever it said last time.
        api.Event.AfterActiveSlotChanged += (player, _) => SendHint(player);
        api.Event.PlayerDisconnect += player =>
        {
            pending.Remove(player.PlayerUID);
            hints.Remove(player.PlayerUID);
            holds.Remove(player.PlayerUID);
            handHolds.Remove(player.PlayerUID);
        };
    }

    public void Choose(IServerPlayer caster, string uid, LostPlayer lost) => targets[caster.PlayerUID] = (uid, lost);

    public static bool CanPerform(IServerPlayer player, Afterlife afterlife) =>
        player.Entity.Alive
        && !afterlife.Contains(player.PlayerUID)
        && player.WorldData.CurrentGameMode is EnumGameMode.Survival or EnumGameMode.Creative
        && !DownedCompat.IsDowned(player.Entity);

    /// <summary>Whether a gear held here is a ritual rather than the vanilla "set spawn point".</summary>
    public bool IsRitualSite(IServerPlayer caster) => IsSite(caster, Candidates(caster)) || Hint(caster).State == RitualState.Offer;

    private bool IsSite(IServerPlayer caster, List<Candidate> candidates)
    {
        Vec3d pos = caster.Entity.Pos.XYZ;
        return config.RitualWhere switch
        {
            RitualPlace.Rift => Rifts.IsNearActiveRift(api.World, pos, config.RitualRange),
            RitualPlace.FixedPlace => afterlife.SitePoint("ritual") is { } point && point.DistanceTo(pos) <= config.RitualRange,
            RitualPlace.NearPlayer => Near(caster, candidates).Count > 0,
            // The gear opens the chooser, which can still bind the caster here. With nobody to choose it works as usual.
            RitualPlace.Anywhere => candidates.Any(c => CooldownEnd(c) == null),
            _ => false,
        };
    }

    // ---------- the hint ----------

    /// <summary>What holding a gear (or, where rituals need none, the bare hand) would do for this caster now, for the client.</summary>
    public RitualHintPacket Hint(IServerPlayer caster)
    {
        RitualHintPacket hint = GearHint(caster);
        if (LifeRules.UnlimitedLives(api.World) || !CanPerform(caster, afterlife))
        {
            return hint;
        }

        if (hint.State != RitualState.Ready && bargain.OfferNow(caster) is > 0 and int back)
        {
            return new RitualHintPacket { State = RitualState.Offer, AtSite = true, Health = back, OfferAt = (int)config.RitualOffer };
        }

        if (HandCandidates(caster).Count > 0)
        {
            hint.ByHand = true;
            hint.Health = config.RitualHealthCost;
        }

        if (hint.State == RitualState.Ready && config.RitualGearPaysHealth)
        {
            hint.GearCost = config.RitualHealthCost;
        }

        return hint;
    }

    private RitualHintPacket GearHint(IServerPlayer caster)
    {
        if (LifeRules.UnlimitedLives(api.World))
        {
            return new RitualHintPacket { State = RitualState.None };
        }

        if (afterlife.Contains(caster.PlayerUID))
        {
            // Out of lives a gear does nothing anywhere: it would be a way out.
            return new RitualHintPacket { State = RitualState.CannotCast, AtSite = true };
        }

        List<Candidate> candidates = Candidates(caster);
        bool site = IsSite(caster, candidates);
        bool waiting = afterlife.Players.Any(p => p.Key != caster.PlayerUID && p.Value.Phase != Phase.Returning);
        if (config.RitualWhere == RitualPlace.Disabled || !waiting)
        {
            return new RitualHintPacket { State = RitualState.None, AtSite = site };
        }

        if (!CanPerform(caster, afterlife))
        {
            return new RitualHintPacket { State = RitualState.CannotCast, AtSite = site };
        }

        if (candidates.Count == 0)
        {
            return new RitualHintPacket { State = RitualState.NobodyRevivable, AtSite = site };
        }

        if (!site && config.RitualWhere != RitualPlace.Anywhere)
        {
            RitualState far = config.RitualWhere switch
            {
                RitualPlace.Rift => RitualState.TooFarRift,
                RitualPlace.FixedPlace => RitualState.TooFarPlace,
                _ => RitualState.TooFarPlayer,
            };
            return new RitualHintPacket { State = far };
        }

        List<Candidate> pool = Pool(caster, candidates);
        int ready = pool.Count(c => CooldownEnd(c) == null);
        if (ready > 0)
        {
            return new RitualHintPacket { State = RitualState.Ready, AtSite = true, Count = ready, LookAtGhost = config.RitualWhere == RitualPlace.NearPlayer };
        }

        DateTime first = pool.Select(c => CooldownEnd(c)!.Value).Min();
        return new RitualHintPacket { State = RitualState.Cooldown, AtSite = site, SecondsLeft = (int)Math.Ceiling((first - DateTime.UtcNow).TotalSeconds) };
    }

    private void SendHints()
    {
        // With unlimited lives there is nobody to bring back, so the gear says nothing about it.
        string? where = LifeRules.UnlimitedLives(api.World) || config.RitualWhere == RitualPlace.Disabled ? null : config.RitualWhere.ToString();
        foreach (IServerPlayer player in api.World.AllOnlinePlayers.Cast<IServerPlayer>())
        {
            if (player.Entity != null)
            {
                ClientState.Set(player.Entity, ClientState.RitualWhere, where);
            }

            SendHint(player);
        }
    }

    private void SendHint(IServerPlayer player)
    {
        // Only whoever holds a gear sees a hint, or stands where a revival without a gear is possible (the empty hand's line
        // and hold depend on it); working it out for everyone would be wasted.
        if (channel == null || player.ConnectionState != EnumClientState.Playing || player.Entity == null)
        {
            return;
        }

        bool asked = player.InventoryManager.ActiveHotbarSlot?.Itemstack?.Collectible is ItemTemporalGear
            || HandCandidates(player).Count > 0;
        bool stale = hints.TryGetValue(player.PlayerUID, out var sent) && sent.Hint.ByHand;
        if (!asked && !stale)
        {
            return;
        }

        // Away from the site again: the empty hand's line must go, so the last word is "nothing by hand".
        RitualHintPacket hint = asked ? Hint(player) : new RitualHintPacket { State = sent.Hint.State, AtSite = sent.Hint.AtSite };
        long now = api.World.ElapsedMilliseconds;
        // The client counts a cooldown down itself; only a jump (another ritual, a changed setting) is sent.
        if (hints.TryGetValue(player.PlayerUID, out var last) && hint.SameAs(last.Hint)
            && Math.Abs(last.Hint.SecondsLeft - ((now - last.SentMs) / 1000) - hint.SecondsLeft) <= 2)
        {
            return;
        }

        hints[player.PlayerUID] = (hint, now);
        channel.SendPacket(hint, player);
    }

    // ---------- the hold ----------

    /// <summary>
    /// The hold has begun; true when it is a ritual that can happen, so vanilla's start is skipped. Without a block it
    /// can only be aimed at a ghost.
    /// </summary>
    public bool BeginHold(IServerPlayer caster, BlockSelection? blockSel)
    {
        holds.Remove(caster.PlayerUID);
        RitualState state = Hint(caster).State;
        // A gear is offered to a rift looking at the rift itself, in the air or with a block behind it; elsewhere on a block.
        if (state == RitualState.Offer)
        {
            if (config.RitualOffer != OfferPlace.Rift)
            {
                if (blockSel == null)
                {
                    return false;
                }

                holds[caster.PlayerUID] = (blockSel.Position.ToVec3d().Add(blockSel.HitPosition), 0, false);
                return true;
            }

            if (RitualAim.AimedRift(caster.Entity, config.RitualRange, blockSel?.Position.ToVec3d().Add(blockSel.HitPosition)) is not { } rift)
            {
                return false;
            }

            holds[caster.PlayerUID] = (rift, 0, blockSel == null);
            return true;
        }

        if (state != RitualState.Ready)
        {
            return false;
        }

        // The motes gather on the ghost looked at, else where the gear touches the ground.
        Vec3d? onGhost = Aimed(caster, Ready(caster)) is { Player: { } ghost } ? RitualAim.PointOf(ghost.Entity) : null;
        if (blockSel != null)
        {
            holds[caster.PlayerUID] = (onGhost ?? blockSel.Position.ToVec3d().Add(blockSel.HitPosition), 0, false);
            return true;
        }

        if (onGhost == null)
        {
            return false;
        }

        holds[caster.PlayerUID] = (onGhost, 0, true);
        return true;
    }

    /// <summary>Whether the caster holds a gear at a ghost in the air, which vanilla would stop at once.</summary>
    public bool IsAirHold(IServerPlayer caster) => holds.TryGetValue(caster.PlayerUID, out var hold) && hold.InAir;

    /// <summary>Lets players near the caster see the ritual too. The caster draws their own, every frame.</summary>
    public void StepHold(IServerPlayer caster, float secondsUsed)
    {
        if (!holds.TryGetValue(caster.PlayerUID, out var hold))
        {
            return;
        }

        long now = api.World.ElapsedMilliseconds;
        if (now - hold.LastMs < ParticleIntervalMs)
        {
            return;
        }

        holds[caster.PlayerUID] = (hold.At, now, hold.InAir);
        float progress = Math.Clamp(secondsUsed / RitualLook.HoldSeconds, 0, 1);
        for (int i = 0; i < 2; i++)
        {
            api.World.SpawnParticles(RitualLook.Mote(api.World.Rand, hold.At, progress), caster);
        }
    }

    public void EndHold(IServerPlayer caster) => holds.Remove(caster.PlayerUID);

    /// <summary>
    /// The gear was held long enough at a ritual site. Brings someone back at once when it is clear whom, otherwise opens
    /// the chooser. The gear is taken only together with a revival.
    /// </summary>
    public void Complete(IServerPlayer caster, ItemSlot slot, BlockPos? ritualPos)
    {
        EndHold(caster);
        pending.Remove(caster.PlayerUID);
        if (Hint(caster) is { State: RitualState.Offer, Health: var back })
        {
            switch (config.RitualOffer)
            {
                // Anywhere the gear may as well bind the caster here, or bring someone back: the chooser decides.
                case OfferPlace.Anywhere:
                    OpenChooser(caster, [], ritualPos ?? caster.Entity.Pos.AsBlockPos, offerHealth: back);
                    break;
                // Only to the rift looked at (the client starts no hold otherwise; this keeps the server to it too).
                // The block under the crosshair was checked when the hold began (BeginHold); the look must still be on the rift.
                case OfferPlace.Rift when RitualAim.AimedRift(caster.Entity, config.RitualRange) == null:
                    break;
                default:
                    bargain.Offer(caster, slot);
                    break;
            }

            return;
        }

        List<Candidate> pool = Pool(caster, Candidates(caster));
        if (pool.Count == 0)
        {
            messages.Tell(caster, "RitualNobody");
            return;
        }

        List<Candidate> ready = pool.Where(c => CooldownEnd(c) == null).ToList();
        if (ready.Count == 0)
        {
            Candidate first = pool.MinBy(c => CooldownEnd(c)!.Value)!;
            messages.Tell(caster, "RitualCooldown", ("player", first.Lost.Name), ("time", Messages.Time(CooldownEnd(first)!.Value)));
            return;
        }

        // A choice made with /rebirth target, else the ghost looked at. Several and none of them meant: the chooser.
        Candidate? target = Chosen(caster, ready) ?? Aimed(caster, ready);

        // Anywhere a gear may also bind the caster to the place or buy health back, so even one candidate needs the chooser,
        // unless neither is possible.
        int offer = config.RitualOffer == OfferPlace.Anywhere ? bargain.OfferNow(caster) : 0;
        if (target == null && ready.Count == 1 && !CanBind() && offer == 0)
        {
            target = ready[0];
        }

        if (target != null)
        {
            if (PerformWithGear(caster, target, ritualPos ?? (target.Player?.Entity ?? caster.Entity).Pos.AsBlockPos))
            {
                slot.TakeOut(1);
                slot.MarkDirty();
            }

            return;
        }

        OpenChooser(caster, ready, ritualPos ?? caster.Entity.Pos.AsBlockPos, offerHealth: offer);
    }

    // ---------- the chooser ----------

    private void OpenChooser(IServerPlayer caster, List<Candidate> ready, BlockPos ritualPos, bool byHand = false, int offerHealth = 0)
    {
        Vec3d from = caster.Entity.Pos.XYZ;
        bool allowBind = !byHand && (CanBind() || offerHealth > 0) && api.World.Config.GetAsInt("temporalGearRespawnUses", -1) != 0;
        pending[caster.PlayerUID] = new Pending(ritualPos.Copy(), from, api.World.ElapsedMilliseconds + (RitualNet.ChooserSeconds * 1000L),
            ready.Select(c => (c.Uid, c.Lost)).ToList(), allowBind, byHand, offerHealth);

        var packet = new ChooserOpenPacket { AllowBind = allowBind, OfferHealth = offerHealth, X = from.X, Y = from.Y, Z = from.Z };
        foreach (Candidate c in ready)
        {
            DateTime? end = afterlife.EndUtc(c.Lost);
            packet.Entries.Add(new ChooserEntry
            {
                Uid = c.Uid,
                Name = c.Lost.Name,
                Form = (int)afterlife.Rules(c.Lost).Form,
                SecondsLeft = end is { } at ? Math.Max(0, (int)Math.Ceiling((at - DateTime.UtcNow).TotalSeconds)) : -1,
                Online = api.World.PlayerByUid(c.Uid) is IServerPlayer { ConnectionState: EnumClientState.Playing },
            });
        }

        channel?.SendPacket(packet, caster);
        api.Logger.ModNotification("{0} chooses whom to revive: {1}{2}", caster.PlayerName, string.Join(", ", ready.Select(c => c.Lost.Name)), offerHealth > 0 ? " (or health back)" : "");
    }

    /// <summary>Whether the chooser also offers what the gear does without a ritual: setting the spawn point here.</summary>
    private bool CanBind() =>
        config.RitualWhere == RitualPlace.Anywhere && api.World.Config.GetAsInt("temporalGearRespawnUses", -1) != 0;

    private void OnPick(IServerPlayer caster, ChooserPickPacket? pick)
    {
        // An empty message arrives as null.
        if (pick == null || pick.Cancel)
        {
            Cancel(caster);
        }
        else
        {
            Pick(caster, pick.Bind || pick.Offer ? null : pick.Uid, pick.Offer);
        }
    }

    /// <summary>The chooser was closed without a choice; the gear stays.</summary>
    public void Cancel(IServerPlayer caster) => pending.Remove(caster.PlayerUID);

    /// <summary>
    /// A choice from the chooser: whom to bring back, or null to bind the caster to the place instead (or, with offer, to
    /// give the gear for health). Everything is checked again, since time passed and the packet comes from the client.
    /// One choice per chooser: the session is gone before anything else happens, so a second packet finds nothing.
    /// </summary>
    /// <returns>Whether the gear was used.</returns>
    public bool Pick(IServerPlayer caster, string? uid, bool offer)
    {
        if (!pending.Remove(caster.PlayerUID, out Pending? session))
        {
            return false;
        }

        if (Broken(caster, session) is { } why)
        {
            messages.TellText(caster, why);
            return false;
        }

        if (session.ByHand)
        {
            return uid != null && PickByHand(caster, session, uid);
        }

        if (FindGear(caster) is not { } slot)
        {
            messages.TellText(caster, "ritual-nogear");
            return false;
        }

        if (offer)
        {
            return session.OfferHealth > 0 && config.RitualOffer == OfferPlace.Anywhere && bargain.Offer(caster, slot);
        }

        if (uid == null)
        {
            return session.AllowBind && TemporalGearPatch.BindHere(caster, slot, session.Pos);
        }

        var offered = session.Offered.FirstOrDefault(o => o.Uid == uid);
        if (offered.Uid == null)
        {
            return false;
        }

        List<Candidate> candidates = Candidates(caster);
        Candidate? target = Pool(caster, candidates).FirstOrDefault(c => c.Uid == uid && c.Lost == offered.Lost && CooldownEnd(c) == null);
        if (target == null)
        {
            messages.TellText(caster, "ritual-gone", offered.Lost.Name);
            return false;
        }

        if (!IsSite(caster, candidates))
        {
            messages.TellText(caster, "ritual-nothere");
            return false;
        }

        if (!PerformWithGear(caster, target, session.Pos))
        {
            return false;
        }

        slot.TakeOut(1);
        slot.MarkDirty();
        return true;
    }

    private bool PickByHand(IServerPlayer caster, Pending session, string uid)
    {
        var offered = session.Offered.FirstOrDefault(o => o.Uid == uid);
        Candidate? target = HandCandidates(caster).FirstOrDefault(c => c.Uid == uid && c.Lost == offered.Lost);
        if (offered.Uid == null || target == null)
        {
            messages.TellText(caster, "ritual-gone", offered.Lost?.Name ?? uid);
            return false;
        }

        return PerformPaying(caster, target, session.Pos);
    }

    // ---------- without a gear ----------

    /// <summary>
    /// Whom a living player can bring back here without a gear (Ritual.NeedsGear off): those a gear would reach, not in a
    /// cooldown, and able to pay. Paying needs the player in the world, so banned ones only when it is free.
    /// </summary>
    private List<Candidate> HandCandidates(IServerPlayer caster)
    {
        if (!config.RitualByHand || caster.Entity == null)
        {
            return [];
        }

        List<Candidate> candidates = Candidates(caster);
        if (!IsSite(caster, candidates))
        {
            return [];
        }

        return Pool(caster, candidates)
            .Where(c => CooldownEnd(c) == null && (c.Player?.Entity is { } e ? bargain.CanPay(e) : !bargain.Costs))
            .ToList();
    }

    private void OnHandHold(IServerPlayer caster, HandHoldPacket? packet)
    {
        string uid = caster.PlayerUID;
        switch (packet?.Step ?? 0)
        {
            case 0:
                List<Candidate> here = HandCandidates(caster);
                if (here.Count == 0 || !CanPerform(caster, afterlife))
                {
                    return;
                }

                handHolds[uid] = api.World.ElapsedMilliseconds;
                Candidate first = Aimed(caster, here) ?? here[0];
                holds[uid] = (first.Player?.Entity is { } ghost ? RitualAim.PointOf(ghost) : caster.Entity.Pos.XYZ.Add(0, 1, 0), 0, false);
                return;
            case 1:
                handHolds.Remove(uid);
                holds.Remove(uid);
                return;
            default:
                bool held = handHolds.Remove(uid, out long since) && api.World.ElapsedMilliseconds - since >= (RitualLook.HoldSeconds * 1000) - 400;
                holds.Remove(uid);
                if (held)
                {
                    CompleteByHand(caster);
                }

                return;
        }
    }

    /// <summary>Others nearby see the motes of a hold without a gear too; there is no item step to send them from.</summary>
    private void StepHandHolds()
    {
        foreach (var (uid, since) in handHolds.ToList())
        {
            if (api.World.PlayerByUid(uid) is IServerPlayer caster)
            {
                StepHold(caster, (api.World.ElapsedMilliseconds - since) / 1000f);
            }
        }
    }

    private void CompleteByHand(IServerPlayer caster)
    {
        List<Candidate> here = HandCandidates(caster);
        if (here.Count == 0 || !CanPerform(caster, afterlife))
        {
            messages.TellText(caster, "ritual-cannot");
            return;
        }

        BlockPos at = (config.RitualWhere == RitualPlace.Rift ? Rifts.NearestActive(api.World, caster.Entity.Pos.XYZ, config.RitualRange)?.AsBlockPos : null)
            ?? caster.Entity.Pos.AsBlockPos;
        Candidate? target = Chosen(caster, here) ?? Aimed(caster, here) ?? (here.Count == 1 ? here[0] : null);
        if (target == null)
        {
            OpenChooser(caster, here, at, byHand: true);
            return;
        }

        PerformPaying(caster, target, at);
    }

    /// <summary>A revival that costs the revived player health (when it costs anything); refused when they cannot pay.</summary>
    private bool PerformPaying(IServerPlayer caster, Candidate target, BlockPos at)
    {
        if (target.Player?.Entity is { } entity ? !bargain.CanPay(entity) : bargain.Costs)
        {
            messages.TellText(caster, "ritual-gone", target.Lost.Name);
            return false;
        }

        if (!Perform(caster, target, at))
        {
            return false;
        }

        if (target.Player != null)
        {
            bargain.Charge(target.Player);
        }

        return true;
    }

    /// <summary>
    /// A revival with a gear: free, unless Ritual.GearPaysHealth makes it cost health too. Who cannot pay (or is not in the
    /// world to pay) still comes back, free: a gear must never be refused for want of health.
    /// </summary>
    private bool PerformWithGear(IServerPlayer caster, Candidate target, BlockPos at)
    {
        bool pays = config.RitualGearPaysHealth && target.Player?.Entity is { } entity && bargain.Costs && bargain.CanPay(entity);
        if (!Perform(caster, target, at))
        {
            return false;
        }

        if (pays)
        {
            bargain.Charge(target.Player!);
        }

        return true;
    }

    /// <summary>Closes choosers of casters who walked off, died or waited too long, and tells them.</summary>
    private void CheckPending()
    {
        foreach (var (uid, session) in pending.ToList())
        {
            if (api.World.PlayerByUid(uid) is not IServerPlayer caster || caster.ConnectionState != EnumClientState.Playing)
            {
                pending.Remove(uid);
            }
            else if (Broken(caster, session) is { } why)
            {
                pending.Remove(uid);
                channel?.SendPacket(new ChooserClosePacket { Unused = true }, caster);
                messages.TellText(caster, why);
            }
        }
    }

    /// <summary>Why a chooser no longer counts, as a lang key, or null while it does.</summary>
    private string? Broken(IServerPlayer caster, Pending session)
    {
        if (api.World.ElapsedMilliseconds > session.UntilMs)
        {
            return "ritual-expired";
        }

        if (caster.Entity == null || !CanPerform(caster, afterlife))
        {
            return "ritual-cannot";
        }

        return caster.Entity.Pos.XYZ.DistanceTo(session.From) > RitualNet.ChooserMoveLimit ? "ritual-moved" : null;
    }

    /// <summary>Names offered by the chooser this caster has open, none without one. For tests.</summary>
    public string[] Offered(string casterUid) =>
        pending.TryGetValue(casterUid, out Pending? session) ? session.Offered.Select(o => o.Lost.Name).ToArray() : [];

    /// <summary>The gear still in hand, else any other in the hotbar or the backpack: the active slot may change meanwhile.</summary>
    private static ItemSlot? FindGear(IServerPlayer caster)
    {
        ItemSlot? active = caster.InventoryManager.ActiveHotbarSlot;
        if (active?.Itemstack?.Collectible is ItemTemporalGear)
        {
            return active;
        }

        foreach (string name in new[] { GlobalConstants.hotBarInvClassName, GlobalConstants.backpackInvClassName })
        {
            if (caster.InventoryManager.GetOwnInventory(name) is { } inventory)
            {
                foreach (ItemSlot slot in inventory)
                {
                    if (slot.Itemstack?.Collectible is ItemTemporalGear)
                    {
                        return slot;
                    }
                }
            }
        }

        return null;
    }

    // ---------- the revival ----------

    /// <summary>Returns false when nobody was brought back; the caller keeps the gear in that case.</summary>
    private bool Perform(IServerPlayer caster, Candidate target, BlockPos ritualPos)
    {
        if (CooldownEnd(target) is { } end)
        {
            messages.Tell(caster, "RitualCooldown", ("player", target.Lost.Name), ("time", Messages.Time(end)));
            return false;
        }

        targets.Remove(caster.PlayerUID);
        afterlife.RitualDone(target.Uid);
        returns.ByRitual(target.Uid, target.Lost, caster, BesideCaster(caster, ritualPos), config.RitualReviveAt);

        messages.Tell(caster, "RitualDone", ("player", target.Lost.Name));
        messages.TellEveryone("AnnounceRitual", ("caster", caster.PlayerName), ("player", target.Lost.Name));
        var center = new Vec3d(ritualPos.X + 0.5, ritualPos.Y + 1, ritualPos.Z + 0.5);
        // The hold's sound rises to this: a break in time, then the low bell, so the end is heard as an end.
        api.World.PlaySoundAt(new AssetLocation("sounds/effect/translocate-breakdimension.ogg"), center.X, center.Y, center.Z, null, false, 48f);
        api.World.PlaySoundAt(new AssetLocation("sounds/effect/deepbell.ogg"), center.X, center.Y, center.Z, null, false, 48f, 0.6f);
        api.World.SpawnParticles(RitualLook.Burst(center));
        api.Logger.ModAudit("{0} revived {1} with a ritual near {2}", caster.PlayerName, target.Lost.Name, ritualPos);
        return true;
    }

    private DateTime? CooldownEnd(Candidate c)
    {
        TrackCooldown();
        // Rituals from before the cooldown was switched on do not count: switching it on must not punish whoever just
        // brought someone back.
        if (config.RitualCooldownHours <= 0 || afterlife.LastRitual(c.Uid) is not { } last || last < cooldownSinceUtc)
        {
            return null;
        }

        DateTime end = last.AddHours(config.RitualCooldownHours);
        return DateTime.UtcNow < end ? end : null;
    }

    /// <summary>Notices the cooldown being switched on (by a command, an import or the file) and remembers since when.</summary>
    private void TrackCooldown()
    {
        double hours = config.RitualCooldownHours;
        if (seenCooldownHours < 0)
        {
            long stored = api.WorldManager.SaveGame.GetData(CooldownSinceKey, 0L);
            cooldownSinceUtc = stored > 0 ? new DateTime(stored, DateTimeKind.Utc) : DateTime.MinValue;
        }
        else if (seenCooldownHours <= 0 && hours > 0)
        {
            cooldownSinceUtc = DateTime.UtcNow;
            api.WorldManager.SaveGame.StoreData(CooldownSinceKey, cooldownSinceUtc.Ticks);
        }

        seenCooldownHours = hours;
    }

    // ---------- after the revival ----------

    /// <summary>Turns a player brought back by a ritual to the one who did it, if they are still around.</summary>
    public void Face(IServerPlayer revived, string? casterName)
    {
        if (channel == null || casterName == null
            || api.World.AllOnlinePlayers.FirstOrDefault(p => p.PlayerName == casterName) is not { Entity: { } caster }
            || caster.Pos.DistanceTo(revived.Entity.Pos) > 32)
        {
            return;
        }

        Vec3d eyes = RitualAim.Eyes(caster);
        // The body too, and what is sent to others: without it they see the revived standing as before until it moves.
        EntityPlayer body = revived.Entity;
        // Pos is the server's position too (ServerPos is only another name for it since 1.22.0).
        body.Pos.Yaw = body.BodyYaw = RitualAim.YawTowards(body.Pos.XYZ, eyes);
        body.Pos.HeadYaw = 0;
        channel.SendPacket(new FacePacket { X = eyes.X, Y = eyes.Y, Z = eyes.Z }, revived);
    }

    private const double ReviveAside = 2;

    /// <summary>
    /// Where a player revived "at the caster" stands up: two blocks from the caster towards the block the gear was used on,
    /// on free ground. Right at the caster's feet the two would be stuck in each other, the camera inside the revived one.
    /// Falls back to the caster's own spot when there is no free ground around.
    /// </summary>
    private Vec3d BesideCaster(IServerPlayer caster, BlockPos aimed)
    {
        Vec3d at = caster.Entity.Pos.XYZ;
        double dx = aimed.X + 0.5 - at.X, dz = aimed.Z + 0.5 - at.Z;
        // The gear used on the block underfoot gives no direction: start from where the caster looks.
        double first = (dx * dx) + (dz * dz) < 0.25 ? caster.Entity.Pos.Yaw : Math.Atan2(dx, dz);
        // Towards the aimed block first, then turning round until there is free ground two blocks away.
        for (int turn = 0; turn < 8; turn++)
        {
            double angle = first + (Math.PI / 4 * ((turn + 1) / 2) * (turn % 2 == 0 ? 1 : -1));
            var aside = new Vec3d(at.X + (Math.Sin(angle) * ReviveAside), at.Y, at.Z + (Math.Cos(angle) * ReviveAside));
            if (SafeSpot.FindGround(api.World.BlockAccessor, aside) is { } ground && Math.Abs(ground.Y - at.Y) <= 3)
            {
                return ground;
            }
        }

        return at;
    }

    // ---------- who ----------

    /// <summary>Players a ritual can bring back now: online ones, and banned ones if it lifts bans.</summary>
    private List<Candidate> Candidates(IServerPlayer caster)
    {
        var found = new List<Candidate>();
        foreach (var (uid, lost) in afterlife.Players.OrderBy(p => p.Value.DiedAtUtc))
        {
            if (lost.Phase == Phase.Returning || uid == caster.PlayerUID)
            {
                continue;
            }

            if (afterlife.Rules(lost).Form == Form.Ban)
            {
                // Also those who left before they were banned: they cannot join until then.
                if (config.RitualLiftsBan)
                {
                    found.Add(new Candidate(uid, lost, null));
                }
            }
            else if (lost.Phase == Phase.Serving && api.World.PlayerByUid(uid) is IServerPlayer { Entity: not null, ConnectionState: EnumClientState.Playing } player)
            {
                found.Add(new Candidate(uid, lost, player));
            }
        }

        return found;
    }

    /// <summary>Whom a ritual here can reach: next to players only those in range, nearest first; elsewhere everyone.</summary>
    private List<Candidate> Pool(IServerPlayer caster, List<Candidate> candidates) =>
        config.RitualWhere == RitualPlace.NearPlayer ? Near(caster, candidates) : candidates;

    private List<Candidate> Near(IServerPlayer caster, List<Candidate> candidates) =>
        candidates
            .Where(c => c.Player != null && c.Player.Entity.Pos.DistanceTo(caster.Entity.Pos) <= config.RitualRange)
            .OrderBy(c => c.Player!.Entity.Pos.DistanceTo(caster.Entity.Pos))
            .ToList();

    /// <summary>Who the gear can bring back here now, nearest first next to players.</summary>
    private List<Candidate> Ready(IServerPlayer caster) => Pool(caster, Candidates(caster)).Where(c => CooldownEnd(c) == null).ToList();

    /// <summary>The ghost the caster looks at, among these. Only rituals next to ghosts are aimed; elsewhere the chooser decides.</summary>
    private Candidate? Aimed(IServerPlayer caster, List<Candidate> among)
    {
        if (config.RitualWhere != RitualPlace.NearPlayer)
        {
            return null;
        }

        List<Candidate> seen = among.Where(c => c.Player?.Entity != null).ToList();
        int i = RitualAim.Pick(RitualAim.Eyes(caster.Entity), RitualAim.Look(caster.Entity), seen.Select(c => RitualAim.PointOf(c.Player!.Entity)).ToList(), config.RitualRange);
        return i < 0 ? null : seen[i];
    }

    private Candidate? Chosen(IServerPlayer caster, List<Candidate> candidates) =>
        targets.TryGetValue(caster.PlayerUID, out var chosen) ? candidates.FirstOrDefault(c => c.Uid == chosen.Uid && c.Lost == chosen.Lost) : null;
}
