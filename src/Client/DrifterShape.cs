using Vintagestory.API.Client;
using Vintagestory.API.Common;

namespace TemporalRebirth;

/// <summary>
/// The game's own surface drifter shape made fit to stand in for a player: its bones get the player's names where the game
/// looks them up (arms for first person, "Neck", "root", hand and eye attachment points), its animations are copied under
/// the codes the player's animation list plays (walking is the drifter's walk, sneaking is its crawl), and its texture code
/// is the mod's own so it cannot meet a skin part. Read from the game's assets at runtime, nothing is copied into the mod.
/// </summary>
internal static class DrifterShape
{
    internal const string TextureCode = "temporalrebirth-drifter";

    private static readonly AssetLocation ShapePath = new("game", "shapes/entity/lore/drifter/surface.json");

    internal static readonly AssetLocation[] Skins =
    [
        new("game", "entity/lore/drifter/surface1"),
        new("game", "entity/lore/drifter/surface2"),
        new("game", "entity/lore/drifter/surface3"),
    ];

    // The drifter's left side lies where the player's right does (low z), so its "L" limbs become the player's right ones.
    private static readonly Dictionary<string, string> Bones = new()
    {
        ["Body"] = "UpperTorso",
        ["Abdomen"] = "LowerTorso",
        ["L shoulder"] = "UpperArmR",
        ["L lower arm"] = "LowerArmR",
        ["R shoulder"] = "UpperArmL",
        ["R lower arm"] = "LowerArmL",
        ["L thigh"] = "UpperFootR",
        ["L feet"] = "LowerFootR",
        ["R thigh"] = "UpperFootL",
        ["R feet"] = "LowerFootL",
    };

    // Player animation code -> drifter animation. Codes left out play nothing: the drifter keeps its last pose.
    private static readonly (string Player, string Drifter)[] Animations =
    [
        ("idle1", "standidle"), ("idle1-fp", "standidle"),
        ("walk", "standwalk"), ("walk-fp", "standwalk"),
        ("sprint", "standrun"), ("sprint-fp", "standrun"),
        ("sneakidle", "crawlidle"), ("sneakidle-fp", "crawlidle"),
        ("sneakwalk", "crawlwalk"), ("sneakwalk-fp", "crawlwalk"),
        ("swim", "standwalk"), ("swim-fp", "standwalk"), ("swimidle", "standidle"),
        ("hurt", "standhurt"),
        ("die", "standdie"),
        // Not the player's "hit": it runs on its own while the button is held, out of time with the blows. The mod plays
        // the drifter's attack itself, once per blow (DrifterSwing).
        (DrifterSwing.Code, "standattack"), ("breakhand", "standattack"), ("breakhand-fp", "standattack"),
        ("cry", "standcry"), ("cry-fp", "standcry"),
        ("throw", "standthrowright"),
        // The Downed mod's prone poses: a downed drifter crawls as it does when sneaking.
        // Keyed by the code of the animation entry, as the others; its animation names too, should a version look them up.
        ("downedprone", "crawlidle"), ("pronecrawl", "crawlwalk"), ("deathprone", "crawlidle"),
        ("pronecrawlingidle", "crawlidle"), ("pronecrawling", "crawlwalk"),
    ];

    private static Shape? template;
    private static bool tried;

    /// <summary>A fresh copy for one tessellation, or null when the game's shape could not be read.</summary>
    internal static Shape? Get(ICoreClientAPI api)
    {
        if (!tried)
        {
            tried = true;
            template = Build(api);
        }

        return template?.Clone();
    }

    private static Shape? Build(ICoreClientAPI api)
    {
        Shape? shape = Shape.TryGet(api, ShapePath);
        if (shape == null)
        {
            api.Logger.ModWarning("Drifter shape {0} not found; zombies keep the tinted player look.", ShapePath);
            return null;
        }

        foreach (ShapeElement element in shape.Elements)
        {
            Prepare(element);
        }

        // The player's shape has an empty "root" on top; the drunk effect sways it.
        var root = new ShapeElement
        {
            Name = "root",
            From = [0, 0, 0],
            To = [0, 0, 0],
            RotationOrigin = [8, 0, 8],
            Children = shape.Elements,
            FacesResolved = new ShapeElementFace[6],
        };
        foreach (ShapeElement child in shape.Elements)
        {
            child.ParentElement = root;
        }

        shape.Elements = [root];
        shape.Textures = new Dictionary<string, AssetLocation> { [TextureCode] = Skins[0] };
        shape.TextureSizes = new Dictionary<string, int[]> { [TextureCode] = [shape.TextureWidth, shape.TextureHeight] };

        var byCode = shape.Animations.ToDictionary(a => a.Code, StringComparer.OrdinalIgnoreCase);
        var animations = new List<Animation>();
        foreach ((string player, string drifter) in Animations)
        {
            if (!byCode.TryGetValue(drifter, out Animation? source))
            {
                api.Logger.ModWarning("Drifter shape has no animation {0}; {1} plays nothing.", drifter, player);
                continue;
            }

            Animation copy = source.Clone();
            copy.Code = player;
            copy.Name = player;
            copy.CodeCrc32 = AnimationMetaData.GetCrc32(player);
            foreach (AnimationKeyFrame frame in copy.KeyFrames)
            {
                frame.Elements = frame.Elements.ToDictionary(e => Bones.GetValueOrDefault(e.Key, e.Key), e => e.Value);
            }

            animations.Add(copy);
        }

        shape.Animations = animations.ToArray();
        return shape;
    }

    private static void Prepare(ShapeElement element)
    {
        if (element.Name != null && Bones.TryGetValue(element.Name, out string? name))
        {
            element.Name = name;
        }

        foreach (ShapeElementFace? face in element.FacesResolved ?? [])
        {
            if (face != null)
            {
                face.Texture = TextureCode;
            }
        }

        // Held items hang where the vanilla drifter holds its rock; the camera of immersive first person sits at the eyes.
        element.AttachmentPoints = element.Name switch
        {
            "L hand" => [Point("RightHand", element, 0.75, 0.1, 0.25)],
            "R hand" => [Point("LeftHand", element, 0.75, 0.1, 0.25)],
            "Head" => [Point("Eyes", element, 1.2, 2.0, 1.5)],
            _ => element.AttachmentPoints,
        };

        foreach (ShapeElement child in element.Children ?? [])
        {
            Prepare(child);
        }
    }

    private static AttachmentPoint Point(string code, ShapeElement parent, double x, double y, double z) =>
        new() { Code = code, ParentElement = parent, PosX = x, PosY = y, PosZ = z };
}
