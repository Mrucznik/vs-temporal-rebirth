using Vintagestory.API.Client;
using Vintagestory.API.Common;

namespace TemporalRebirth;

/// <summary>
/// Client side of <see cref="StoneThrow"/>: a zombie that may throw holds the right button with an empty hand, the arm
/// winds up at once and the stone goes when the hold is long enough. One stone per press, at most one in
/// <see cref="StoneThrow.CooldownMs"/>; the server checks all of it again.
/// </summary>
internal class StoneThrowClient(ICoreClientAPI api)
{
    private IClientNetworkChannel? channel;
    private long since = -1;
    private long lastThrow = long.MinValue / 2;
    private bool spent;

    public void Start()
    {
        channel = api.Network.RegisterChannel(StoneThrow.Channel).RegisterMessageType<ThrowPacket>();
        api.Event.RegisterGameTickListener(_ => Tick(), 30);
    }

    private void Tick()
    {
        IClientPlayer? player = api.World.Player;
        bool can = player != null && StoneThrow.Allowed(player) && api.Input.MouseGrabbed;
        bool down = api.Input.InWorldMouseButton.Right;
        long now = api.World.ElapsedMilliseconds;

        if (since >= 0)
        {
            if (!can || !down)
            {
                Send(1);
                player?.Entity?.AnimManager.StopAnimation(StoneThrow.Animation.Code);
                since = -1;
            }
            else if (now - since >= StoneThrow.HoldSeconds * 1000)
            {
                Send(2);
                lastThrow = now;
                since = -1;
                spent = true;
            }
        }
        else if (can && down && !spent && now - lastThrow >= StoneThrow.CooldownMs)
        {
            since = now;
            spent = true;
            Send(0);
            player!.Entity.AnimManager.StartAnimation(StoneThrow.Animation);
        }

        if (!down)
        {
            spent = false;
        }
    }

    private void Send(int step)
    {
        if (channel?.Connected == true)
        {
            channel.SendPacket(new ThrowPacket { Step = step });
        }
    }
}
