import argparse
import ctypes
import glob
import os
import subprocess
import time
import fitz
import mss
import numpy as np
from PIL import Image, ImageDraw
from moviepy import AudioFileClip, ImageClip, concatenate_audioclips, concatenate_videoclips

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

CAPTURE_W, CAPTURE_H = 1280, 720
FPS = 2

FRAME_CUES = [
    [
        ("b1_2_full_app.png", ["добро пожаловать", "руководство", "приложение"]),
        ("b1_1_explorer.png", ["первый шаг", "установка", "скачайте", "архив", "папки", "интернал", "ярлык"]),
        ("b1_3_top_save.png", ["главной панели", "слева", "сохранить", "загрузить", "джейсон", "галочки"]),
        ("b1_4_top_auto.png", ["справа", "оранжевая", "автозаполнить"]),
        ("b1_5_bottom_btn.png", ["зеленая", "зелёная", "внизу", "собирает", "проводнике", "клавиши"]),
    ],
    [
        ("b2_1_tab1_req.png", ["вкладка первая", "общие данные", "реквизиты", "подрядную", "адрес"]),
        ("b2_2_tab1_cable.png", ["параметры оптического", "анализатор", "марку", "волокон", "база кабелей"]),
        ("b2_3_tab2_route.png", ["вкладка вторая", "трасса", "барабаны", "цепочку", "муфты"]),
        ("b2_4_tab3_fibers.png", ["вкладка третья", "разварка", "раскрасит", "цветовой"]),
        ("b2_5_tab3_otdr.png", ["графиков измерений", "загрузить сор", "рефлектометра", "расчетные", "расчётные"]),
    ],
    [
        ("b3_1_tab4_ctrl.png", ["вкладка четвертая", "вкладка четвёртая", "медного кабеля", "категорий", "емкость", "ёмкость"]),
        ("b3_2_tab4_table.png", ["сгенерировать журнал", "пронумерует", "розетки", "флюк"]),
        ("b3_3_tab5_cross.png", ["вкладка пятая", "стойка", "оптического кросса", "адаптеров", "зеленым", "зелёным"]),
        ("b3_4_tab5_rack.png", ["фасад телекоммуникационного", "конструктор", "картинки", "юнитах"]),
        ("b3_5_tab5_zoom.png", ["галочка проект", "эксель", "автокад", "визио", "загрузить фото", "скриншот"]),
    ],
    [
        ("b4_1_tab6_empty.png", ["вкладка шестая", "схемы зданий", "графический редактор", "яндекс карты", "скриншот"]),
        ("b4_2_tab6_drawn.png", ["панели инструментов", "пунктир", "левой кнопкой", "условные знаки", "выноска"]),
        ("b4_3_tab7_attach.png", ["вкладка седьмая", "приложения", "разрешительные", "сро", "сертификаты"]),
        ("b4_4_pdf_cover.png", ["результате нажатия", "готовый", "сшитый", "титульный", "опись"]),
        ("b4_5_finish.png", ["протоколы измерений", "сертификаты", "желаем", "продуктивной"]),
    ],
]


def analyze_audio_and_timings() -> list:
    all_mp3 = sorted(glob.glob("*.mp3"))[:4]
    if len(all_mp3) < 4:
        raise FileNotFoundError(f"Найдено меньше 4 mp3-файлов: {all_mp3}")

    from faster_whisper import WhisperModel
    print("Распознавание речи и точных таймкодов...")
    model = WhisperModel("tiny", device="cpu", compute_type="int8")

    ordered_blocks = [None, None, None, None]
    unassigned = []
    strip_chars = '.,!?«»"\'-'

    for path in all_mp3:
        audio = AudioFileClip(path)
        total_dur = audio.duration
        audio.close()

        segments, _ = model.transcribe(path, language="ru", word_timestamps=True)
        words_timeline = []
        full_text = []
        for seg in segments:
            full_text.append(seg.text.lower())
            if seg.words:
                for w in seg.words:
                    words_timeline.append((w.start, w.word.lower().strip(strip_chars)))
            else:
                words_timeline.append((seg.start, seg.text.lower()))

        joined = " ".join(full_text)
        block_idx = -1
        if ("добро" in joined or "пожаловать" in joined or "руководство" in joined) and ordered_blocks[0] is None:
            block_idx = 0
        elif ("первая" in joined or "общие данные" in joined) and ordered_blocks[1] is None:
            block_idx = 1
        elif ("четвертая" in joined or "четвёртая" in joined or "журнал" in joined) and ordered_blocks[2] is None:
            block_idx = 2
        elif ("шестая" in joined or "схемы" in joined or "зданий" in joined) and ordered_blocks[3] is None:
            block_idx = 3

        entry = (path, total_dur, words_timeline)
        if block_idx != -1:
            ordered_blocks[block_idx] = entry
        else:
            unassigned.append(entry)

    for rem in unassigned:
        for i in range(4):
            if ordered_blocks[i] is None:
                ordered_blocks[i] = rem
                break

    plan = []
    for b_idx, (path, total_dur, timeline) in enumerate(ordered_blocks):
        cues = FRAME_CUES[b_idx]
        starts = [0.0]
        last_t = 0.0

        for f_idx in range(1, len(cues)):
            _, keywords = cues[f_idx]
            found_t = None
            for w_time, w_str in timeline:
                if w_time <= last_t + 1.5:
                    continue
                if any(kw in w_str for kw in keywords):
                    found_t = max(0.0, w_time - 0.3)
                    break
            if found_t is None or found_t >= total_dur - 1.0:
                rem_steps = len(cues) - f_idx
                found_t = last_t + (total_dur - last_t) / (rem_steps + 1)
            starts.append(found_t)
            last_t = found_t

        frame_durations = []
        for i in range(len(cues)):
            t_start = starts[i]
            t_end = starts[i + 1] if i + 1 < len(cues) else total_dur
            dur = max(0.5, t_end - t_start)
            frame_durations.append((cues[i][0], dur))

        print(f"Блок {b_idx + 1} ({path}, {total_dur:.1f}с): {[(f, round(d, 1)) for f, d in frame_durations]}")
        plan.append((path, frame_durations))

    return plan


def grab_exact_window(app, filename: str, focus_box=None):
    app.attributes("-topmost", True)
    app.lift()
    app.focus_force()
    app.update_idletasks()
    app.update()
    time.sleep(0.35)

    x = max(0, app.winfo_rootx())
    y = max(0, app.winfo_rooty())
    w = app.winfo_width()
    h = app.winfo_height()

    with mss.mss() as sct:
        mon = sct.monitors[1]
        w = min(w, mon["width"] - x)
        h = min(h, mon["height"] - y)
        sct_img = sct.grab({"top": y, "left": x, "width": w, "height": h})
        img = Image.frombytes("RGB", sct_img.size, sct_img.rgb)

    if focus_box:
        cw, ch = img.size
        img = img.crop((
            int(cw * focus_box[0]),
            int(ch * focus_box[1]),
            int(cw * focus_box[2]),
            int(ch * focus_box[3]),
        ))

    bg = Image.new("RGB", (CAPTURE_W, CAPTURE_H), (28, 30, 34))
    img.thumbnail((CAPTURE_W, CAPTURE_H), Image.Resampling.LANCZOS)
    bg.paste(img, ((CAPTURE_W - img.width) // 2, (CAPTURE_H - img.height) // 2))
    bg.save(filename, "PNG")


def capture_explorer_frame(filename: str):
    """Создаёт папку с _internal, cables_db.json и GenID_VOLS_SKS.exe, снимает её в Проводнике и закрывает окно."""
    dist_dir = os.path.abspath("GenID_VOLS_SKS_Release")
    internal_dir = os.path.join(dist_dir, "_internal")
    os.makedirs(internal_dir, exist_ok=True)

    with open(os.path.join(dist_dir, "GenID_VOLS_SKS.exe"), "wb") as f:
        f.write(b"MZ" + b"\x00" * 1024 * 100)
    with open(os.path.join(dist_dir, "cables_db.json"), "w", encoding="utf-8") as f:
        f.write('{"Подвесной самонесущий": {}}')
    with open(os.path.join(internal_dir, "python311.dll"), "wb") as f:
        f.write(b"\x00" * 1024)

    subprocess.Popen(["explorer", dist_dir])
    time.sleep(2.2)

    with mss.mss() as sct:
        mon = sct.monitors[1]
        sct_img = sct.grab({"top": 0, "left": 0, "width": min(1280, mon["width"]), "height": min(720, mon["height"])})
        img = Image.frombytes("RGB", sct_img.size, sct_img.rgb)

    bg = Image.new("RGB", (CAPTURE_W, CAPTURE_H), (28, 30, 34))
    img.thumbnail((CAPTURE_W, CAPTURE_H), Image.Resampling.LANCZOS)
    bg.paste(img, ((CAPTURE_W - img.width) // 2, (CAPTURE_H - img.height) // 2))
    bg.save(filename, "PNG")

    subprocess.run(
        ["powershell", "-NoProfile", "-Command", "(New-Object -ComObject Shell.Application).Windows() | ForEach-Object { $_.Quit() }"],
        capture_output=True
    )
    time.sleep(1.0)


def create_dummy_attachments() -> list:
    os.makedirs("demo_attachments", exist_ok=True)
    specs = [
        ("Выписка из реестра членов СРО № 0412-2026", "Vypiska_SRO.pdf", (30, 80, 150)),
        ("Сертификат соответствия на кабель КОС-ОКС", "Sertifikat_Kabel.pdf", (20, 120, 80)),
        ("Свидетельство о поверке рефлектометра OTDR", "Poverka_OTDR.png", (160, 90, 20)),
    ]
    res = []
    for title, fname, color in specs:
        fpath = os.path.abspath(os.path.join("demo_attachments", fname))
        img = Image.new("RGB", (600, 850), (255, 255, 255))
        d = ImageDraw.Draw(img)
        d.rectangle([(30, 30), (570, 820)], outline=color, width=5)
        d.rectangle([(30, 30), (570, 110)], fill=color)
        d.ellipse([(380, 620), (510, 750)], outline=(30, 90, 200), width=4)
        if fname.endswith(".pdf"):
            img.save(fpath, "PDF")
        else:
            img.save(fpath, "PNG")
        res.append((title, fpath))
    return res


def generate_demo_map(img_path: str):
    img = Image.new("RGB", (1000, 650), (236, 240, 233))
    d = ImageDraw.Draw(img)
    d.rectangle([(0, 260), (1000, 320)], fill=(255, 255, 255), outline=(210, 210, 210), width=2)
    d.rectangle([(430, 0), (490, 650)], fill=(255, 255, 255), outline=(210, 210, 210), width=2)
    d.rectangle([(100, 80), (380, 220)], fill=(226, 222, 213), outline=(175, 170, 160), width=3)
    d.rectangle([(540, 350), (880, 560)], fill=(226, 222, 213), outline=(175, 170, 160), width=3)
    img.save(img_path, "PNG")


def render_pdf_preview(app, out_png: str):
    from pdf_builder import build_executive_pdf
    from sks_engine import SKS_CABLE_LIBRARY, generate_fluke_test_results

    sample_pdf = "sample_out.pdf"
    info = {k: v.get() for k, v in app.inputs.items()}
    info["include_vols"] = True
    info["cable_category"] = app.cable_cat_var.get()
    info["total_phys_m"] = int(float(info.get("phys_length_m", "240")))
    info["total_opt_m"] = round(app.otdr_1550[0]["length_m"], 1) if app.otdr_1550 else 242.1

    nodes = [e.get() for e in app.node_entries]
    segments = [{"drum": e[0].get(), "got_m": int(e[1].get() or 120), "length_m": int(e[2].get() or 120), "cable_kind": e[3].get()} for _, e in app.seg_rows]
    fibers = [{"num": e[0].get(), "module_color": e[1].get(), "fiber_color": e[2].get(), "port_b": e[3].get(), "note": e[4].get()} for _, e in app.fiber_rows]
    rack_cfg = {
        "enabled": True, "mode": "constructor", "image_path": "",
        "total_u": int(app.rack_u_ent.get() or 18),
        "items": [{"u_start": int(u.get() or 1), "u_height": int(h.get() or 1), "name": n.get(), "highlight": hl.get()} for _, u, h, n, hl in app.rack_rows],
    }
    cross_cfg = {"name": app.cross_name_ent.get(), "port_type": app.cross_type_var.get(), "ports": int(app.cross_ports_ent.get() or 16)}
    sks_key = app.sks_cable_var.get()
    full_j = list(getattr(app, "_full_sks_journal_cache", []))
    sks_cfg = {
        "enabled": True, "ports_per_panel": int(app.sks_ppp_var.get()),
        "cat_label": SKS_CABLE_LIBRARY.get(sks_key, {}).get("cat", "Cat.5e"),
        "cable_mark": sks_key.split("(")[0].strip(),
        "journal": full_j, "fluke": generate_fluke_test_results(full_j, sks_key),
    }
    attachments = [{"title": t.get(), "path": p} for _, t, p in app.att_rows]

    build_executive_pdf(
        sample_pdf, info, nodes, segments, fibers,
        app.otdr_1310, app.otdr_1550,
        app.scheme_editor.export_state(), rack_cfg, cross_cfg, sks_cfg, attachments
    )

    doc = fitz.open(sample_pdf)
    pages_pil = []
    for p_idx in range(min(2, len(doc))):
        pix = doc[p_idx].get_pixmap(dpi=120)
        pages_pil.append(Image.frombytes("RGB", [pix.width, pix.height], pix.samples))
    doc.close()

    canvas = Image.new("RGB", (CAPTURE_W, CAPTURE_H), (35, 39, 46))
    gap = 30
    max_h = 660
    scaled = [p.resize((int(p.width * (max_h / p.height)), max_h), Image.Resampling.LANCZOS) for p in pages_pil]
    cur_x = (CAPTURE_W - (sum(im.width for im in scaled) + gap)) // 2
    for im in scaled:
        canvas.paste(im, (cur_x, (CAPTURE_H - max_h) // 2))
        cur_x += im.width + gap
    canvas.save(out_png, "PNG")


def capture_all_frames():
    from main import ExecutiveDocApp
    from sor_and_calc import generate_theoretical_otdr

    # 1. Снимаем искусственную папку релиза (_internal, cables_db.json, GenID_VOLS_SKS.exe) и закрываем Проводник
    capture_explorer_frame("b1_1_explorer.png")

    # 2. Запускаем окно программы на уже чистом экране
    app = ExecutiveDocApp()
    app.geometry("1240x700+0+0")
    app.attributes("-topmost", True)
    app.lift()
    app.focus_force()
    app.update()
    time.sleep(0.8)

    grab_exact_window(app, "b1_2_full_app.png")
    grab_exact_window(app, "b1_3_top_save.png", focus_box=(0.0, 0.0, 0.65, 0.25))
    grab_exact_window(app, "b1_4_top_auto.png", focus_box=(0.45, 0.0, 1.0, 0.25))
    grab_exact_window(app, "b1_5_bottom_btn.png", focus_box=(0.0, 0.80, 1.0, 1.0))

    grab_exact_window(app, "b2_1_tab1_req.png", focus_box=(0.0, 0.08, 1.0, 0.62))
    app.inputs["cable_mark"].delete(0, "end")
    app.inputs["cable_mark"].insert(0, "КОС-ОКС-16(4x4)G.652D-Д/Н-7 кН")
    app.inputs["phys_length_m"].delete(0, "end")
    app.inputs["phys_length_m"].insert(0, "240")
    app.inputs["splice_count"].delete(0, "end")
    app.inputs["splice_count"].insert(0, "1")
    app.auto_calculate_project(silent=True)
    grab_exact_window(app, "b2_2_tab1_cable.png", focus_box=(0.0, 0.35, 1.0, 0.92))

    app.tabview.set("2. ВОЛС: Трасса и Барабаны")
    grab_exact_window(app, "b2_3_tab2_route.png")

    app.tabview.set("3. ВОЛС: Разварка и OTDR")
    grab_exact_window(app, "b2_4_tab3_fibers.png")
    app.otdr_1550 = [generate_theoretical_otdr(i + 1, 240.0, 1550, 1) for i in range(16)]
    app.otdr_1310 = [generate_theoretical_otdr(i + 1, 240.0, 1310, 1) for i in range(16)]
    for it in app.otdr_1550 + app.otdr_1310:
        it["synthetic"] = False
    app._update_otdr_status()
    grab_exact_window(app, "b2_5_tab3_otdr.png", focus_box=(0.0, 0.08, 1.0, 0.45))

    app.tabview.set("4. СКС: Журнал и Панели")
    grab_exact_window(app, "b3_1_tab4_ctrl.png", focus_box=(0.0, 0.08, 1.0, 0.35))
    app.sks_ports_ent.delete(0, "end")
    app.sks_ports_ent.insert(0, "48")
    app.auto_generate_sks()
    grab_exact_window(app, "b3_2_tab4_table.png")

    app.tabview.set("5. Стойка 19\" и Кросс")
    grab_exact_window(app, "b3_3_tab5_cross.png", focus_box=(0.0, 0.08, 1.0, 0.42))
    app.rack_u_ent.delete(0, "end")
    app.rack_u_ent.insert(0, "18")
    for r, *_ in app.rack_rows:
        r.destroy()
    app.rack_rows.clear()
    for it in (
        (1, 1, "Блок силовых розеток 19\" 8xSchuko", False),
        (3, 2, "ИБП 1500ВА (существующий)", False),
        (6, 1, "Коммутатор доступа ПАО «МТС» 48G", False),
        (8, 1, "Оптический кросс КРС-16/16 SC/APC (проект.)", True),
        (10, 2, "Патч-панель СКС 48 портов Cat.5e (проект.)", True),
    ):
        app.add_rack_row(it)
    grab_exact_window(app, "b3_4_tab5_rack.png")
    grab_exact_window(app, "b3_5_tab5_zoom.png", focus_box=(0.0, 0.30, 1.0, 0.90))

    app.tabview.set("6. Схемы зданий и Фото")
    demo_plan = os.path.abspath("demo_plan.png")
    generate_demo_map(demo_plan)
    app.scheme_editor._append_image(demo_plan, "Схема расположения зданий — Участок трассы", "Схема расположения зданий / Генплан")
    grab_exact_window(app, "b4_1_tab6_empty.png")

    app.scheme_editor.items[0]["shapes"] = {
        "lines": [
            {"kind": "proj", "pts": [(240, 220), (240, 290), (460, 290), (460, 440), (600, 440)]},
            {"kind": "sks", "pts": [(600, 440), (800, 440), (800, 500)]},
        ],
        "markers": [
            {"type": "pole", "pt": (240, 220)},
            {"type": "splice", "pt": (460, 290)},
            {"type": "node", "pt": (600, 440)},
            {"type": "rj45", "pt": (800, 500)},
        ],
        "callouts": [
            {"pt": (460, 290), "offset": (40, -70), "text": "Муфта МОГ-1 на опоре", "bbox": None},
            {"pt": (600, 440), "offset": (-170, 60), "text": "Серверная: Кросс и шкаф 19\"", "bbox": None},
        ],
    }
    app.scheme_editor.redraw()
    grab_exact_window(app, "b4_2_tab6_drawn.png")

    app.tabview.set("7. Приложения (СРО / Паспорта)")
    for att_t, att_p in create_dummy_attachments():
        app._add_att_row(att_t, att_p)
    grab_exact_window(app, "b4_3_tab7_attach.png")

    render_pdf_preview(app, "b4_4_pdf_cover.png")
    grab_exact_window(app, "b4_5_finish.png", focus_box=(0.0, 0.75, 1.0, 1.0))

    app.destroy()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["preview", "hd"], default="preview")
    args = parser.parse_args()

    sync_plan = analyze_audio_and_timings()
    capture_all_frames()

    if args.mode == "preview":
        out_w, out_h = 426, 240
        crf, a_br = "40", "32k"
        out_file = "GenID_VOLS_SKS_Video_Preview_240p.mp4"
    else:
        out_w, out_h = 1280, 720
        crf, a_br = "32", "64k"
        out_file = "GenID_VOLS_SKS_Video_Manual_HD.mp4"

    audio_clips = []
    video_clips = []

    for a_path, frame_durations in sync_plan:
        aud = AudioFileClip(a_path)
        exact_aud_dur = aud.duration
        audio_clips.append(aud)

        raw_sum = sum(d for _, d in frame_durations)
        scale_t = exact_aud_dur / max(0.01, raw_sum)

        for f_path, dur in frame_durations:
            clip = ImageClip(f_path).with_duration(dur * scale_t)
            if (out_w, out_h) != (CAPTURE_W, CAPTURE_H):
                clip = clip.resized((out_w, out_h))
            video_clips.append(clip)

    full_audio = concatenate_audioclips(audio_clips)
    final_vid = concatenate_videoclips(video_clips, method="compose").with_audio(full_audio)
    final_vid.write_videofile(
        out_file,
        fps=FPS,
        codec="libx264",
        preset="veryfast",
        ffmpeg_params=["-crf", crf, "-pix_fmt", "yuv420p"],
        audio_codec="aac",
        audio_bitrate=a_br,
    )
    print(f"Готово! Файл {out_file} собран.")


if __name__ == "__main__":
    main()
