using System.Globalization;
using System.Text;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Vintagestory.API.Config;

namespace TemporalRebirth;

/// <summary>
/// ModConfig/temporalrebirth.json. Rules: an admin's file is never overwritten when something in it could not be read,
/// and every rewrite of an existing file leaves a .bak copy.
/// </summary>
internal sealed class ConfigFile(string path, Action<string> warn, ConfigPreset? start = null)
{
    private static readonly string[] OldKeys =
    [
        "LivesPerGear", "ReturnMode", "ReturnAfterHours", "NextDayResetHour", "GhostNoClip", "GhostTetherRadius",
        "RitualRiftRange", "RitualReviveAt", "RitualCooldownHours", "ReturnHealthPercent", "ReturnSatietyPercent",
    ];

    public string FilePath => path;

    /// <summary>Where the previous file is kept.</summary>
    public string BackupName => Path.GetFileName(path) + ".bak";

    /// <summary>
    /// What the mod starts from where the file says nothing: the schema's defaults, or <c>start</c> over them
    /// (DontStarve in a single-player world, see TemporalRebirthModSystem).
    /// </summary>
    public Dictionary<string, JToken> StartValues() =>
        start is null ? ConfigSchema.Defaults() : ConfigSchema.Apply(start, ConfigSchema.Defaults());

    public RebirthConfig Load()
    {
        var values = StartValues();
        if (!File.Exists(path))
        {
            Write(values);
            return new RebirthConfig(values);
        }

        JObject json;
        try
        {
            json = JObject.Parse(File.ReadAllText(path));
        }
        catch (JsonException e)
        {
            warn($"{Path.GetFileName(path)} is invalid, using defaults until it is fixed: {e.Message}");
            return new RebirthConfig(values);
        }

        bool old = OldKeys.Any(k => json.ContainsKey(k)) && !json.ContainsKey("OutOfLives");
        Dictionary<string, JToken> given = old ? MigrateOld(json) : Flatten(json);
        bool rewrite = old, problems = false;

        if (!old)
        {
            if (given.Remove("ConfigVersion", out JToken? version) && version.Type == JTokenType.Integer && (int)version > ConfigSchema.Version)
            {
                warn($"{Path.GetFileName(path)} was made for a newer version of the mod");
                problems = true;
            }

            given.Remove("ApplyPreset", out JToken? wanted);
            if (wanted?.Type == JTokenType.String && (string)wanted! is { Length: > 0 } id)
            {
                if (ConfigSchema.FindPreset(id) is { } preset)
                {
                    foreach (string key in given.Keys.Where(k => ConfigSchema.ByKey.TryGetValue(k, out ConfigField? f) && !f.Kept).ToList())
                    {
                        given.Remove(key);
                    }

                    values = ConfigSchema.Apply(preset, values);
                    rewrite = true;
                }
                else
                {
                    warn($"ApplyPreset: unknown preset {id}. Accepted: {string.Join(", ", ConfigSchema.Presets.Select(p => p.Id))}");
                    problems = true;
                }
            }
        }

        problems |= !Merge(given, values);
        if (!problems && (rewrite || given.Count < ConfigSchema.Fields.Length))
        {
            Write(values);
        }

        return new RebirthConfig(values);
    }

    public void Write(IReadOnlyDictionary<string, JToken> values)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        if (File.Exists(path))
        {
            File.Copy(path, path + ".bak", true);
        }

        File.WriteAllText(path, Format(values));
    }

    /// <summary>Copies valid settings over; warns about the rest and returns false.</summary>
    private bool Merge(Dictionary<string, JToken> given, Dictionary<string, JToken> values)
    {
        bool clean = true;
        foreach (var (key, value) in given)
        {
            if (!ConfigSchema.ByKey.TryGetValue(key, out ConfigField? field))
            {
                warn($"{key}: unknown setting, skipped");
                clean = false;
            }
            else if (field.Validate(value, out string allowed) is { } valid)
            {
                values[field.Key] = valid;
            }
            else
            {
                warn($"{key}: {value.ToString(Formatting.None)} is not accepted, using {values[field.Key].ToString(Formatting.None)}. Accepted: {allowed}");
                clean = false;
            }
        }

        return clean;
    }

    private static Dictionary<string, JToken> Flatten(JObject json, string prefix = "")
    {
        var flat = new Dictionary<string, JToken>();
        foreach (JProperty property in json.Properties())
        {
            if (property.Value is JObject inner)
            {
                foreach (var (key, value) in Flatten(inner, prefix + property.Name + "."))
                {
                    flat[key] = value;
                }
            }
            else
            {
                flat[prefix + property.Name] = property.Value;
            }
        }

        return flat;
    }

    /// <summary>Flat config of 0.6.x. Must match migrateOld in docs/configurator/logic.js.</summary>
    private static Dictionary<string, JToken> MigrateOld(JObject old)
    {
        var made = new Dictionary<string, JToken>();
        void Copy(string from, string to)
        {
            if (old.TryGetValue(from, out JToken? value))
            {
                made[to] = value;
            }
        }

        double? Number(string key) => old[key]?.Type is JTokenType.Integer or JTokenType.Float ? (double)old[key]! : null;

        // 0.6.x took any number, e.g. a negative distance for no limit.
        void CopyWithin(string from, string to)
        {
            Copy(from, to);
            if (Number(from) is { } n)
            {
                made[to] = Math.Clamp(n, ConfigSchema.ByKey[to].Min, ConfigSchema.ByKey[to].Max);
            }
        }

        Copy("LivesPerGear", "Lives.PerGear");
        if (old["GhostNoClip"]?.Type == JTokenType.Boolean && (bool)old["GhostNoClip"]!)
        {
            // A ghost that passes through walls is what the new config calls a spectator.
            made["OutOfLives"] = "Spectator";
        }

        CopyWithin("GhostTetherRadius", "Place.Radius");
        // Neither existed in 0.6.x; an update must not change what players see.
        made["Ghost.Visible"] = "Nobody";
        made["Time.ShowTimer"] = false;
        if (Number("RitualRiftRange") <= 0)
        {
            // The only way to turn rituals off in 0.6.x.
            made["Ritual.Where"] = "Disabled";
        }
        else
        {
            // Rituals worked at rifts, which is no longer the default.
            made["Ritual.Where"] = "Rift";
            CopyWithin("RitualRiftRange", "Ritual.Range");
        }

        CopyWithin("RitualCooldownHours", "Ritual.CooldownHours");
        // Old percentages only lowered what the game gives (full health, 50% satiety); new ones set it exactly.
        if (Number("ReturnHealthPercent") is { } health and < 100)
        {
            made["Return.HealthPercent"] = Math.Max(1, health);
        }

        if (Number("ReturnSatietyPercent") is { } satiety and < 50)
        {
            made["Return.SatietyPercent"] = Math.Max(0, satiety);
        }

        // 0.6.x revived next to the caster unless the file said otherwise; the default is now elsewhere.
        made["Ritual.ReviveAt"] = old["RitualReviveAt"] is not { } reviveAt ? "Caster" : (string?)reviveAt == "DeathSpot" ? "Body" : reviveAt;

        int hour = (int)Math.Clamp(Number("NextDayResetHour") ?? 6, 0, 23);
        made["Time.Duration"] = (string?)old["ReturnMode"] switch
        {
            "Disabled" => "forever",
            "Hours" => Math.Clamp(Number("ReturnAfterHours") ?? 24, 0.01, 10000).ToString(CultureInfo.InvariantCulture) + "h",
            _ => $"next day {hour:00}:00",
        };

        // 0.6.x stored decimals ("24.0"); the new fields are whole numbers.
        foreach (string key in made.Keys.ToList())
        {
            if (ConfigSchema.ByKey[key].Type == "int" && made[key].Type == JTokenType.Float)
            {
                made[key] = (long)Math.Round((double)made[key], MidpointRounding.AwayFromZero);
            }
        }

        return made;
    }

    /// <summary>
    /// The file with a comment on every setting, in the server's language. Must match toFile in docs/configurator/logic.js.
    /// </summary>
    internal static string Format(IReadOnlyDictionary<string, JToken> values)
    {
        ConfigComments comments = ConfigComments.In(Lang.CurrentLocale);
        var text = new StringBuilder("{\n");
        void Comment(string indent, ConfigField f) => text.Append(indent).Append("// ").Append(comments.Fields[f.Key]).Append('\n');

        text.Append("  \"ConfigVersion\": ").Append(ConfigSchema.Version).Append(",\n");
        foreach (string line in comments.Preset)
        {
            text.Append("  // ").Append(line).Append('\n');
        }

        text.Append("  \"ApplyPreset\": \"\",\n");

        string[] blocks = ConfigSchema.Fields.Select(f => f.Key.Split('.')[0]).Distinct().ToArray();
        for (int b = 0; b < blocks.Length; b++)
        {
            string end = b < blocks.Length - 1 ? ",\n" : "\n";
            text.Append('\n');
            if (ConfigSchema.ByKey.TryGetValue(blocks[b], out ConfigField? single))
            {
                Comment("  ", single);
                text.Append("  ").Append(JsonConvert.ToString(single.Key)).Append(": ").Append(values[single.Key].ToString(Formatting.None)).Append(end);
                continue;
            }

            text.Append("  ").Append(JsonConvert.ToString(blocks[b])).Append(": {\n");
            ConfigField[] members = ConfigSchema.Fields.Where(f => f.Key.StartsWith(blocks[b] + ".", StringComparison.Ordinal)).ToArray();
            for (int i = 0; i < members.Length; i++)
            {
                Comment("    ", members[i]);
                text.Append("    ").Append(JsonConvert.ToString(members[i].Key[(blocks[b].Length + 1)..])).Append(": ")
                    .Append(values[members[i].Key].ToString(Formatting.None)).Append(i < members.Length - 1 ? ",\n" : "\n");
            }

            text.Append("  }").Append(end);
        }

        return text.Append("}\n").ToString();
    }

    /// <summary>What a configurator's code holds.</summary>
    public enum CodePart
    {
        /// <summary>Everything: what is not in it is at its default.</summary>
        All,

        /// <summary>Everything but the messages, which stay as they are.</summary>
        Settings,

        /// <summary>Only the messages in it; the rest stays as it is.</summary>
        Messages,
    }

    /// <summary>
    /// Reads a code made by the configurator (/rebirth import): plain base64 of the JSON, or "z" and the JSON squeezed with
    /// raw deflate. A long configuration comes as one code with the settings and some with messages; each says which it is.
    /// Administration settings in it are ignored. Returns null when the code cannot be read.
    /// </summary>
    public static Dictionary<string, JToken>? ReadCode(string code, IReadOnlyDictionary<string, JToken> current, List<string> problems, out CodePart part, out string[] messages)
    {
        part = CodePart.All;
        messages = [];
        JObject json;
        try
        {
            code = code.Trim();
            bool packed = code.StartsWith('z');
            string base64 = (packed ? code[1..] : code).Replace('-', '+').Replace('_', '/');
            base64 += new string('=', (4 - (base64.Length % 4)) % 4);
            byte[] bytes = Convert.FromBase64String(base64);
            if (packed)
            {
                using var inflate = new System.IO.Compression.DeflateStream(new MemoryStream(bytes), System.IO.Compression.CompressionMode.Decompress);
                using var unpacked = new MemoryStream();
                inflate.CopyTo(unpacked);
                bytes = unpacked.ToArray();
            }

            json = JObject.Parse(new UTF8Encoding(false, true).GetString(bytes));
        }
        catch (Exception e) when (e is FormatException or JsonException or ArgumentException or InvalidDataException)
        {
            return null;
        }

        // A code with fields of the wrong kind was not made by the configurator: it changes nothing, rather than taking an
        // unreadable list of settings for an empty one and putting everything back to the preset.
        if (json["part"] is not (null or JValue { Type: JTokenType.String }) || json["p"] is not (null or JValue { Type: JTokenType.String })
            || json["s"] is not (null or JObject))
        {
            return null;
        }

        part = (string?)json["part"] switch
        {
            null => CodePart.All,
            "settings" => CodePart.Settings,
            "messages" => CodePart.Messages,
            _ => (CodePart)(-1),
        };
        Dictionary<string, JToken> values;
        if (part == CodePart.Messages)
        {
            values = new Dictionary<string, JToken>(current);
        }
        else if (part is CodePart.All or CodePart.Settings && ConfigSchema.FindPreset((string?)json["p"] ?? "") is { } preset)
        {
            // A whole code describes the complete settings, so lives and messages not in it are at their defaults.
            values = ConfigSchema.Apply(preset, ConfigSchema.Defaults());
            bool keepMessages = part == CodePart.Settings;
            foreach (ConfigField field in ConfigSchema.Fields.Where(f => f.FileOnly || (keepMessages && f.IsMessage)))
            {
                values[field.Key] = current[field.Key];
            }
        }
        else
        {
            return null;
        }

        var named = new List<string>();
        foreach (JProperty property in (json["s"] as JObject ?? []).Properties())
        {
            if (!ConfigSchema.ByKey.TryGetValue(property.Name, out ConfigField? field))
            {
                problems.Add(property.Name + ": unknown setting, skipped");
            }
            else if ((part == CodePart.Messages && !field.IsMessage) || (part == CodePart.Settings && field.IsMessage))
            {
                // A code of one part changes only what that part is for.
                problems.Add(property.Name + ": does not belong in this part of the configuration, skipped");
            }
            else if (!field.FileOnly)
            {
                if (field.Validate(property.Value, out string allowed) is { } valid)
                {
                    values[field.Key] = valid;
                    if (part == CodePart.Messages)
                    {
                        named.Add(field.Key);
                    }
                }
                else
                {
                    problems.Add($"{field.Key}: not accepted, kept the default. Accepted: {allowed}");
                }
            }
        }

        messages = [.. named];
        return values;
    }
}
