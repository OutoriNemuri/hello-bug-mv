using System;
using System.Collections.Concurrent;
using System.IO;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using OpenUtau.Classic;
using OpenUtau.Core;
using OpenUtau.Core.Format;
using OpenUtau.Core.Render;
using OpenUtau.Core.SignalChain;
using OpenUtau.Core.Ustx;
using Serilog;

namespace RenderVocal {

    sealed class PumpContext : SynchronizationContext {
        readonly BlockingCollection<Action> queue = new BlockingCollection<Action>();
        public override void Post(SendOrPostCallback d, object state) {
            try { queue.Add(() => d(state)); } catch (InvalidOperationException) { }
        }
        public override void Send(SendOrPostCallback d, object state) => d(state);
        public void RunOnCurrentThread() {
            foreach (var action in queue.GetConsumingEnumerable()) {
                action();
            }
        }
        public void Complete() { queue.CompleteAdding(); }
    }

    static class Program {
        static readonly object logLock = new object();
        static PumpContext pump;

        static int Main(string[] args) {
            if (args.Length < 2) {
                Console.Error.WriteLine("usage: RenderVocal <in.ustx> <out.wav> [--start-tick N] [--end-tick N]");
                return 2;
            }
            string ustxPath = Path.GetFullPath(args[0]);
            string outPath = Path.GetFullPath(args[1]);
            int startTick = ArgInt(args, "--start-tick", 0);
            int endTick = ArgInt(args, "--end-tick", -1);

            System.Runtime.Loader.AssemblyLoadContext.Default.Resolving += (actx, name) => {
                string candidate = Path.Combine(AppContext.BaseDirectory, name.Name + ".dll");
                if (File.Exists(candidate)) {
                    try { return actx.LoadFromAssemblyPath(candidate); } catch (Exception e) { Console.Error.WriteLine("resolve fail " + name.Name + ": " + e.Message); }
                }
                return null;
            };
            System.Runtime.InteropServices.NativeLibrary.SetDllImportResolver(typeof(Program).Assembly, (name, asm, path) => {
                string candidate = Path.Combine(AppContext.BaseDirectory, name + ".dll");
                return File.Exists(candidate) ? System.Runtime.InteropServices.NativeLibrary.Load(candidate) : IntPtr.Zero;
            });
            Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);

            string logDir = Path.Combine(Path.GetTempPath(), "render_vocal_logs");
            Directory.CreateDirectory(logDir);
            Log.Logger = new LoggerConfiguration()
                .MinimumLevel.Debug()
                .WriteTo.Console()
                .WriteTo.File(Path.Combine(logDir, "render.txt"))
                .CreateLogger();

            var ctx = new PumpContext();
            pump = ctx;
            SynchronizationContext.SetSynchronizationContext(ctx);
            var sched = TaskScheduler.FromCurrentSynchronizationContext();
            int exitCode = 0;

            ctx.Post(async _ => {
                try {
                    exitCode = await WorkAsync(ustxPath, outPath, startTick, endTick, sched);
                } catch (Exception e) {
                    Log.Error(e, "Render failed.");
                    Console.Error.WriteLine("RENDER FAILED: " + e);
                    exitCode = 1;
                } finally {
                    ctx.Complete();
                }
            }, null);

            ctx.RunOnCurrentThread();
            Log.Information("Exit code {0}", exitCode);
            Log.CloseAndFlush();
            return exitCode;
        }

        static int ArgInt(string[] args, string name, int def) {
            for (int i = 0; i < args.Length - 1; i++) {
                if (args[i] == name) { return int.Parse(args[i + 1]); }
            }
            return def;
        }

        static async Task<int> WorkAsync(string ustxPath, string outPath, int startTick, int endTick, TaskScheduler sched) {
            Log.Information("Data path = {0}", PathManager.Inst.DataPath);
            Log.Information("Singers path = {0}", PathManager.Inst.SingersPath);

            DocManager.Inst.PostOnUIThread = action => pump.Post(_ => action(), null);
            DocManager.Inst.Initialize(Thread.CurrentThread, sched);
            SingerManager.Inst.Initialize();
            ToolsManager.Inst.Initialize();
            Log.Information("Resamplers: {0} [{1}] / Wavtools: {2} [{3}]",
                ToolsManager.Inst.Resamplers.Count, string.Join(", ", ToolsManager.Inst.Resamplers),
                ToolsManager.Inst.Wavtools.Count, string.Join(", ", ToolsManager.Inst.Wavtools));
            Log.Information("Singers found: {0}", SingerManager.Inst.Singers.Count);
            foreach (var s in SingerManager.Inst.Singers.Values) {
                Log.Information("  singer id={0} name={1} found={2}", s.Id, s.Name, s.Found);
            }
            if (SingerManager.Inst.Singers.Count == 0) {
                throw new Exception("No singers found. Check PathManager DataPath / SingersPath.");
            }

            var project = Ustx.Load(ustxPath);
            DocManager.Inst.ExecuteCmd(new LoadProjectNotification(project));
            Log.Information("Project loaded: tracks={0} parts={1} bpm={2}", project.tracks.Count, project.parts.Count, project.bpm);
            foreach (var track in project.tracks) {
                Log.Information("  track {0}: singer={1} phonemizer={2} renderer={3} muted={4}",
                    track.TrackNo, track.Singer?.Name ?? "null", track.Phonemizer?.ToString(),
                    track.RendererSettings?.renderer, track.Muted);
            }
            if (project.tracks.Count == 0) {
                throw new Exception("Project has no tracks.");
            }

            var voiceParts = 0;
            foreach (var p in project.parts) {
                if (p is UVoicePart vp) {
                    voiceParts++;
                    Log.Information("  part {0} notes={1} pos={2} dur={3}", vp.name, vp.notes.Count, vp.position, vp.duration);
                }
            }
            Log.Information("Voice parts: {0}", voiceParts);

            // Wait for PhraseSourceBuilder to finish building renderPhrases for every voice part.
            var swBuild = System.Diagnostics.Stopwatch.StartNew();
            bool allReady = false;
            int waited = 0;
            while (!allReady && swBuild.Elapsed.TotalSeconds < 180) {
                allReady = true;
                foreach (var p in project.parts) {
                    if (!(p is UVoicePart)) continue;
                    var f = p.GetType().GetField("renderPhrases", System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);
                    var list = f?.GetValue(p) as System.Collections.IList;
                    if (list == null || list.Count == 0) { allReady = false; break; }
                }
                if (allReady) break;
                await Task.Delay(500);
                if (++waited % 10 == 0) Log.Information("  waiting for phrases... {0:0.0}s", swBuild.Elapsed.TotalSeconds);
            }
            Log.Information("Phrase build wait: {0:0.00}s, allReady={1}", swBuild.Elapsed.TotalSeconds, allReady);
            if (!allReady) throw new Exception("Phrase build timed out.");
            var sw = System.Diagnostics.Stopwatch.StartNew();
            Log.Information("Rendering + exporting to {0} ...", outPath);
            await PlaybackManager.Inst.RenderMixdown(project, outPath);
            sw.Stop();
            Log.Information("Export finished in {0:0.0}s", sw.Elapsed.TotalSeconds);
            if (!File.Exists(outPath)) {
                throw new Exception("Export produced no file.");
            }
            var fi = new FileInfo(outPath);
            Log.Information("Wrote {0} ({1:N0} bytes, {2:0.0}s of audio @16bit/44.1k stereo)", outPath, fi.Length, (fi.Length - 44) / 4.0 / 44100);
            return 0;
        }

        sealed class ExportShim : ISignalSource {
            readonly ISignalSource src;
            int position;
            public ExportShim(ISignalSource src) { this.src = src; }
            public bool IsReady(int p, int c) => src.IsReady(position, c);
            public int Mix(int p, float[] buffer, int index, int count) {
                int pos = src.Mix(position, buffer, index, count);
                int n = Math.Max(0, pos - position);
                position = pos;
                return n;
            }
        }

        static void WriteFloatWav(string path, ISignalSource source, int sampleRate, int channels) {
            var shim = new ExportShim(source);
            var buffer = new float[channels * sampleRate]; // 1 second
            long totalFrames = 0;
            using (var fs = File.Create(path)) {
                using (var bw = new BinaryWriter(fs, Encoding.ASCII, true)) {
                    bw.Write(Encoding.ASCII.GetBytes("RIFF"));
                    bw.Write(0); // patch later
                    bw.Write(Encoding.ASCII.GetBytes("WAVE"));
                    bw.Write(Encoding.ASCII.GetBytes("fmt "));
                    bw.Write(16);
                    bw.Write((short)3); // IEEE float
                    bw.Write((short)channels);
                    bw.Write(sampleRate);
                    bw.Write(sampleRate * channels * 4);
                    bw.Write((short)(channels * 4));
                    bw.Write((short)32);
                    bw.Write(Encoding.ASCII.GetBytes("data"));
                    long dataSizePos = fs.Position;
                    bw.Write(0); // patch later

                    int empty = 0;
                    while (true) {
                        Array.Clear(buffer, 0, buffer.Length);
                        int readStart = 0;
                        while (!shim.IsReady(0, buffer.Length)) {
                            Thread.Sleep(50);
                            if (++empty > 6000) { throw new Exception("Sources never became ready for export."); }
                        }
                        int n = shim.Mix(0, buffer, 0, buffer.Length);
                        if (n <= 0) { break; }
                        for (int i = 0; i < n; i++) { bw.Write(buffer[i]); }
                        totalFrames += n / channels;
                        if (n < buffer.Length) { break; }
                    }
                    bw.Flush();
                    long end = fs.Position;
                    fs.Position = 4;
                    bw.Write((int)(end - 8));
                    fs.Position = dataSizePos;
                    bw.Write((int)(totalFrames * channels * 4));
                    bw.Flush();
                }
            }
            Log.Information("Total frames: {0} ({1:0.000}s)", totalFrames, totalFrames / (double)sampleRate);
        }
    }
}