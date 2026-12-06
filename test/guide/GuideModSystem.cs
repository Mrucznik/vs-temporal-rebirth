using Newtonsoft.Json;
using Vintagestory.API.Client;
using Vintagestory.API.Common;
using Vintagestory.API.Config;

namespace TemporalRebirth.Guide;

/// <summary>
/// For manual test sessions: test/scenes/play.py writes the step the tester is on into <c>guide/step.json</c> in this
/// client's data folder; this shows it in the top left corner. End (or F9, or .d) says the step is done, Home reports a
/// problem with a screenshot and a short text, F10 hides the box; .ok, .bug, .idea and .n send notes, .skip leaves the
/// scene, .redo starts it again. Everything the tester sends is appended to <c>guide/replies.jsonl</c>, which play.py
/// reads. Files, not packets: the server and its bots never know about it.
/// </summary>
public sealed class GuideModSystem : ModSystem
{
    private ICoreClientAPI capi = null!;
    private GuideHud? hud;
    private ReportDialog? report;
    private string dir = "";
    private DateTime seen = DateTime.MinValue;
    private Step? step;

    public override bool ShouldLoad(EnumAppSide side) => side == EnumAppSide.Client;

    public override void StartClientSide(ICoreClientAPI api)
    {
        capi = api;
        dir = Path.Combine(GamePaths.DataPath, "guide");
        Directory.CreateDirectory(Path.Combine(dir, "shots"));

        Key("next", "step done", GlKeys.End, Next);
        // F9 sent by xdotool never reached the game; kept for real keyboards.
        Key("next2", "step done (second key)", GlKeys.F9, Next);
        Key("report", "report a problem (screenshot + text)", GlKeys.Home, Report);
        Key("toggle", "show or hide", GlKeys.F10, Toggle);

        api.ChatCommands.Create("d").WithDescription("Test guide: step done (same as End)")
            .HandleWith(_ => Next() ? TextCommandResult.Success("Step done.") : TextCommandResult.Error("No step is waiting."));
        api.ChatCommands.Create("skip").WithDescription("Test guide: leave this scene, go to the next one")
            .HandleWith(_ => Control("skip", "Skipping the scene."));
        api.ChatCommands.Create("redo").WithDescription("Test guide: start this scene again from the beginning")
            .HandleWith(_ => Control("redo", "Starting the scene again."));

        foreach (var (name, kind, about) in new[]
                 {
                     ("ok", "ok", "Test guide: this step works as described"),
                     ("bug", "bug", "Test guide: something is wrong (with a screenshot)"),
                     ("idea", "idea", "Test guide: an idea, not a bug"),
                     ("n", "note", "Test guide: a note"),
                 })
        {
            api.ChatCommands.Create(name).WithDescription(about).WithArgs(api.ChatCommands.Parsers.OptionalAll("text"))
                .HandleWith(args => Send(kind, args[0] as string ?? ""));
        }

        api.Event.RegisterGameTickListener(_ => Poll(), 300);
    }

    private void Key(string code, string about, GlKeys key, Func<bool> handler)
    {
        capi.Input.RegisterHotKey("trtguide-" + code, "Test guide: " + about, key, HotkeyType.GUIOrOtherControls);
        capi.Input.SetHotKeyHandler("trtguide-" + code, _ => handler());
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

    /// <summary>The screen as it is now (before the dialog covers it), then a box for a few words; Enter sends, Esc drops.</summary>
    private bool Report()
    {
        if (report?.IsOpened() == true)
        {
            return true;
        }

        string? shot = Screenshot();
        long id = step?.Id ?? 0;
        report = new ReportDialog(capi, text => Write(new Reply { Id = id, Kind = "bug", Text = text, Shot = shot ?? "" }),
            () => { if (shot != null) File.Delete(shot); });
        report.TryOpen();
        return true;
    }

    private TextCommandResult Control(string kind, string said)
    {
        if (step == null)
        {
            return TextCommandResult.Error("No scene is running.");
        }

        Write(new Reply { Id = step.Id, Kind = kind });
        return TextCommandResult.Success(said);
    }

    private TextCommandResult Send(string kind, string text)
    {
        if (kind is "idea" or "note" && text.Length == 0)
        {
            return TextCommandResult.Error("Write it after the command: ." + (kind == "note" ? "n" : kind) + " <text>");
        }

        string? shot = kind == "bug" ? Screenshot() : null;
        Write(new Reply { Id = step?.Id ?? 0, Kind = kind, Text = text, Shot = shot ?? "" });
        return TextCommandResult.Success("Noted (" + kind + (step != null ? ", " + step.Scene + " step " + step.Number : "") + ").");
    }

    private string? Screenshot()
    {
        try
        {
            string file = Path.Combine(dir, "shots", DateTime.Now.ToString("HHmmss-fff") + ".png");
            using BitmapRef bitmap = capi.Render.GrabScreenshot(capi.Render.FrameWidth, capi.Render.FrameHeight, false, true);
            bitmap.Save(file);
            return file;
        }
        catch (Exception e)
        {
            capi.Logger.Warning("[trtguide] no screenshot: {0}", e.Message);
            return null;
        }
    }

    private void Write(Reply reply)
    {
        reply.Time = DateTime.Now.ToString("HH:mm:ss");
        File.AppendAllText(Path.Combine(dir, "replies.jsonl"), JsonConvert.SerializeObject(reply) + "\n");
    }

    private static string Render(Step s)
    {
        // Only what VTML would read as markup: an encoded "·" or "✓" (&#183;) is shown as is.
        string E(string t) => t.Replace("&", "&amp;").Replace("<", "&lt;").Replace(">", "&gt;");
        var lines = new List<string>();
        string progress = (s.SceneCount > 0 ? $"scene {s.SceneIndex}/{s.SceneCount}" : "")
            + (s.Number > 0 ? (s.Total > 0 ? $" · step {s.Number}/{s.Total}" : $" · step {s.Number}") : "");
        lines.Add($"<font color=\"#c8a26a\"><strong>{E(s.Scene)}</strong>  {E(s.About)}</font>");
        if (progress.Trim(' ', '·').Length > 0)
        {
            lines.Add($"<font color=\"#888888\">{E(progress.Trim(' ', '·'))}</font>");
        }

        string head = s.Kind switch
        {
            "do" => "Do",
            "shot" => "Look",
            "cue" => "Get ready: it happens 3 s after End",
            "sent" => "Sent, the server goes on…",
            "wait" => "The server is preparing the next step…",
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
            string color = note.StartsWith("✓") ? "#7fd07f" : note.StartsWith("✗") ? "#ff7a6a" : "#a8c79a";
            lines.Add($"<font color=\"{color}\">{E(note)}</font>");
        }

        lines.Add("<font color=\"#888888\">End: done · Home: report a problem · F10: hide<br>.ok · .idea text · .n text · .skip · .redo</font>");
        return string.Join("<br>", lines);
    }

    public override void Dispose()
    {
        hud?.Dispose();
        report?.Dispose();
    }

    private sealed class Step
    {
        public long Id { get; set; }
        public string Scene { get; set; } = "";
        public string About { get; set; } = "";
        public int Number { get; set; }
        public int Total { get; set; }
        public int SceneIndex { get; set; }
        public int SceneCount { get; set; }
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
        public string Shot { get; set; } = "";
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

/// <summary>A one-line box for what went wrong; the screenshot is already taken. Enter sends (also empty), Esc drops it.</summary>
internal sealed class ReportDialog : GuiDialog
{
    private readonly Action<string> send;
    private readonly Action drop;
    private bool sent;

    public ReportDialog(ICoreClientAPI capi, Action<string> send, Action drop) : base(capi)
    {
        this.send = send;
        this.drop = drop;
        ElementBounds input = ElementBounds.Fixed(0, 30, 500, 30);
        ElementBounds hint = ElementBounds.Fixed(0, 70, 500, 20);
        ElementBounds background = ElementBounds.Fill.WithFixedPadding(GuiStyle.ElementToDialogPadding);
        background.BothSizing = ElementSizing.FitToChildren;
        background.WithChildren(input, hint);
        SingleComposer = capi.Gui.CreateCompo("trtguide-report", ElementStdBounds.AutosizedMainDialog.WithAlignment(EnumDialogArea.CenterMiddle))
            .AddShadedDialogBG(background)
            .AddDialogTitleBar("What is wrong? (screenshot taken)", () => TryClose())
            .BeginChildElements(background)
            .AddTextInput(input, null, CairoFont.TextInput(), "text")
            .AddStaticText("Enter sends, also without text · Esc drops the report", CairoFont.WhiteDetailText(), hint)
            .EndChildElements()
            .Compose();
    }

    public override string ToggleKeyCombinationCode => "";

    public override void OnGuiOpened()
    {
        base.OnGuiOpened();
        SingleComposer.FocusElement(SingleComposer.GetTextInput("text").TabIndex);
    }

    public override void OnKeyDown(KeyEvent args)
    {
        if (args.KeyCode is (int)GlKeys.Enter or (int)GlKeys.KeypadEnter)
        {
            sent = true;
            send(SingleComposer.GetTextInput("text").GetText());
            TryClose();
            args.Handled = true;
            return;
        }

        base.OnKeyDown(args);
    }

    public override void OnGuiClosed()
    {
        base.OnGuiClosed();
        if (!sent)
        {
            drop();
        }
    }
}
