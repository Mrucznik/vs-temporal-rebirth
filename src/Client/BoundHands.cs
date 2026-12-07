using Vintagestory.API.Client;
using Vintagestory.API.Common;
using Vintagestory.API.Config;

namespace TemporalRebirth;

/// <summary>
/// Client side: a player out of lives who may not use items does not even swing what they hold, and one who may not hit
/// does not swing at creatures. The server already takes away the effect of the blow; without this the swing looked like
/// a hit that did nothing.
/// A zombie swings at most once per <see cref="SwingMs"/>, the length of the drifter's attack: the game starts a swing on
/// every click, so quick clicks restarted the animation over and over while the server let few of the blows count.
/// </summary>
internal class BoundHands(ICoreClientAPI api)
{
    private const long MessageIntervalMs = 3000;
    private long lastMessageMs = -MessageIntervalMs;

    /// <summary>The drifter's "standattack" (30 frames) at the speed of the player's "hit" (1), which is what plays.</summary>
    internal const long SwingMs = 1000;
    private long lastSwingMs = -SwingMs;

    public void Start() => api.Input.InWorldAction += OnAction;

    private void OnAction(EnumEntityAction action, bool on, ref EnumHandling handled)
    {
        // Both the press (it starts the swing's animation) and the in-world action (the blow itself, also repeated while held).
        if (action is EnumEntityAction.InWorldLeftMouseDown or EnumEntityAction.LeftMouseDown && on && api.World.Player?.Entity is { } swinger
            && swinger.WatchedAttributes.GetString(ClientState.Kind) == nameof(Form.Drifter))
        {
            long at = api.World.ElapsedMilliseconds;
            // Held, the game tries a blow every 250 ms; a gate a little under the swing lets every 4th through, so the blows
            // fall exactly once a second, with the animation. At the full second, clock jitter let some wait a 5th try.
            if (at - lastSwingMs < SwingMs - 60)
            {
                handled = EnumHandling.PreventDefault;
                return;
            }

            if (action == EnumEntityAction.InWorldLeftMouseDown)
            {
                lastSwingMs = at;
                if (swinger.WatchedAttributes.GetString(ClientState.Form) == "Drifter")
                {
                    DrifterSwing.Play(swinger);
                }

                return;
            }
        }

        if (action != EnumEntityAction.LeftMouseDown || !on || api.World.Player is not { Entity: { } self } player)
        {
            return;
        }

        bool noItems = self.WatchedAttributes.GetString(ClientState.NoItems) != null;
        bool noHit = self.WatchedAttributes.GetString(ClientState.NoHit) != null;
        string who = self.WatchedAttributes.GetString(ClientState.Kind) == nameof(Form.Drifter) ? "drifter" : "exile";
        string? message =
            noItems && player.InventoryManager.ActiveHotbarSlot is { Empty: false } held && !DrifterStones.IsOurs(held.Itemstack) ? (noHit ? who + "-noitems" : who + "-barehands")
            : noHit && player.CurrentEntitySelection != null ? who + "-nohit"
            : null;
        if (message == null)
        {
            return;
        }

        handled = EnumHandling.PreventDefault;
        long now = api.World.ElapsedMilliseconds;
        if (now - lastMessageMs >= MessageIntervalMs)
        {
            lastMessageMs = now;
            api.TriggerIngameError(this, "temporalrebirth-boundhands", Lang.Get("temporalrebirth:" + message));
        }
    }
}
