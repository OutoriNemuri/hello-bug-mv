# -*- coding: utf-8 -*-
"""Split the Japanese lyrics into singable kana units (mora-ish notes)."""
import io, json, re, os

LYR = r"D:\Workspace\vocaloid-song\lyrics\lyrics_ja.txt"
OUT = r"D:\Workspace\vocaloid-song\score\lyrics_mora.json"

SMALL = "ゃゅょぁぃぅぇぉゎ"
VOWELS = "あいうえおかきくけこがぎぐげござじずぜぞたちつてとだぢづでどなにぬねのはひふへほばびぶべぼぱぴぷぺぽまみむめもやゆよらりるれろわをんゔぁぃぅぇぉゃゅょ"
PUNCT = "、。，．,.!?！？…「」『』（）()〜～・"

def split_morae(text):
    """Return list of note-units. 'ー' extends previous vowel => own note."""
    t = text.strip()
    # cut trailing punctuation
    t = t.strip(PUNCT + " ")
    out = []
    i = 0
    while i < len(t):
        ch = t[i]
        if ch in " 　\t":
            out.append({"lyric": "R", "type": "space"})
            i += 1
            continue
        if ch in PUNCT:
            out.append({"lyric": "R", "type": "punct"})
            i += 1
            continue
        # vowel extension mark
        if ch == "ー":
            out.append({"lyric": "ー", "type": "long"})
            i += 1
            continue
        nxt = t[i+1] if i+1 < len(t) else ""
        if nxt and nxt in SMALL:
            out.append({"lyric": ch + nxt, "type": "note"})
            i += 2
            continue
        if ch == "っ":
            out.append({"lyric": "っ", "type": "note"})
            i += 1
            continue
        if ch == "ん":
            out.append({"lyric": "ん", "type": "note"})
            i += 1
            continue
        out.append({"lyric": ch, "type": "note"})
        i += 1
    return out

def main():
    sections = {}
    cur = None
    for raw in io.open(LYR, encoding="utf-8"):
        line = raw.rstrip("\n")
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        m = re.match(r"^\[(\w+)\]$", s)
        if m:
            cur = m.group(1)
            sections[cur] = []
            continue
        if cur is None:
            continue
        sections[cur].append(s)
    result = {}
    for sec, lines in sections.items():
        if not lines:
            result[sec] = []
            continue
        result[sec] = []
        for ln in lines:
            units = split_morae(ln)
            notes = [u for u in units if u["type"] in ("note", "long")]
            result[sec].append({"text": ln, "units": units,
                                "n_notes": len(notes),
                                "n_chunks": sum(1 for u in units if u["type"] != "space")})
    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    for sec, lines in result.items():
        print("==", sec, len(lines), "lines")
        for i, ln in enumerate(lines):
            print("  %2d n=%2d chunks=%2d | %s" % (i, ln["n_notes"], ln["n_chunks"], ln["text"]))

if __name__ == "__main__":
    main()
