using ProtoBuf;
using Vintagestory.API.Client;
using Vintagestory.API.Common;
using Vintagestory.API.Server;

namespace TemporalRebirth;

/// <summary>A zombie swung: for the other players near it, so their game plays the swing.</summary>
[ProtoContract]
public sealed class SwingPacket
{
    [ProtoMember(1)] public long EntityId { get; set; }
}

/// <summary>
/// A zombie's swing, one per blow. The own client plays it when the blow goes out (BoundHands); the server tells the
/// players nearby when it lands (FormLimits) and their clients play it. The server never plays it on the entity itself:
/// its animation state reached the swinger's own client too, and the end of one swing cut the next short. The drifter's
/// "standattack" is 30 frames, a second at speed 1, the pace of the blows, so the arm and the damage keep time.
/// </summary>
internal static class DrifterSwing
{
    internal const string Code = "temporalrebirth-swing";
    internal const string Channel = "temporalrebirth-swing";
    private const int Range = 64;

    internal static readonly AnimationMetaData Animation = new AnimationMetaData
    {
        Code = Code,
        Animation = Code,
        AnimationSpeed = 1f,
        EaseInSpeed = 999,
        EaseOutSpeed = 999,
    }.Init();

    private static IServerNetworkChannel? serverChannel;

    internal static void Play(EntityAgent entity)
    {
        entity.AnimManager.StopAnimation(Code);
        entity.AnimManager.StartAnimation(Animation);
    }

    internal static void RegisterServer(ICoreServerAPI api) =>
        serverChannel = api.Network.RegisterChannel(Channel).RegisterMessageType<SwingPacket>();

    internal static void RegisterClient(ICoreClientAPI api) =>
        api.Network.RegisterChannel(Channel).RegisterMessageType<SwingPacket>().SetMessageHandler<SwingPacket>(packet =>
        {
            if (api.World.GetEntityById(packet.EntityId) is EntityAgent agent && agent != api.World.Player?.Entity)
            {
                Play(agent);
            }
        });

    /// <summary>Server: the others near the swinger play its swing.</summary>
    internal static void Tell(ICoreServerAPI api, IServerPlayer swinger)
    {
        if (serverChannel == null)
        {
            return;
        }

        IServerPlayer[] near = api.World.AllOnlinePlayers.Cast<IServerPlayer>()
            .Where(p => p != swinger && p.Entity != null && p.Entity.Pos.DistanceTo(swinger.Entity.Pos) <= Range).ToArray();
        if (near.Length > 0)
        {
            serverChannel.SendPacket(new SwingPacket { EntityId = swinger.Entity.EntityId }, near);
        }
    }
}
