using Vintagestory.API.Client;
using Vintagestory.API.Common;
using Vintagestory.API.Common.Entities;

namespace TemporalRebirth;

/// <summary>
/// Client side: zombies look like surface drifters (see <see cref="DrifterShape"/>) or, by choice or when the game's drifter
/// shape or texture cannot be read, like a tinted player with a faint glow.
/// </summary>
internal class ZombieLook(ICoreClientAPI api)
{
    // Pale green; light as hue, saturation, brightness in the game's own ranges.
    private const int Tint = unchecked((int)0xFF9FCF8F);
    private static readonly byte[] Glow = [24, 4, 6];

    private readonly HashSet<long> tinted = new();

    public void Start() => api.Event.RegisterGameTickListener(_ => Update(), 250);

    private void Update()
    {
        foreach (IPlayer player in api.World.AllOnlinePlayers)
        {
            if (player.Entity is not { } entity)
            {
                continue;
            }

            string? look = entity.WatchedAttributes.GetString(ClientState.Form);
            bool drifter = look == "Drifter";
            var body = entity.GetBehavior<DrifterBody>();
            if (body == null)
            {
                // A new entity (joining, coming into view, a relog) comes without it.
                body = new DrifterBody(entity);
                entity.AddBehavior(body);
            }

            if (body.Wanted != drifter)
            {
                body.Wanted = drifter;
                entity.MarkShapeModified();
            }

            if (look == "Zombie" || (drifter && body.Failed))
            {
                entity.RenderColor = Tint;
                entity.LightHsv = Glow;
                tinted.Add(entity.EntityId);
            }
            else if (tinted.Remove(entity.EntityId))
            {
                entity.RenderColor = -1;
                entity.LightHsv = null;
            }
        }
    }
}

/// <summary>
/// Swaps the player's shape for the drifter's while the player is a zombie. Added last to the player's client behaviors, so
/// it runs after skin parts and clothing were put on, and throws them away with the seraph's body.
/// </summary>
internal class DrifterBody(Entity entity) : EntityBehavior(entity)
{
    /// <summary>Whether to look like a drifter; set by <see cref="ZombieLook"/>, the shape follows on the next tessellation.</summary>
    internal bool Wanted;

    /// <summary>The drifter could not be made (shape or texture missing); the zombie stays a seraph.</summary>
    internal bool Failed { get; private set; }

    public override string PropertyName() => "temporalrebirth-drifterbody";

    public override void OnTesselation(ref Shape entityShape, string shapePathForLogging, ref bool shapeIsCloned, ref string[] willDeleteElements)
    {
        if (!Wanted || entity.Api is not ICoreClientAPI capi)
        {
            return;
        }

        Shape? drifter = DrifterShape.Get(capi);
        Failed = drifter == null || !LoadSkin(capi);
        if (Failed)
        {
            return;
        }

        entityShape = drifter!;
        shapeIsCloned = true;
        // The player's list names seraph parts; none of them is left.
        willDeleteElements = null!;
    }

    // Each player always gets the same of the three surface skins.
    private bool LoadSkin(ICoreClientAPI capi)
    {
        string uid = (entity as EntityPlayer)?.PlayerUID ?? "";
        AssetLocation skin = DrifterShape.Skins[(int)((uint)StableHash(uid) % (uint)DrifterShape.Skins.Length)];
        var texture = new CompositeTexture(skin);
        texture.Bake(capi.Assets);
        if (!capi.EntityTextureAtlas.GetOrInsertTexture(texture.Baked.TextureFilenames[0], out int subId, out _))
        {
            capi.Logger.ModWarning("Drifter texture {0} not found; zombies keep the tinted player look.", skin);
            return false;
        }

        texture.Baked.TextureSubId = subId;
        entity.Properties.Client.Textures[DrifterShape.TextureCode] = texture;
        return true;
    }

    private static int StableHash(string text)
    {
        int hash = 17;
        foreach (char c in text)
        {
            hash = unchecked(hash * 31 + c);
        }

        return hash;
    }
}
