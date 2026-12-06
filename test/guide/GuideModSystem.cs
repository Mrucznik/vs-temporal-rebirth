using System.Net;
using Newtonsoft.Json;
using Vintagestory.API.Client;
using Vintagestory.API.Common;
using Vintagestory.API.Config;

namespace TemporalRebirth.Guide;

/// <summary>
/// For manual test sessions: test/scenes/play.py writes the step the tester is on into <c>guide/step.json</c> in this
/// client's data folder; this shows it in the corner of the screen. F9 says the step is done, F10 hides the box, and the
/// chat commands .ok, .bug, .idea and .n send notes. Everything the tester sends is appended to <c>guide/replies.jsonl</c>,
/// which play.py reads. Files, not packets: the server and its bots never know about it.
/// </summary>
public sealed class GuideModSystem : ModSystem
{
    private ICoreClientAPI capi = null!;
    private GuideHud? hud;
    private string dir = "";
    private DateTime seen = DateTime.MinValue;
    private Step? step;

    public override bool ShouldLoad(EnumAppSide side) => side == EnumAppSide.Client;

    public override void StartClientSide(ICoreClientAPI api)
    {
        capi = api;
        dir = Path.Combine(GamePaths.DataPath, "guide");
        Directory.CreateDirectory(dir);

        api.Input.RegisterHotKey("trtguide-next", "Test guide: step done", GlKeys.F9, HotkeyType.GUIOrOtherControls);
        api.Input.SetHotKeyHandler("trtguide-next", _ => Next());
        api.Input.RegisterHotKey("trtguide-next2", "Test guide: step done (second key)", GlKeys.End, HotkeyType.GUIOrOtherControls);
        api.Input.SetHotKeyHandler("trtguide-next2", _ => Next());
        api.Input.RegisterHotKey("trtguide-toggle", "Test guide: show or hide", GlKeys.F10, HotkeyType.GUIOrOtherControls);
        api.Input.SetHotKeyHandler("trtguide-toggle", _ => Toggle());

        api.ChatCommands.Create("d").WithDescription("Test guide: step done (same as F9)")
            .HandleWith(_ => Next() ? TextCommandResult.Success("Step done.") : TextCommandResult.Error("No step is waiting."));

        foreach (var (name, kind, about) in new[]
                 {
                     ("ok", "ok", "Test guide: this step works as described"),
                     ("bug", "bug", "Test guide: something is wrong"),
                     ("idea", "idea", "Test guide: an idea, not a bug"),
                     ("n", "note", "Test guide: a note"),
                 })
        {
            api.ChatCommands.Create(name).WithDescription(about).WithArgs(api.ChatCommands.Parsers.OptionalAll("text"))
                .HandleWith(args => Send(kind, args[0] as string ?? ""));
        }

        api.Event.RegisterGameTickListener(_ => Poll(), 300);
    }

    private void Poll()
    {
        string file = Path.Combine(dir, "step.json");
        if (!File.Exists(file))
        {
            if (step != null)
            {
                step = null;
                hud?.TryClose();
            }

            return;
        }

        DateTime written = File.GetLastWriteTimeUtc(file);
        if (written == seen)
        {
            return;
        }

        seen = written;
        try
        {
            step = JsonConvert.DeserializeObject<Step>(File.ReadAllText(file));
        }
        catch (Exception)
        {
            return; // caught mid-write; the next poll reads it whole
        }

        if (step == null)
        {
            return;
        }

        hud ??= new GuideHud(capi);
        hud.Show(Render(step));
        if (step.Kind is "do" or "shot" or "cue")
        {
            capi.Gui.PlaySound("tick", false, 0.6f);
        }
    }

    private bool Next()
    {
        capi.Logger.Notification("[trtguide] done pressed, step {0} {1}", step?.Number ?? -1, step?.Kind ?? "none");
        if (step is not { Kind: "do" or "shot" or "cue" })
        {
            return false;
        }

        Write(new Reply { Id = step.Id, Kind = "next" });
        step.Kind = "sent";
        hud?.Show(Render(step));
        return true;
    }

    private bool Toggle()
    {
        if (hud == null || step == null)
        {
            return false;
        }

        if (hud.IsOpened())
        {
            hud.TryClose();
        }
        else
        {
            hud.Show(Render(step));
        }

        return true;
    }

    private TextCommandResult Send(string kind, string text)
    {
        if (kind != "ok" && text.Length == 0)
        {
            return TextCommandResult.Error("Write what you saw: ." + (kind == "note" ? "n" : kind) + " <text>");
        }

        Write(new Reply { Id = step?.Id ?? 0, Kind = kind, Text = text });
        return TextCommandResult.Success("Noted (" + kind + (step != null ? ", " + step.Scene + " step " + step.Number : "") + ").");
    }

    private void Write(Reply reply)
    {
        reply.Time = DateTime.Now.ToString("HH:mm:ss");
        File.AppendAllText(Path.Combine(dir, "replies.jsonl"), JsonConvert.SerializeObject(reply) + "\n");
    }

    private static string Render(Step s)
    {
        string E(string t) => WebUtility.HtmlEncode(t);
        var lines = new List<string>
        {
            $"<font color=\"#c8a26a\"><strong>{E(s.Scene)}</strong>  {E(s.About)}</font>",
        };
        string head = s.Kind switch
        {
            "do" => $"Step {s.Number}: do",
            "shot" => $"Step {s.Number}: look",
            "cue" => $"Step {s.Number}: get ready, it happens 3 s after F9",
            "sent" => $"Step {s.Number}: sent, the server goes on…",
            "wait" => "The server is preparing the next step…",
            "done" => "All scenes done.",
            _ => "",
        };
        if (head.Length > 0)
        {
            lines.Add($"<strong>{E(head)}</strong>");
        }

        if (s.Text.Length > 0)
        {
            lines.Add(E(s.Text));
        }

        if (s.Keys.Length > 0)
        {
            lines.Add($"<font color=\"#9fb7d0\">Keys: {E(s.Keys)}</font>");
        }

        foreach (string note in s.Notes)
        {
            lines.Add($"<font color=\"#a8c79a\">{E(note)}</font>");
        }

        lines.Add("<font color=\"#888888\">End, F9 or .d: done · F10 hide · .ok · .bug text · .idea text · .n text</font>");
        return string.Join("<br>", lines);
    }

    public override void Dispose() => hud?.Dispose();

    private sealed class Step
    {
        public long Id { get; set; }
        public string Scene { get; set; } = "";
        public string About { get; set; } = "";
        public int Number { get; set; }
        public string Kind { get; set; } = "";
        public string Text { get; set; } = "";
        public string Keys { get; set; } = "";
        public List<string> Notes { get; set; } = new();
    }

    private sealed class Reply
    {
        public long Id { get; set; }
        public string Kind { get; set; } = "";
        public string Text { get; set; } = "";
        public string Time { get; set; } = "";
    }
}

/// <summary>The box in the top left corner (the minimap is on the right): never takes the mouse or the keys.</summary>
internal sealed class GuideHud(ICoreClientAPI capi) : HudElement(capi)
{
    private const double Width = 420;

    public override bool Focusable => false;
    public override bool ShouldReceiveKeyboardEvents() => false;
    public override bool ShouldReceiveMouseEvents() => false;

    public void Show(string vtml)
    {
        ElementBounds dialog = ElementStdBounds.AutosizedMainDialog.WithAlignment(EnumDialogArea.LeftTop).WithFixedAlignmentOffset(12, 12);
        ElementBounds text = ElementBounds.Fixed(0, 0, Width, 40);
        ElementBounds background = ElementBounds.Fill.WithFixedPadding(GuiStyle.ElementToDialogPadding / 2);
        background.BothSizing = ElementSizing.FitToChildren;
        background.WithChildren(text);
        SingleComposer?.Dispose();
        SingleComposer = capi.Gui.CreateCompo("trtguide", dialog)
            .AddGameOverlay(background, new[] { 0.0, 0.0, 0.0, 0.55 })
            .BeginChildElements(background)
            .AddRichtext(vtml, CairoFont.WhiteSmallText(), text, "text")
            .EndChildElements()
            .Compose();
        if (!IsOpened())
        {
            TryOpen();
        }
    }
}
