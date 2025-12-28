"""
mc2fnf_dnd_with_meta.py
Malody (.mc / exported json) -> FNF-style JSON converter with Tkinter GUI + drag-and-drop (tkinterdnd2),
and extraction of top-level metadata (song, bpm, offset) from Malody's last special note.

保存并运行:
    pip install tkinterdnd2    # 可选，启用拖拽
    python mc2fnf_dnd_with_meta.py
"""

import json
import math
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

# Try to import tkinterdnd2 for drag-and-drop support
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
except Exception:
    TkinterDnD = None
    DND_FILES = None

# -------------------------
# Utilities for parsing
# -------------------------
def parse_beat_triple(tr):
    """ tr expected like [bar, num, denom] -> absolute beat float (bar + num/denom) """
    if not isinstance(tr, (list, tuple)) or len(tr) < 3:
        raise ValueError("Unexpected beat triple: %r" % (tr,))
    bar, num, denom = tr[0], tr[1], tr[2]
    if denom == 0:
        frac = 0.0
    else:
        frac = float(num) / float(denom)
    return float(bar) + frac

def build_bpm_timeline(time_events):
    """Given malody 'time' array (each has 'beat' and 'bpm'), produce sorted [(beat_abs, bpm), ...]."""
    tl = []
    for t in time_events:
        if 'beat' not in t or 'bpm' not in t:
            continue
        beat_abs = parse_beat_triple(t['beat'])
        tl.append((beat_abs, float(t['bpm'])))
    if not tl:
        tl = [(0.0, 120.0)]
    tl.sort(key=lambda x: x[0])
    return tl

def beat_to_ms(beat, bpm_timeline):
    """Convert absolute beat to milliseconds integrating bpm_timeline."""
    if beat <= bpm_timeline[0][0]:
        return beat * (60000.0 / bpm_timeline[0][1])

    ms_total = 0.0
    for i, (b_start, bpm) in enumerate(bpm_timeline):
        b_end = bpm_timeline[i+1][0] if i+1 < len(bpm_timeline) else None
        if beat >= b_start and (b_end is None or beat <= b_end):
            # add full earlier segments
            for j in range(0, i):
                bj, bpj = bpm_timeline[j]
                bj_end = bpm_timeline[j+1][0] if j+1 < len(bpm_timeline) else b_start
                ms_total += (bj_end - bj) * (60000.0 / bpj)
            # add partial of current
            ms_total += (beat - b_start) * (60000.0 / bpm)
            return ms_total
    # beyond last
    for i in range(len(bpm_timeline)-1):
        b0, bp0 = bpm_timeline[i]
        b1 = bpm_timeline[i+1][0]
        ms_total += (b1 - b0) * (60000.0 / bp0)
    last_start, last_bpm = bpm_timeline[-1]
    ms_total += (beat - last_start) * (60000.0 / last_bpm)
    return ms_total

# -------------------------
# Metadata extraction helper
# -------------------------
def extract_metadata_from_special_note(special_note, bpm_tl, source_filename=None):
    """
    Try to extract 'song', 'bpm', 'offset' from the special note dict.
    Returns a dict with keys: song (str), bpm (float), offset (int milliseconds).
    """
    meta = {}
    # song: try multiple possible keys
    for key in ('song', 'music', 'file', 'name', 'sound', 'songName'):
        if isinstance(special_note.get(key), str) and special_note.get(key).strip():
            meta['song'] = special_note.get(key).strip()
            break
    # fallback: check top-level 'meta' in special_note (some exports embed it)
    if 'song' not in meta:
        if isinstance(special_note.get('meta'), dict):
            for key in ('song', 'title', 'name'):
                if isinstance(special_note['meta'].get(key), str):
                    meta['song'] = special_note['meta'].get(key).strip()
                    break
    # fallback to filename stem
    if 'song' not in meta:
        if source_filename:
            meta['song'] = Path(source_filename).stem
        else:
            meta['song'] = "unknown"

    # bpm: try direct fields, else derive from beat position
    bpm_val = None
    for key in ('bpm', 'BPM'):
        if key in special_note:
            try:
                bpm_val = float(special_note[key])
                break
            except Exception:
                pass
    if bpm_val is None:
        # if special_note has 'beat', use bpm timeline to get bpm at that beat
        try:
            if 'beat' in special_note:
                beat_abs = parse_beat_triple(special_note['beat'])
                # find bpm entry that applies
                for i in range(len(bpm_tl)):
                    bstart, bbpm = bpm_tl[i]
                    bend = bpm_tl[i+1][0] if i+1 < len(bpm_tl) else None
                    if beat_abs >= bstart and (bend is None or beat_abs < bend):
                        bpm_val = bbpm
                        break
            # fallback to first timeline bpm
        except Exception:
            bpm_val = None
    if bpm_val is None:
        bpm_val = bpm_tl[-1][1] if bpm_tl else 120.0
    meta['bpm'] = float(bpm_val)

    # offset: try several keys; if beat present, convert beat -> ms
    offset_ms = None
    for key in ('offset', 'timeOffset', 'ms', 'msoffset'):
        if key in special_note:
            try:
                offset_ms = int(float(special_note[key]))
                break
            except Exception:
                pass
    if offset_ms is None:
        # try beat -> ms if beat exists
        if 'beat' in special_note:
            try:
                beat_abs = parse_beat_triple(special_note['beat'])
                offset_ms = int(round(beat_to_ms(beat_abs, bpm_tl)))
            except Exception:
                offset_ms = 0
        else:
            offset_ms = 0
    meta['offset'] = int(offset_ms)

    return meta

# -------------------------
# Converter core (with metadata)
# -------------------------
def convert_malody_to_fnf(malody_data, ignore_last_special=True, column_map=None, source_filename=None):
    """
    Convert malody_data to FNF-like structure and extract metadata from last special note.
    Returns a dict representing FNF-like JSON structure including top-level metadata.
    """
    if column_map is None:
        column_map = {0:0, 1:1, 2:2, 3:3}

    time_events = malody_data.get('time', [])
    bpm_tl = build_bpm_timeline(time_events)

    # original notes array
    orig_notes = malody_data.get('note', []) or malody_data.get('notes', []) or []
    orig_notes = list(orig_notes)  # ensure list copy if needed

    # Default metadata
    metadata = {
        'song': Path(source_filename).stem if source_filename else "unknown",
        'bpm': float(bpm_tl[-1][1]) if bpm_tl else 120.0,
        'offset': 0
    }

    # If there is at least one original note, treat the last one as special candidate
    if orig_notes:
        special_candidate = orig_notes[-1]
        try:
            extracted = extract_metadata_from_special_note(special_candidate, bpm_tl, source_filename=source_filename)
            metadata.update(extracted)
        except Exception:
            # ignore extraction errors, keep defaults
            pass

    # Optionally remove last special note from conversion list
    notes_to_convert = list(orig_notes)
    if ignore_last_special and len(notes_to_convert) > 0:
        notes_to_convert = notes_to_convert[:-1]

    converted = []
    for n in notes_to_convert:
        if 'beat' not in n:
            continue
        try:
            beat_abs = parse_beat_triple(n['beat'])
        except Exception:
            continue
        time_ms = beat_to_ms(beat_abs, bpm_tl)
        col = int(n.get('column', 0))
        mapped = column_map.get(col, col)
        sustain_ms = 0.0
        if 'endbeat' in n:
            try:
                end_abs = parse_beat_triple(n['endbeat'])
                sustain_ms = beat_to_ms(end_abs, bpm_tl) - time_ms
                if sustain_ms < 0:
                    sustain_ms = 0.0
            except Exception:
                sustain_ms = 0.0
        entry = {
            'beat_abs': beat_abs,
            'time_ms': time_ms,
            'col': mapped,
            'sustain_ms': round(sustain_ms, 6),
            'raw': n
        }
        converted.append(entry)

    # Group into 4-beat sections (section index = floor(beat_abs / 4))
    sections = {}
    for e in converted:
        sec_idx = int(math.floor(e['beat_abs'] / 4.0))
        if sec_idx not in sections:
            sections[sec_idx] = []
        arr = [round(e['time_ms'], 6), int(e['col']), round(e['sustain_ms'], 6)]
        sections[sec_idx].append((e['beat_abs'], arr, e))

    final_sections = []
    for sec_idx in sorted(sections.keys()):
        rows = sections[sec_idx]
        rows.sort(key=lambda x: x[0])
        section_notes = [r[1] for r in rows]
        # compute bpm for this section (bpm at sec_idx*4)
        section_bpm = None
        sec_beat = sec_idx * 4.0
        for i in range(len(bpm_tl)):
            bstart, bbpm = bpm_tl[i]
            bend = bpm_tl[i+1][0] if i+1 < len(bpm_tl) else None
            if sec_beat >= bstart and (bend is None or sec_beat < bend):
                section_bpm = bbpm
                break
        if section_bpm is None:
            section_bpm = bpm_tl[-1][1] if bpm_tl else metadata['bpm']
        sec_obj = {
            "sectionNotes": section_notes,
            "sectionBeats": 4,
            "gfSection": False,
            "altAnim": False,
            "bpm": float(section_bpm),
            "changeBPM": False,
            "mustHitSection": True
        }
        final_sections.append(sec_obj)

    # Build top-level FNF-like object and append metadata fields (as requested)
    out = {
        "player1": "bf",
        "player2": "dad",
        "events": [],
        "notes": final_sections
    }

    # Append the requested metadata fields into the outer object.
    # The user said other fields can be copied as-is; we'll include those fixed fields plus extracted ones.
    # If you want to customize any fixed field, change these values.
    outer_meta = {
        "gfVersion": "gf",
        "offset": int(metadata.get('offset', 0)),
        "specialVocal": "",
        "song": metadata.get('song', "unknown"),
        "stage": "stage",
        "needsVoices": True,
        "specialInst": "",
        "speed": 3,
        "format": "psych_v1",
        "bpm": float(metadata.get('bpm', 120.0))
    }
    # merge outer_meta into out (order in JSON is not important)
    out.update(outer_meta)
    return out

# -------------------------
# Tkinter GUI with DnD & metadata preview
# -------------------------
class MC2FNFApp:
    def __init__(self, root):
        self.root = root
        root.title("Malody (.mc) → FNF JSON 转换器（支持拖拽 & metadata）")
        root.geometry("920x640")

        # Variables
        self.inpath = tk.StringVar()
        self.outpath = tk.StringVar()
        self.ignore_last = tk.BooleanVar(value=True)
        self.column_map_vars = {i: tk.IntVar(value=i) for i in range(4)}
        self.status_text = tk.StringVar(value="请选择一个 Malody .mc 文件，或将文件拖放到下方区域。")

        # Top frame: file selector + drag area
        frm_top = ttk.Frame(root, padding=10)
        frm_top.pack(fill='x')

        ttk.Label(frm_top, text="Malody .mc 文件：").grid(row=0, column=0, sticky='w')
        ttk.Entry(frm_top, textvariable=self.inpath, width=72).grid(row=0, column=1, sticky='w')
        ttk.Button(frm_top, text="打开", command=self.open_file).grid(row=0, column=2, padx=6)

        # Drag & Drop area (旁边)
        drag_frame = ttk.LabelFrame(frm_top, text="拖拽文件到此处", padding=6)
        drag_frame.grid(row=1, column=0, columnspan=3, sticky='we', pady=(8,0))
        drag_frame.columnconfigure(0, weight=1)
        self.drag_label = ttk.Label(drag_frame, text="（将 .mc 或 .json 文件拖放到这里）", anchor='center', padding=12, relief='ridge')
        self.drag_label.pack(fill='both', expand=True, padx=6, pady=6)

        if DND_FILES is not None:
            try:
                self.drag_label.drop_target_register(DND_FILES)
                self.drag_label.dnd_bind('<<Drop>>', self.on_drop)
                self.drag_label.configure(text="将 .mc / .json 文件拖放到这里（支持本地文件）")
            except Exception:
                self.drag_label.configure(text="拖拽不可用（注册失败），请使用“打开”按钮。")
        else:
            self.drag_label.configure(text="拖拽不可用（未安装 tkinterdnd2）。可用：pip install tkinterdnd2")

        ttk.Checkbutton(frm_top, text="忽略 Malody 最后一个特殊 note（推荐）", variable=self.ignore_last).grid(row=2, column=1, sticky='w', pady=6)

        # Column mapping
        frm_map = ttk.LabelFrame(root, text="列映射（Malody 列 → FNF 列）", padding=8)
        frm_map.pack(fill='x', padx=10, pady=6)
        for i in range(4):
            ttk.Label(frm_map, text=f"Malody {i}  →").grid(row=0, column=2*i, padx=(2,2))
            ttk.Spinbox(frm_map, from_=0, to=3, width=4, textvariable=self.column_map_vars[i]).grid(row=0, column=2*i+1, padx=(0,12))

        # Convert / Save buttons
        frm_actions = ttk.Frame(root, padding=10)
        frm_actions.pack(fill='x')
        ttk.Button(frm_actions, text="转换并预览", command=self.convert_and_preview).pack(side='left', padx=6)
        ttk.Button(frm_actions, text="保存为 JSON", command=self.save_json).pack(side='left', padx=6)
        ttk.Button(frm_actions, text="退出", command=root.quit).pack(side='right', padx=6)

        # Preview area
        frm_preview = ttk.LabelFrame(root, text="预览 / 日志 / metadata", padding=8)
        frm_preview.pack(fill='both', expand=True, padx=10, pady=6)
        self.txt = tk.Text(frm_preview, wrap='none')
        self.txt.pack(fill='both', expand=True)
        self.txt.insert('end', "转换后会在此显示简要预览（前 200 行）并展示从最后特殊 note 提取的 metadata。\n")

        # status bar
        ttk.Label(root, textvariable=self.status_text, relief='sunken', anchor='w').pack(fill='x', side='bottom')

        # Internal
        self.loaded_data = None
        self.converted = None
        self.source_filepath = None

    def parse_dnd_paths(self, data):
        if not data:
            return []
        matches = re.findall(r'\{([^}]+)\}|([^ ]+)', data)
        paths = []
        for a, b in matches:
            if a:
                paths.append(a)
            elif b:
                paths.append(b)
        return paths

    def on_drop(self, event):
        data = event.data
        paths = self.parse_dnd_paths(data)
        if not paths:
            messagebox.showwarning("无效的文件", "未检测到有效文件路径。")
            return
        first = paths[0]
        p = Path(first)
        if not p.exists():
            if first.lower().startswith('file:///'):
                first = first[8:]
                p = Path(first)
        if not p.exists():
            messagebox.showwarning("文件不存在", f"拖放的文件不存在：{first}")
            return
        self.load_file(str(p))

    def open_file(self):
        p = filedialog.askopenfilename(title="打开 Malody .mc 文件", filetypes=[("MC/JSON", "*.mc *.json"), ("All files","*.*")])
        if not p:
            return
        self.load_file(p)

    def load_file(self, p):
        self.inpath.set(p)
        self.source_filepath = p
        try:
            with open(p, 'r', encoding='utf-8') as f:
                jd = json.load(f)
            self.loaded_data = jd
            notes_count = len(jd.get('note', jd.get('notes', [])) or [])
            self.status_text.set(f"已加载：{Path(p).name}    （notes: {notes_count}）")
            self.txt.delete('1.0', 'end')
            pretty = json.dumps(jd.get('meta', {}), ensure_ascii=False, indent=2)
            self.txt.insert('end', f"文件载入成功：{Path(p).name}\nnotes: {notes_count}\nmeta preview:\n{pretty}\n\n")
            notes = jd.get('note', jd.get('notes', [])) or []
            self.txt.insert('end', f"前 8 notes（raw）:\n")
            for i,n in enumerate(notes[:8]):
                self.txt.insert('end', f"{i:02d}: {n}\n")
        except Exception as e:
            messagebox.showerror("读取失败", f"无法读取该文件：{e}")
            self.loaded_data = None
            self.source_filepath = None

    def convert_and_preview(self):
        if not self.loaded_data:
            messagebox.showwarning("未加载文件", "请先打开或拖放一个 Malody .mc 文件。")
            return
        cmap = {i: self.column_map_vars[i].get() for i in range(4)}
        try:
            out = convert_malody_to_fnf(self.loaded_data, ignore_last_special=self.ignore_last.get(), column_map=cmap, source_filename=self.source_filepath)
            self.converted = out
            s_count = len(out.get('notes', []))
            total_notes = sum(len(s['sectionNotes']) for s in out.get('notes', []))
            self.txt.delete('1.0', 'end')
            self.txt.insert('end', f"转换成功！ sections={s_count}, total_notes={total_notes}\n\n")
            # show extracted top-level metadata if present
            meta_keys = ["song","bpm","offset","gfVersion","format","speed"]
            self.txt.insert('end', "提取到的外层 metadata（若有）：\n")
            for k in meta_keys:
                if k in out:
                    self.txt.insert('end', f"{k}: {out[k]}\n")
            self.txt.insert('end', "\n")
            for si,sec in enumerate(out['notes'][:6]):
                self.txt.insert('end', f"--- Section {si} (bpm={sec.get('bpm')}) ---\n")
                for n in sec['sectionNotes'][:12]:
                    self.txt.insert('end', f"{n}\n")
                self.txt.insert('end', "\n")
            self.status_text.set(f"转换完成：sections={s_count}, notes={total_notes}")
        except Exception as e:
            messagebox.showerror("转换错误", f"转换出错：{e}")

    def save_json(self):
        if self.converted is None:
            messagebox.showwarning("无转换结果", "请先点击“转换并预览”生成输出。")
            return
        p = filedialog.asksaveasfilename(title="保存为", defaultextension=".json", filetypes=[("JSON 文件","*.json"), ("All files","*.*")])
        if not p:
            return
        try:
            with open(p, 'w', encoding='utf-8') as f:
                json.dump(self.converted, f, ensure_ascii=False, indent=4)
            self.status_text.set(f"已保存到：{p}")
            messagebox.showinfo("已保存", f"已导出 JSON 到：\n{p}")
        except Exception as e:
            messagebox.showerror("保存失败", f"无法保存文件：{e}")

def main():
    # create root window using TkinterDnD if available, otherwise fallback
    if TkinterDnD is not None:
        try:
            root = TkinterDnD.Tk()
        except Exception:
            root = tk.Tk()
    else:
        root = tk.Tk()

    app = MC2FNFApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
