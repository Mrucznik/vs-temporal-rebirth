using ProtoBuf;
using Vintagestory.API.Common;
using Vintagestory.API.Common.Entities;
using Vintagestory.API.MathTools;
using Vintagestory.API.Server;
using Vintagestory.GameContent;

namespace TemporalRebirth;

/// <summary>A zombie's own client: the right button held with an empty hand began, was let go, or was held long enough.</summary>
[ProtoContract]
public sealed class ThrowPacket
{
    /// <summary>0 begun, 1 let go, 2 held long enough.</summary>
    [ProtoMember(1)] public int Step { get; set; }
}

/// <summary>
/// Zombies with <c>Zombie.CanThrow</c> throw stones like drifters: the same projectile the game's drifter throws, of the
/// rock under their feet, never left on the ground to pick up. The client says when the button was held long enough; the
/// server checks the form, the empty hand and the time since the last stone.
/// </summary>
internal class StoneThrow(ICoreServerAPI api)
{
    internal const string Channel = "temporalrebirth-throw";
    internal const float HoldSeconds = 0.7f;
    internal const long CooldownMs = 3000;
    private const float Damage = 1f;
    private const double Speed = 0.8;
    private const double Spread = 0.08;

    /// <summary>The drifter's throw is quick; at the game's speed the arm would come down after the stone has gone.</summary>
    internal static readonly AnimationMetaData Animation = new AnimationMetaData
    {
        Code = "temporalrebirth-throw",
        Animation = "throw",
        AnimationSpeed = 1.5f,
        EaseInSpeed = 999,
        BlendMode = EnumAnimationBlendMode.Add,
        ElementWeight = new Dictionary<string, float> { ["UpperArmR"] = 20, ["LowerArmR"] = 20, ["UpperArmL"] = 20, ["LowerArmL"] = 20 },
    }.Init();

    private readonly Dictionary<string, long> begun = new();

    /// <summary>Stones thrown since the server started, for the scenarios.</summary>
    internal int Thrown { get; private set; }
    private readonly Dictionary<string, long> lastThrow = new();

    public void Register() =>
        api.Network.RegisterChannel(Channel).RegisterMessageType<ThrowPacket>().SetMessageHandler<ThrowPacket>(OnPacket);

    /// <summary>Whether this player may throw now, the time since the last stone aside.</summary>
    internal static bool Allowed(IPlayer player) =>
        player.Entity is { Alive: true } entity
        && entity.WatchedAttributes.GetString(ClientState.Throw) != null
        && player.WorldData.CurrentGameMode == EnumGameMode.Survival
        && player.InventoryManager.ActiveHotbarSlot?.Empty != false;

    private void OnPacket(IServerPlayer player, ThrowPacket? packet)
    {
        string uid = player.PlayerUID;
        long now = api.World.ElapsedMilliseconds;
        switch (packet?.Step ?? 1)
        {
            case 0:
                if (Allowed(player) && now - lastThrow.GetValueOrDefault(uid, long.MinValue / 2) >= CooldownMs)
                {
                    begun[uid] = now;
                    player.Entity.AnimManager.StartAnimation(Animation);
                }

                return;
            case 2:
                // The client's clock and the packets' way may differ a little from the server's.
                if (begun.Remove(uid, out long since) && now - since >= (HoldSeconds * 1000) - 250 && Allowed(player))
                {
                    lastThrow[uid] = now;
                    Throw(player.Entity);
                }

                return;
            default:
                if (begun.Remove(uid))
                {
                    player.Entity.AnimManager.StopAnimation(Animation.Code);
                }

                return;
        }
    }

    private void Throw(EntityPlayer thrower)
    {
        string rock = RockUnder(thrower) ?? "granite";
        EntityProperties? type = api.World.GetEntityType(new AssetLocation("thrownstone-" + rock))
            ?? api.World.GetEntityType(new AssetLocation("thrownstone-granite"));
        if (type == null || api.World.ClassRegistry.CreateEntity(type) is not EntityThrownStone stone)
        {
            api.Logger.ModWarning("No thrown stone entity in this game; {0} threw nothing.", thrower.GetName());
            return;
        }

        stone.FiredBy = thrower;
        stone.Damage = Damage;
        stone.DamageTier = 0;
        stone.ProjectileStack = new ItemStack(api.World.GetItem(new AssetLocation("stone-" + rock)) ?? api.World.GetItem(new AssetLocation("stone-granite")), 1);
        // As the game's drifters do: a stone that lands is gone a second later and can never be picked up.
        stone.NonCollectible = true;
        // Not EntityProjectileBase.SpawnProjectile: its spread comes from the aiming of a bow or sling, and an empty hand
        // never aims, so every stone went off to one side.
        Vec3d direction = thrower.Pos.GetViewVector().ToVec3d().RotatedCopy((float)((api.World.Rand.NextDouble() - 0.5) * Spread));
        stone.Pos.SetPosWithDimension(thrower.Pos.XYZ.Add(thrower.LocalEyePos).Add(direction * 0.4).Add(0, -0.2, 0));
        stone.Pos.Motion.Set(direction * Speed);
        stone.World = api.World;
        ((IProjectile)stone).PreInitialize();
        api.World.SpawnPriorityEntity(stone);
        api.World.PlaySoundAt(new AssetLocation("sounds/player/throw"), thrower, null, true, 16f);
        Thrown++;
    }

    /// <summary>The rock of the terrain where the thrower stands, as the game's drifters pick it.</summary>
    private string? RockUnder(EntityPlayer entity)
    {
        BlockPos pos = entity.Pos.AsBlockPos;
        IMapChunk? chunk = api.World.BlockAccessor.GetMapChunkAtBlockPos(pos);
        if (chunk?.TopRockIdMap == null)
        {
            return null;
        }

        int index = (GameMath.Mod(pos.Z, 32) * 32) + GameMath.Mod(pos.X, 32);
        return api.World.Blocks[chunk.TopRockIdMap[index]]?.Variant["rock"];
    }
}
