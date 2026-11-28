r"""mixer.py - track bus, sends, sidechain ducking and master chain.

Signal flow
-----------
    track:  notes -> EQ -> fader -> sidechain duck -> pan -> dry bus
                                                    \-> reverb send
                                                    \-> delay send
    master: dry + reverb return + delay return -> EQ -> compressor
            -> stereo width / bass mono -> [loudness drive] -> limiter
            -> peak normalise

Buffers are float32 so a 128 bar (8.8 M sample) session fits in RAM; the
per-track path is streamed (each track buffer is freed after it is mixed) and
long convolutions go through dsp.ola_convolve.
"""
from __future__ import annotations

import numpy as np

import dsp
from dsp import SR, db_to_lin, to_mono


class Track:
    """One mixer channel with its own buffer, insert EQ and sends."""

    def __init__(self, name, nframes, sr=SR, level_db=0.0, pan=0.0, eq=None,
                 send_rev=0.0, send_dly=0.0, duck_db=0.0):
        self.name = name
        self.sr = int(sr)
        self.nframes = int(nframes)
        self.buf = np.zeros((self.nframes, 2), dtype=np.float32)
        self.level_db = float(level_db)
        self.pan = float(pan)
        self.eq = list(eq or [])
        self.send_rev = float(send_rev)
        self.send_dly = float(send_dly)
        self.duck_db = float(duck_db)     # negative: how far the kick pushes it down
        self.mute = False

    # -- writing ---------------------------------------------------------- #
    def add(self, sig, at, gain_db=0.0, pan=0.0):
        """Mix a mono or stereo signal in at an integer sample offset."""
        at = int(at)
        sig = np.asarray(sig, dtype=np.float64)
        if sig.ndim == 1:
            st = dsp.pan_stereo(sig, pan)
        elif sig.shape[1] == 2:
            st = dsp.pan_stereo(sig, pan) if pan else sig
        else:
            st = dsp.pan_stereo(sig.mean(axis=1), pan)
        if at < 0:
            st = st[-at:]
            at = 0
        if at >= self.nframes:
            return
        n = min(len(st), self.nframes - at)
        g = db_to_lin(gain_db)
        self.buf[at:at + n] += (st[:n] * g).astype(np.float32)

    # -- metering --------------------------------------------------------- #
    def peak_db(self):
        return dsp.peak_db(self.buf)

    def rms_db(self):
        return dsp.rms_db(self.buf)

    def __repr__(self):
        return f"<Track {self.name} peak {self.peak_db():.1f} dBFS>"


class Mixer:
    def __init__(self, nframes, sr=SR):
        self.nframes = int(nframes)
        self.sr = int(sr)
        self.tracks = []
        self._by_name = {}
        self.reverb_ir = None
        self.info = {}

    def track(self, name, **kw):
        t = Track(name, self.nframes, self.sr, **kw)
        self.tracks.append(t)
        self._by_name[name] = t
        return t

    def __getitem__(self, name):
        return self._by_name[name]

    # ------------------------------------------------------------------ #
    def _apply_eq(self, x, nodes):
        for kind, f0, q, g in nodes:
            x = dsp.biquad(x, kind, f0, q, g, self.sr)
        return x

    def duck_curve(self, duck_key="kick"):
        dt = self._by_name.get(duck_key)
        if dt is None or not np.any(dt.buf):
            return None
        key = to_mono(dt.buf)
        curve = dsp.sidechain_gain(key, depth_db=-3.0, attack=0.004,
                                   release=0.14, sr=self.sr)
        self.info["duck_min_db"] = float(20.0 * np.log10(np.min(curve) + 1e-12))
        return curve

    def processed_stems(self, duck_key="kick", apply_duck=True):
        """Per-track signal after insert EQ, fader, sidechain duck and pan."""
        duck_curve = self.duck_curve(duck_key) if apply_duck else None
        out = {}
        for t in self.tracks:
            y = self._apply_eq(t.buf, t.eq)
            y = y * db_to_lin(t.level_db)
            if duck_curve is not None and t.duck_db < 0.0:
                g = 1.0 + (duck_curve - 1.0) * (t.duck_db / -3.0)
                y = y * g[:, None]
            if t.pan:
                y = dsp.pan_stereo(y, t.pan)
            t.info_peak = dsp.peak_db(y)
            t.info_rms = dsp.rms_db(y)
            out[t.name] = y
        return out

    def render(self, reverb_wet=0.30, delay_wet=0.30, delay_time=0.357142857,
               delay_feedback=0.32, master_eq=None, comp=None, ceiling_db=-1.0,
               target_peak_db=-1.0, target_lufs=None, width=1.0, bass_mono_hz=90.0,
               fade_out_s=0.45, duck_key="kick", free_tracks=True):
        """Sum the buses and run the master chain. Returns the stereo mix."""
        n = self.nframes
        dry = np.zeros((n, 2), dtype=np.float32)
        send_rev = np.zeros((n, 2), dtype=np.float32)
        send_dly = np.zeros((n, 2), dtype=np.float32)

        duck_curve = self.duck_curve(duck_key)
        for t in self.tracks:
            y = self._apply_eq(t.buf, t.eq)
            y = y * db_to_lin(t.level_db)
            if duck_curve is not None and t.duck_db < 0.0:
                g = 1.0 + (duck_curve - 1.0) * (t.duck_db / -3.0)
                y = y * g[:, None]
            if t.pan:
                y = dsp.pan_stereo(y, t.pan)
            t.info_peak = dsp.peak_db(y)
            t.info_rms = dsp.rms_db(y)
            if t.mute:
                y = None
            else:
                dry += y.astype(np.float32)
                if t.send_rev:
                    send_rev += (y * t.send_rev).astype(np.float32)
                if t.send_dly:
                    send_dly += (y * t.send_dly).astype(np.float32)
            del y
            if free_tracks:
                t.buf = None
        self.info["dry_peak_db"] = dsp.peak_db(dry)

        if reverb_wet > 0 and np.any(send_rev):
            if self.reverb_ir is None:
                self.reverb_ir = dsp.make_reverb_ir(2.0, sr=self.sr, seed=7)
            wet = dsp.convolve_reverb(send_rev, self.reverb_ir)
            dry += (wet * reverb_wet).astype(np.float32)
            self.info["reverb_wet_db"] = dsp.rms_db(wet * reverb_wet)
            del wet
        del send_rev

        if delay_wet > 0 and np.any(send_dly):
            d = dsp.delay(send_dly, delay_time, feedback=delay_feedback, mix=1.0,
                          sr=self.sr, pingpong=True)
            wet = d - send_dly
            dry += (wet * delay_wet).astype(np.float32)
            self.info["delay_wet_db"] = dsp.rms_db(wet * delay_wet)
            del d, wet
        del send_dly

        if master_eq is None:
            master_eq = [
                ("highpass", 28.0, 0.707, 0.0),
                ("lowshelf", 70.0, 0.707, 0.0),
                ("peak", 380.0, 1.0, -1.6),
                ("peak", 2900.0, 0.9, 1.4),
                ("peak", 5200.0, 1.1, -1.2),
                ("highshelf", 11500.0, 0.707, 1.8),
            ]
        y = self._apply_eq(dry, master_eq)
        del dry

        if comp is None:
            comp = dsp.Compressor(threshold_db=-12.0, ratio=2.0, attack=0.028,
                                  release=0.24, knee_db=8.0, makeup_db=2.0, sr=self.sr)
        y = comp.process(y)
        self.info["master_gr_db"] = comp.last_gr_db

        y = dsp.stereo_width(y, width=width, bass_mono_hz=bass_mono_hz, sr=self.sr)

        if target_lufs is not None:
            # loudness targeting: drive into the limiter until the target is met
            base = y
            gain_db = 0.0
            lufs = dsp.lufs_integrated(base)
            for _ in range(5):
                gain_db += float(target_lufs) - lufs
                g = db_to_lin(gain_db)
                y, min_g = dsp.limiter(base * g, ceiling_db=ceiling_db,
                                       lookahead_ms=6.0, release_ms=110.0, sr=self.sr)
                lufs = dsp.lufs_integrated(y)
                self.info["loudness_drive_db"] = gain_db
                self.info["limiter_min_gain_db"] = float(20.0 * np.log10(max(min_g, 1e-9)))
                if abs(lufs - float(target_lufs)) < 0.3:
                    break
            del base
            self.info["pre_limit_peak_db"] = dsp.peak_db(y)
        else:
            pre_limit = dsp.peak_db(y)
            y, min_g = dsp.limiter(y, ceiling_db=ceiling_db, lookahead_ms=6.0,
                                   release_ms=110.0, sr=self.sr)
            self.info["limiter_min_gain_db"] = float(20.0 * np.log10(max(min_g, 1e-9)))
            self.info["pre_limit_peak_db"] = pre_limit

        self.info["clipped_samples"] = int(np.sum(np.abs(y) >= 0.9999))

        if fade_out_s > 0:
            nf = min(n, dsp.sec(fade_out_s, self.sr))
            y[-nf:] *= (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, nf)))[:, None]

        if target_peak_db is not None:
            y = dsp.normalize_peak(y, target_peak_db)
        self.info["master_peak_db"] = dsp.peak_db(y)
        self.info["master_rms_db"] = dsp.rms_db(y)
        return y

    def stem_summary(self):
        return [(t.name, t.info_peak if hasattr(t, "info_peak") else t.peak_db(),
                 t.info_rms if hasattr(t, "info_rms") else t.rms_db())
                for t in self.tracks]
