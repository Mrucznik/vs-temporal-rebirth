using Vintagestory.API.Common;

namespace TemporalRebirth;

/// <summary>
/// A zombie's swing, one per blow: started by the own client when a blow goes out (BoundHands) and by the server for
/// everyone else when it lands (FormLimits). The drifter's "standattack" is 30 frames, a second at speed 1, the same as
/// the pace of the blows, so the arm and the damage keep time.
/// </summary>
internal static class DrifterSwing
{
    internal const string Code = "temporalrebirth-swing";

    internal static readonly AnimationMetaData Animation = new AnimationMetaData
    {
        Code = Code,
        Animation = Code,
        AnimationSpeed = 1f,
        EaseInSpeed = 999,
        EaseOutSpeed = 999,
    }.Init();

    internal static void Play(EntityAgent entity)
    {
        entity.AnimManager.StopAnimation(Code);
        entity.AnimManager.StartAnimation(Animation);
    }
}
