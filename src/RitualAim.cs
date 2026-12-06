using Vintagestory.API.Common;
using Vintagestory.API.Common.Entities;
using Vintagestory.API.MathTools;

namespace TemporalRebirth;

/// <summary>
/// Which ghost a caster looks at. Ghosts are spectators the game will not let anyone target, so both sides work it out
/// the same way from the eyes and the look: the client to let a hold begin in the air, the server to decide whom it brings.
/// </summary>
internal static class RitualAim
{
    /// <summary>How far beside the line of sight a ghost still counts as looked at, in blocks: a wisp is small.</summary>
    internal const double Reach = 1.2;

    /// <summary>How far beside the line of sight a rift still counts as looked at: it is about this wide.</summary>
    internal const double RiftReach = 1.0;

    /// <summary>Ghosts float; the middle of what is drawn is about this high above their feet.</summary>
    internal const double Middle = 0.9;

    /// <summary>The point of a ghost that is aimed at.</summary>
    internal static Vec3d PointOf(Entity ghost) => ghost.Pos.XYZ.Add(0, Middle, 0);

    internal static Vec3d Eyes(EntityPlayer player) => player.Pos.XYZ.Add(0, player.LocalEyePos.Y, 0);

    internal static Vec3d Look(EntityPlayer player)
    {
        Vec3f view = EntityPos.GetViewVector(player.Pos.Pitch, player.Pos.Yaw);
        return new Vec3d(view.X, view.Y, view.Z).Normalize();
    }

    /// <summary>The index of the point closest to the line of sight, within reach and range; -1 for none.</summary>
    internal static int Pick(Vec3d eyes, Vec3d look, IReadOnlyList<Vec3d> points, double range, double reach = Reach)
    {
        int best = -1;
        double bestOff = reach;
        for (int i = 0; i < points.Count; i++)
        {
            Vec3d to = points[i] - eyes;
            double along = to.Dot(look);
            if (along <= 0 || along > range + reach)
            {
                continue;
            }

            double off = (to - (look * along)).Length();
            if (off < bestOff)
            {
                bestOff = off;
                best = i;
            }
        }

        return best;
    }

    /// <summary>
    /// The nearest active rift within range, when the line of sight goes through it and not into the ground in front of it
    /// (<paramref name="blockHit"/>, where the look meets a block, if it does); else null.
    /// </summary>
    internal static Vec3d? AimedRift(EntityPlayer player, double range, Vec3d? blockHit = null)
    {
        if (Rifts.NearestActive(player.World, player.Pos.XYZ, range) is not { } rift)
        {
            return null;
        }

        Vec3d eyes = Eyes(player), look = Look(player);
        if (Pick(eyes, look, [rift], range, RiftReach) != 0)
        {
            return null;
        }

        return blockHit != null && blockHit.DistanceTo(eyes) < (rift - eyes).Dot(look) - 0.5 ? null : rift;
    }

    /// <summary>
    /// The yaw (as the game counts it) of a player at <paramref name="from"/> facing <paramref name="to"/>, body and camera.
    /// A player's front is the opposite of the API's view vector at that yaw with the pitch at 0 (a level look has a pitch
    /// of about pi); the earlier formula, the view vector's own, turned the revived away (session of 2026-12-06).
    /// </summary>
    internal static float YawTowards(Vec3d from, Vec3d to) => (float)Math.Atan2(to.X - from.X, to.Z - from.Z);
}
