using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows.Forms;

namespace RockstarRetryFixed
{
    internal static class Native
    {
        [StructLayout(LayoutKind.Sequential)]
        public struct POINT
        {
            public int X;
            public int Y;
        }

        [DllImport("user32.dll")]
        public static extern bool SetProcessDPIAware();

        [DllImport("user32.dll")]
        public static extern bool GetCursorPos(out POINT lpPoint);

        [DllImport("user32.dll")]
        public static extern IntPtr WindowFromPoint(POINT point);

        [DllImport("user32.dll")]
        public static extern IntPtr GetAncestor(IntPtr hwnd, uint flags);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int count);

        [DllImport("user32.dll")]
        public static extern short GetAsyncKeyState(int vKey);

        [DllImport("user32.dll")]
        public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, UIntPtr extraInfo);

        public const uint GA_ROOT = 2;
        public const uint MOUSEEVENTF_LEFTDOWN = 0x0002;
        public const uint MOUSEEVENTF_LEFTUP = 0x0004;
        public const int KEY_PRESSED = unchecked((int)0x8000);
    }

    internal static class KeyMap
    {
        private static readonly Dictionary<string, int> Codes =
            new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase)
            {
                { "F8", 0x77 }, { "F9", 0x78 }, { "F10", 0x79 },
                { "F11", 0x7A }, { "F12", 0x7B },
                { "Esc", 0x1B }, { "Escape", 0x1B },
                { "Pause", 0x13 }, { "Scroll_Lock", 0x91 }
            };

        public static int VirtualKey(string name)
        {
            int code;
            return Codes.TryGetValue(name ?? "", out code) ? code : 0;
        }
    }

    internal sealed class Settings
    {
        public int interval = 1000;
        public int cooldown_seconds = 180;
        public double threshold = 0.55;
        public string hotkey = "F9";
        public string kill_key = "Esc";
        public string launcher_title = "Rockstar Games Launcher";
        public int hover_ticks = 1;
        public int max_clicks = 0;
        public bool dry_run = false;
        public bool verbose = false;

        public static Settings Load(string path)
        {
            var settings = new Settings();
            if (!File.Exists(path))
                return settings;
            try
            {
                string json = File.ReadAllText(path);
                var values = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(json);
                foreach (var pair in values)
                {
                    string value = Convert.ToString(pair.Value, CultureInfo.InvariantCulture);
                    switch (pair.Key)
                    {
                        case "interval": settings.interval = int.Parse(value, CultureInfo.InvariantCulture); break;
                        case "cooldown_seconds": settings.cooldown_seconds = int.Parse(value, CultureInfo.InvariantCulture); break;
                        case "threshold": settings.threshold = double.Parse(value, CultureInfo.InvariantCulture); break;
                        case "hotkey": settings.hotkey = value; break;
                        case "kill_key": settings.kill_key = value; break;
                        case "launcher_title": settings.launcher_title = value; break;
                        case "hover_ticks": settings.hover_ticks = int.Parse(value, CultureInfo.InvariantCulture); break;
                        case "max_clicks": settings.max_clicks = int.Parse(value, CultureInfo.InvariantCulture); break;
                        case "dry_run": settings.dry_run = bool.Parse(value); break;
                        case "verbose": settings.verbose = bool.Parse(value); break;
                        default: throw new InvalidDataException("Unknown config key: " + pair.Key);
                    }
                }
            }
            catch (Exception ex)
            {
                throw new InvalidDataException("Could not read " + path + ": " + ex.Message, ex);
            }
            if (settings.threshold < 0 || settings.threshold > 1)
                throw new InvalidDataException("threshold must be between 0 and 1");
            if (KeyMap.VirtualKey(settings.hotkey) == 0)
                throw new InvalidDataException("Unsupported hotkey: " + settings.hotkey);
            if (KeyMap.VirtualKey(settings.kill_key) == 0)
                throw new InvalidDataException("Unsupported kill_key: " + settings.kill_key);
            return settings;
        }
    }

    internal static class Log
    {
        private static string _path;
        private static bool _verbose;

        public static void Init(string directory, bool verbose)
        {
            _path = Path.Combine(directory, "rockstar-retry.log");
            _verbose = verbose;
            File.AppendAllText(_path, Environment.NewLine + "=== " + DateTime.Now +
                " (v" + Program.Version + ") ===" + Environment.NewLine);
        }

        public static void Info(string message) { Write("INFO", message); }
        public static void Warn(string message) { Write("WARN", message); }

        public static void Debug(string message)
        {
            if (_verbose) Write("DEBUG", message);
        }

        private static void Write(string level, string message)
        {
            if (_path == null) return;
            try
            {
                File.AppendAllText(_path, DateTime.Now.ToString("s") + " " + level +
                    " " + message + Environment.NewLine);
            }
            catch
            {
                // Logging must never stop the helper.
            }
        }
    }

    internal sealed class RetryApp : Form
    {
        private readonly Settings _cfg;
        private readonly Label _status = new Label();
        private readonly Label _detail = new Label();
        private readonly Label _info = new Label();
        private readonly Button _toggle = new Button();
        private readonly Timer _timer = new Timer();

        private bool _enabled = true;
        private bool _hotkeyWasDown;
        private bool _killWasDown;
        private int _clicks;
        private int _hoverStreak;
        private DateTime _next = DateTime.MinValue;

        protected override bool ShowWithoutActivation { get { return true; } }

        protected override CreateParams CreateParams
        {
            get
            {
                CreateParams cp = base.CreateParams;
                cp.ExStyle |= 0x08000000; // WS_EX_NOACTIVATE
                return cp;
            }
        }

        public RetryApp(Settings cfg)
        {
            _cfg = cfg;
            Text = "Rockstar Retry";
            Size = new Size(310, 190);
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            MinimizeBox = false;
            TopMost = true;
            StartPosition = FormStartPosition.Manual;

            Rectangle area = Screen.PrimaryScreen.WorkingArea;
            Location = new Point(area.Right - 325, area.Top + 15);

            _status.SetBounds(10, 8, 275, 27);
            _status.TextAlign = ContentAlignment.MiddleCenter;
            _status.Font = new Font("Segoe UI", 11, FontStyle.Bold);
            Controls.Add(_status);

            _detail.SetBounds(10, 38, 275, 28);
            _detail.TextAlign = ContentAlignment.MiddleCenter;
            Controls.Add(_detail);

            _toggle.SetBounds(88, 72, 120, 26);
            _toggle.Click += Toggle_Click;
            Controls.Add(_toggle);

            _info.SetBounds(10, 108, 275, 20);
            _info.TextAlign = ContentAlignment.MiddleCenter;
            _info.Font = new Font("Segoe UI", 8);
            Controls.Add(_info);

            RefreshState();

            _timer.Interval = Math.Max(50, _cfg.interval);
            _timer.Tick += Timer_Tick;
            _timer.Start();
            FormClosed += RetryApp_FormClosed;

            Log.Info("Monitoring started (F9 toggles, " + _cfg.kill_key + " stops)");
        }

        private void RetryApp_FormClosed(object sender, FormClosedEventArgs e)
        {
            _timer.Stop();
            _timer.Dispose();
            Log.Info("Closed. Total clicks this session: " + _clicks);
        }

        private string IdleDetail()
        {
            return _cfg.dry_run ? "Dry run - hover over RETRY" : "Hover over Rockstar RETRY";
        }

        private void RefreshState()
        {
            _status.Text = _enabled ? "ON - Monitoring" : "OFF - Paused";
            _status.BackColor = _enabled ? Color.ForestGreen : Color.Firebrick;
            _status.ForeColor = Color.White;
            _toggle.Text = _enabled ? "Turn OFF" : "Turn ON";

            string detail = _detail.Text;
            if (!_enabled)
                detail = "Clicking stopped";
            else if (detail == "" || detail == "Hover over Rockstar RETRY" ||
                     detail == "Dry run - hover over RETRY" ||
                     detail == "Stopped by " + _cfg.kill_key ||
                     detail == "Limit reached - " + _clicks + " clicks")
                detail = IdleDetail();
            _detail.Text = detail;
            _info.Text = "Clicks: " + _clicks + (_cfg.dry_run ? "  |  DRY RUN" : "");
        }

        private void SetDetail(string text)
        {
            if (_detail.Text != text)
                _detail.Text = text;
            _info.Text = "Clicks: " + _clicks + (_cfg.dry_run ? "  |  DRY RUN" : "");
        }

        private void Toggle_Click(object sender, EventArgs e)
        {
            SetEnabled(!_enabled);
        }

        private void SetEnabled(bool value)
        {
            _enabled = value;
            Log.Info("Monitoring " + (value ? "enabled" : "disabled"));
            RefreshState();
        }

        private void Stop(string reason)
        {
            _enabled = false;
            RefreshState();
            SetDetail(reason);
            Log.Warn(reason);
        }

        private static bool IsKeyDown(int virtualKey)
        {
            return virtualKey != 0 &&
                   (Native.GetAsyncKeyState(virtualKey) & Native.KEY_PRESSED) != 0;
        }

        private void Timer_Tick(object sender, EventArgs e)
        {
            bool hotkey = IsKeyDown(KeyMap.VirtualKey(_cfg.hotkey));
            if (hotkey && !_hotkeyWasDown)
                SetEnabled(!_enabled);
            _hotkeyWasDown = hotkey;

            bool kill = IsKeyDown(KeyMap.VirtualKey(_cfg.kill_key));
            if (kill && !_killWasDown && _enabled)
                Stop("Stopped by " + _cfg.kill_key);
            _killWasDown = kill;

            if (!_enabled) return;

            try { Monitor(); }
            catch (Exception ex)
            {
                Log.Warn("Screen error " + ex.GetType().Name + ": " + ex.Message);
                SetDetail("Screen error: " + ex.GetType().Name);
            }
        }

        private bool IsLauncher(IntPtr hwnd)
        {
            var sb = new StringBuilder(512);
            if (Native.GetWindowText(hwnd, sb, sb.Capacity) == 0)
                return false;
            return sb.ToString().IndexOf(_cfg.launcher_title,
                StringComparison.OrdinalIgnoreCase) >= 0;
        }

        private static bool IsYellow(int r, int g, int b)
        {
            return r >= 185 && g >= 105 && g <= 240 && b <= 110 && r > g;
        }

        private double YellowRatio(Native.POINT point)
        {
            const int w = 24, h = 16, step = 2;
            Rectangle screen = SystemInformation.VirtualScreen;
            int sx = Math.Max(screen.X, Math.Min(point.X - w / 2, screen.Right - w));
            int sy = Math.Max(screen.Y, Math.Min(point.Y - h / 2, screen.Bottom - h));

            using (var bmp = new Bitmap(w, h))
            using (var graphics = Graphics.FromImage(bmp))
            {
                graphics.CopyFromScreen(sx, sy, 0, 0, bmp.Size);
                int total = 0, yellow = 0;
                for (int y = 0; y < h; y += step)
                {
                    for (int x = 0; x < w; x += step)
                    {
                        Color c = bmp.GetPixel(x, y);
                        total++;
                        if (IsYellow(c.R, c.G, c.B)) yellow++;
                    }
                }
                Log.Debug("yellow " + (total == 0 ? 0 : (int)(100.0 * yellow / total)) +
                          "% of " + total + " pixels");
                return total == 0 ? 0 : yellow / (double)total;
            }
        }

        private void Monitor()
        {
            Native.POINT point;
            Native.GetCursorPos(out point);
            IntPtr root = Native.GetAncestor(Native.WindowFromPoint(point), Native.GA_ROOT);
            if (!IsLauncher(root))
            {
                _hoverStreak = 0;
                SetDetail(IdleDetail());
                return;
            }

            double ratio = YellowRatio(point);
            DateTime now = DateTime.UtcNow;
            if (now < _next)
            {
                int seconds = (int)Math.Ceiling((_next - now).TotalSeconds);
                _hoverStreak = 0;
                SetDetail("Next click in " + seconds + " s");
                return;
            }

            if (ratio < _cfg.threshold)
            {
                _hoverStreak = 0;
                SetDetail("Yellow: " + (int)(ratio * 100) + "% - waiting");
                return;
            }

            _hoverStreak++;
            if (_hoverStreak < Math.Max(1, _cfg.hover_ticks))
            {
                SetDetail("Yellow: " + (int)(ratio * 100) + "% - confirming " +
                          _hoverStreak + "/" + Math.Max(1, _cfg.hover_ticks));
                return;
            }

            Native.POINT point2;
            Native.GetCursorPos(out point2);
            IntPtr root2 = Native.GetAncestor(Native.WindowFromPoint(point2), Native.GA_ROOT);
            if (point2.X != point.X || point2.Y != point.Y || root2 != root)
            {
                Log.Debug("Pointer moved or window changed; skipping click");
                _hoverStreak = 0;
                return;
            }

            if (_cfg.max_clicks > 0 && _clicks >= _cfg.max_clicks)
            {
                Stop("Limit reached - " + _clicks + " clicks");
                return;
            }

            _clicks++;
            _next = DateTime.UtcNow.AddSeconds(_cfg.cooldown_seconds);
            if (_cfg.dry_run)
            {
                Log.Info("[DRY RUN] would click #" + _clicks + " (" +
                         (int)(ratio * 100) + "% yellow)");
                SetDetail("Dry run - would click (" + _clicks + ")");
            }
            else
            {
                Native.mouse_event(Native.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, UIntPtr.Zero);
                Native.mouse_event(Native.MOUSEEVENTF_LEFTUP, 0, 0, 0, UIntPtr.Zero);
                Log.Info("Clicked #" + _clicks + " (" + (int)(ratio * 100) + "% yellow)");
                SetDetail("Clicked - " + _cfg.cooldown_seconds + " s cooldown");
            }
            _hoverStreak = 0;
        }
    }

    internal static class Program
    {
        public const string Version = "1.2.0";

        [STAThread]
        private static void Main(string[] args)
        {
            Native.SetProcessDPIAware();
            string directory = AppDomain.CurrentDomain.BaseDirectory;
            string configPath = Path.Combine(directory, "config.json");
            bool showVersion = false;

            try
            {
                for (int i = 0; i < args.Length; i++)
                {
                    switch (args[i].ToLowerInvariant())
                    {
                        case "--config": configPath = Value(args, ref i); break;
                        case "--dry-run": Override.DryRun = true; break;
                        case "--verbose": Override.Verbose = true; break;
                        case "--version": showVersion = true; break;
                        case "--interval": Override.Interval = int.Parse(Value(args, ref i), CultureInfo.InvariantCulture); break;
                        case "--cooldown": Override.Cooldown = int.Parse(Value(args, ref i), CultureInfo.InvariantCulture); break;
                        case "--threshold":
                            Override.Threshold = double.Parse(Value(args, ref i), CultureInfo.InvariantCulture);
                            break;
                        case "--hotkey": Override.Hotkey = Value(args, ref i); break;
                        case "--kill-key": Override.KillKey = Value(args, ref i); break;
                        case "--launcher-title": Override.LauncherTitle = Value(args, ref i); break;
                        case "--hover-ticks": Override.HoverTicks = int.Parse(Value(args, ref i), CultureInfo.InvariantCulture); break;
                        case "--max-clicks": Override.MaxClicks = int.Parse(Value(args, ref i), CultureInfo.InvariantCulture); break;
                        default: throw new ArgumentException("Unknown option: " + args[i]);
                    }
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("Invalid argument: " + ex.Message, "Rockstar Retry",
                    MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }

            Settings cfg;
            try { cfg = Settings.Load(configPath); }
            catch (Exception ex)
            {
                MessageBox.Show(ex.Message, "Rockstar Retry", MessageBoxButtons.OK,
                    MessageBoxIcon.Error);
                return;
            }

            if (Override.Interval.HasValue) cfg.interval = Override.Interval.Value;
            if (Override.Cooldown.HasValue) cfg.cooldown_seconds = Override.Cooldown.Value;
            if (Override.Threshold.HasValue) cfg.threshold = Override.Threshold.Value;
            if (Override.Hotkey != null) cfg.hotkey = Override.Hotkey;
            if (Override.KillKey != null) cfg.kill_key = Override.KillKey;
            if (Override.LauncherTitle != null) cfg.launcher_title = Override.LauncherTitle;
            if (Override.HoverTicks.HasValue) cfg.hover_ticks = Override.HoverTicks.Value;
            if (Override.MaxClicks.HasValue) cfg.max_clicks = Override.MaxClicks.Value;
            if (Override.DryRun) cfg.dry_run = true;
            if (Override.Verbose) cfg.verbose = true;

            try { Log.Init(directory, cfg.verbose); }
            catch { /* without logging the app still works */ }

            if (showVersion)
            {
                MessageBox.Show("RockstarRetryFixed v" + Version, "Rockstar Retry");
                return;
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new RetryApp(cfg));
        }

        private static string Value(string[] args, ref int index)
        {
            if (++index >= args.Length)
                throw new ArgumentException("Missing value for " + args[index - 1]);
            return args[index];
        }

        private static class Override
        {
            public static bool DryRun;
            public static bool Verbose;
            public static int? Interval;
            public static int? Cooldown;
            public static double? Threshold;
            public static string Hotkey;
            public static string KillKey;
            public static string LauncherTitle;
            public static int? HoverTicks;
            public static int? MaxClicks;
        }
    }
}
