using Vintagestory.API.Common;
using Vintagestory.API.MathTools;
using Vintagestory.API.Server;
using Vintagestory.GameContent;

namespace TemporalRebirth;

/// <summary>
/// What coming back without a gear costs (Ritual.HealthCost, the Don't Starve preset): maximum health for good, paid by
/// whoever is revived with the bare hand (and with a gear too under Ritual.GearPaysHealth) or comes back alone
/// (Ritual.Self). A gear offered where Ritual.Offer says gives it back.
/// The loss is a stat of the player's entity (maxhealthExtraPoints), so the game keeps and applies it like a trait.
/// </summary>
internal class HealthBargain(ICoreServerAPI api, RebirthConfig config, Afterlife afterlife, Returns returns, Messages messages)
{
    private const string StatCode = "temporalrebirth";

    /// <summary>How long a player must stay in a rift or at the marked place to come back alone, and how near that is.</summary>
    internal const float SelfSeconds = 5f;
    internal const double SelfReach = 2.5;

    private readonly Dictionary<string, float> inSite = new();
    private readonly HashSet<string> toldTooWeak = new();

    public void Start() => api.Event.RegisterGameTickListener(SelfTick, 250);

    // ---------- health ----------

    /// <summary>Maximum health this player has given for coming back.</summary>
    internal static int Lost(EntityPlayer entity) => entity.WatchedAttributes.GetInt(ClientState.HealthLost);

    internal static void SetLost(EntityPlayer entity, int lost)
    {
        lost = Math.Max(0, lost);
        if (lost == 0)
        {
            entity.WatchedAttributes.RemoveAttribute(ClientState.HealthLost);
        }
        else
        {
            entity.WatchedAttributes.SetInt(ClientState.HealthLost, lost);
        }

        entity.WatchedAttributes.MarkPathDirty(ClientState.HealthLost);
        if (lost == 0)
        {
            entity.Stats.Remove("maxhealthExtraPoints", StatCode);
        }
        else
        {
            entity.Stats.Set("maxhealthExtraPoints", StatCode, -lost, true);
        }

        entity.GetBehavior<EntityBehaviorHealth>()?.MarkDirty();
    }

    /// <summary>Whether coming back costs anything.</summary>
    public bool Costs => config.RitualHealthCost > 0;

    /// <summary>Whether paying keeps this player at or above the least health allowed. Always true when it is free.</summary>
    public bool CanPay(EntityPlayer entity) =>
        !Costs || (entity.GetBehavior<EntityBehaviorHealth>() is { } health && health.MaxHealth - config.RitualHealthCost >= config.RitualHealthMin);

    /// <summary>Takes the cost; nothing when it is free.</summary>
    public void Charge(IServerPlayer player)
    {
        if (!Costs || player.Entity == null)
        {
            return;
        }

        SetLost(player.Entity, Lost(player.Entity) + config.RitualHealthCost);
        messages.TellText(player, "health-paid", config.RitualHealthCost);
    }

    // ---------- a gear for health ----------

    /// <summary>Whether a gear held here buys health back, by the setting alone.</summary>
    public bool AtOfferSite(Vec3d pos) => config.RitualOffer switch
    {
        OfferPlace.Rift => Rifts.IsNearActiveRift(api.World, pos, config.RitualRange),
        OfferPlace.FixedPlace => afterlife.SitePoint("offer") is { } point && point.DistanceTo(pos) <= config.RitualRange,
        OfferPlace.Anywhere => true,
        _ => false,
    };

    /// <summary>What a gear offered here gives back now, 0 when nothing.</summary>
    public int OfferNow(IServerPlayer player) =>
        Costs && player.Entity != null && Lost(player.Entity) > 0 && AtOfferSite(player.Entity.Pos.XYZ)
            ? Math.Min(Lost(player.Entity), config.RitualHealthCost) : 0;

    /// <summary>Takes the gear and gives health back. False when there is nothing to give.</summary>
    public bool Offer(IServerPlayer player, ItemSlot slot)
    {
        int back = OfferNow(player);
        if (back <= 0)
        {
            return false;
        }

        SetLost(player.Entity, Lost(player.Entity) - back);
        slot.TakeOut(1);
        slot.MarkDirty();
        Vec3d at = player.Entity.Pos.XYZ;
        api.World.PlaySoundAt(new AssetLocation("sounds/effect/translocate-breakdimension.ogg"), at.X, at.Y, at.Z, null, false, 32f);
        api.World.SpawnParticles(RitualLook.Burst(at.AddCopy(0, 1, 0)));
        messages.TellText(player, config.RitualOffer == OfferPlace.Rift ? "rift-offered" : "gear-offered", back);
        api.Logger.ModAudit("{0} offered a gear ({1}) and got {2} health back", player.PlayerName, config.RitualOffer, back);
        return true;
    }

    // ---------- coming back alone ----------

    /// <summary>Whether a player out of lives at this position is in a place where they can come back alone.</summary>
    private bool AtSelfSite(Vec3d middle) => config.RitualSelf switch
    {
        SelfPlace.Rift => Rifts.NearestActive(api.World, middle, SelfReach) != null,
        SelfPlace.FixedPlace => afterlife.SitePoint("self") is { } point && point.AddCopy(0, 0.9, 0).DistanceTo(middle) <= SelfReach,
        _ => false,
    };

    private void SelfTick(float dt)
    {
        if (config.RitualSelf == SelfPlace.Disabled || LifeRules.UnlimitedLives(api.World))
        {
            if (inSite.Count > 0)
            {
                foreach (string uid in inSite.Keys.ToList())
                {
                    Reset(uid);
                }
            }

            return;
        }

        foreach (var (uid, lost) in afterlife.Players.ToList())
        {
            if (lost.Phase != Phase.Serving || afterlife.Rules(lost).Form == Form.Ban
                || api.World.PlayerByUid(uid) is not IServerPlayer { ConnectionState: EnumClientState.Playing, Entity: { Alive: true } entity } player
                || !AtSelfSite(entity.Pos.XYZ.Add(0, 0.9, 0)))
            {
                Reset(uid);
                continue;
            }

            if (!CanPay(entity))
            {
                if (toldTooWeak.Add(uid))
                {
                    messages.TellText(player, "self-tooweak");
                }

                Reset(uid, keepTold: true);
                continue;
            }

            float held = inSite.GetValueOrDefault(uid) + dt;
            inSite[uid] = held;
            ClientState.Set(entity, ClientState.SelfRift, (int)Math.Min(100, held / SelfSeconds * 100));
            if (held < SelfSeconds)
            {
                continue;
            }

            Reset(uid);
            if (Costs)
            {
                SetLost(entity, Lost(entity) + config.RitualHealthCost);
            }

            Vec3d at = entity.Pos.XYZ;
            api.World.PlaySoundAt(new AssetLocation("sounds/effect/translocate-breakdimension.ogg"), at.X, at.Y, at.Z, null, false, 48f);
            api.World.SpawnParticles(RitualLook.Burst(at.AddCopy(0, 1, 0)));
            api.Logger.ModAudit("{0} came back alone ({1})", lost.Name, config.RitualSelf);
            returns.Alone(uid, lost, config.RitualSelf == SelfPlace.FixedPlace);
        }
    }

    private void Reset(string uid, bool keepTold = false)
    {
        if (!keepTold)
        {
            toldTooWeak.Remove(uid);
        }

        if (inSite.Remove(uid) && api.World.PlayerByUid(uid)?.Entity is { } entity)
        {
            ClientState.Set(entity, ClientState.SelfRift, (int?)null);
        }
    }
}
