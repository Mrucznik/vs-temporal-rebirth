using Vintagestory.API.Common;
using Vintagestory.API.Config;
using Vintagestory.API.Common.Entities;
using Vintagestory.API.MathTools;
using Vintagestory.API.Server;
using Vintagestory.GameContent;

namespace TemporalRebirth;

/// <summary>
/// Zombies with <c>Drifter.CanThrow</c> get loose stones of the rock where they died and throw them as anyone throws a
/// stone (hold the right button: the aim, the windup, the game's projectile). The stack is topped up one stone every few
/// seconds, up to a handful; it is theirs only: thrown, it never stays on the ground, dropped it is gone, and it leaves
/// the inventory once they are no zombie any more. Other items stay forbidden; these stones count as an empty hand.
/// </summary>
internal class DrifterStones(ICoreServerAPI api, Afterlife afterlife)
{
    /// <summary>Marks the stones that belong to a zombie; they stack only with each other.</summary>
    internal const string Mark = "temporalrebirth-drifterstone";
    internal const int Most = 5;
    private const long RefillMs = 3000;

    private readonly Dictionary<string, long> lastRefill = new();

    /// <summary>Stones thrown since the server started, for the scenarios.</summary>
    internal int Thrown { get; private set; }

    internal static bool IsOurs(ItemStack? stack) => stack?.Attributes?.GetBool(Mark) == true;

    public void Register()
    {
        api.Event.OnEntitySpawn += OnSpawn;
        api.Event.RegisterGameTickListener(_ => Tick(), 1000);
    }

    /// <summary>Thrown: as the game's drifters' stones, gone a moment after landing. Dropped: gone at once.</summary>
    private void OnSpawn(Entity entity)
    {
        if (entity is EntityProjectileBase projectile && IsOurs(projectile.ProjectileStack))
        {
            projectile.DropOnImpactChance = 0;
            projectile.Collectible = false;
            Thrown++;
        }
        else if (entity is EntityItem item && IsOurs(item.Itemstack))
        {
            item.Die(EnumDespawnReason.Removed);
        }
    }

    private void Tick()
    {
        foreach (IServerPlayer player in api.World.AllOnlinePlayers.Cast<IServerPlayer>())
        {
            if (player.Entity == null || player.ConnectionState != EnumClientState.Playing)
            {
                continue;
            }

            if (afterlife.Get(player.PlayerUID) is { Phase: Phase.Serving } lost && afterlife.Rules(lost) is { Form: Form.Drifter, DrifterCanThrow: true }
                && player.Entity.Alive && player.WorldData.CurrentGameMode == EnumGameMode.Survival)
            {
                TopUp(player, lost);
            }
            else
            {
                TakeAll(player);
            }
        }
    }

    private void TopUp(IServerPlayer player, LostPlayer lost)
    {
        long now = api.World.ElapsedMilliseconds;
        ItemSlot? slot = Slots(player).FirstOrDefault(s => IsOurs(s.Itemstack));
        if (slot == null)
        {
            // The first stones go to a free slot of the hotbar; with none free, none until there is one.
            IInventory? hotbar = player.InventoryManager.GetHotbarInventory();
            slot = hotbar == null ? null : Enumerable.Range(0, Math.Min(10, hotbar.Count)).Select(i => hotbar[i]).FirstOrDefault(s => s is { Empty: true });
            if (slot == null || Stone(lost, player.Entity) is not { } stone)
            {
                return;
            }

            stone.StackSize = 1;
            slot.Itemstack = stone;
            slot.MarkDirty();
            lastRefill[player.PlayerUID] = now;
            return;
        }

        if (slot.Itemstack is { } stack && stack.StackSize < Most && now - lastRefill.GetValueOrDefault(player.PlayerUID) >= RefillMs)
        {
            stack.StackSize++;
            slot.MarkDirty();
            lastRefill[player.PlayerUID] = now;
        }
    }

    private void TakeAll(IServerPlayer player)
    {
        foreach (ItemSlot slot in Slots(player).Where(s => IsOurs(s.Itemstack)))
        {
            slot.Itemstack = null;
            slot.MarkDirty();
        }

        lastRefill.Remove(player.PlayerUID);
    }

    /// <summary>Where the stones can be: given to the hotbar, moved by hand to the backpack, the cursor or the crafting grid.</summary>
    internal static IEnumerable<ItemSlot> Slots(IPlayer player) =>
        new[] { GlobalConstants.hotBarInvClassName, GlobalConstants.backpackInvClassName, GlobalConstants.mousecursorInvClassName, GlobalConstants.craftingInvClassName }
            .Select(player.InventoryManager.GetOwnInventory).Where(i => i != null).SelectMany(i => i);

    /// <summary>A loose stone of the rock under the place of death (where the player stands, for older entries).</summary>
    private ItemStack? Stone(LostPlayer lost, EntityPlayer entity)
    {
        string rock = RockAt((lost.DeathVec ?? entity.Pos.XYZ).AsBlockPos) ?? "granite";
        Item? item = api.World.GetItem(new AssetLocation("stone-" + rock)) ?? api.World.GetItem(new AssetLocation("stone-granite"));
        if (item == null)
        {
            return null;
        }

        var stack = new ItemStack(item, 1);
        stack.Attributes.SetBool(Mark, true);
        return stack;
    }

    /// <summary>The rock of the terrain at a place, as the game's drifters pick theirs.</summary>
    private string? RockAt(BlockPos pos)
    {
        IMapChunk? chunk = api.World.BlockAccessor.GetMapChunkAtBlockPos(pos);
        if (chunk?.TopRockIdMap == null)
        {
            return null;
        }

        int index = (GameMath.Mod(pos.Z, 32) * 32) + GameMath.Mod(pos.X, 32);
        return api.World.Blocks[chunk.TopRockIdMap[index]]?.Variant["rock"];
    }
}
