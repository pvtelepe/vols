import os
import time
import subprocess
import mss
import mss.tools
import fitz
import numpy as np
from PIL import Image, ImageDraw
from moviepy import VideoClip, AudioFileClip, concatenate_videoclips

from main import ExecutiveDocApp
from pdf_builder import build_executive_pdf
from sks_engine import SKS_CABLE_LIBRARY, generate_fluke_test_results
from sor_and_calc import generate_theoretical_otdr

TARGET_W, TARGET_H = 1920, 1080
FPS = 24

BLOCKS = [
    ("audio_1.mp3", [
        ("01_folder.png", 0.45),     # Симуляция Проводника Windows с папкой _internal и cables_db.json
        ("02_main_top.png", 0.55),   # Главное окно: верхняя панель и зеленая кнопка
    ]),
    ("audio_2.mp3", [
        ("03_tab1_info.png", 0.45),  # Вкладка 1: Общие данные и База кабелей
        ("04_tab2_route.png", 0.25), # Вкладка 2: ВОЛС Трасса и Барабаны (с заполненными муфтами)
        ("05_tab3_fibers.png", 0.30),# Вкладка 3: ВОЛС Разварка и симуляция загруженных .sor
    ]),
    ("audio_3.mp3", [
        ("06_tab4_sks.png", 0.50),   # Вкладка 4: СКС Журнал на 48 портов
        ("07_tab5_rack.png", 0.50),  # Вкладка 5: Стойка 19" и Кросс (симуляция импорта шкафа)
    ]),
    ("audio_4.mp3", [
        ("08_tab6_schemes.png", 0.55), # Вкладка 6: Схемы зданий (симуляция карты, трасс, знаков и выноски)
        ("09_tab7_attach.png", 0.25),  # Вкладка 7: Приложения (симуляция загруженных СРО, паспорта, поверки)
        ("10_result_pdf.png", 0.20),   # Готовый многостраничный PDF (Титул + Опись + Схема/Опись)
    ]),
]


def grab_window(app, filename: str):
    """Делает чистый снимок окна приложения."""
    app.update_idletasks()
    app.update()
    time.sleep(0.5)
    x = app.winfo_rootx()
    y = app.winfo_rooty()
    w = app.winfo_width()
    h = app.winfo_height()
    with mss.mss() as sct:
        monitor = {"top": y, "left": x, "width": w, "height": h}
        sct_img = sct.grab(monitor)
        mss.tools.to_png(sct_img.rgb, sct_img.size, output=filename)
    print(f"Снято: {filename}")


def capture_simulated_explorer(filename: str):
    """Создаёт реалистичную папку дистрибутива, открывает Проводник Windows и снимает экран."""
    dist_dir = os.path.abspath("GenID_VOLS_SKS_Release")
    internal_dir = os.path.join(dist_dir, "_internal")
    os.makedirs(internal_dir, exist_ok=True)

    # Создаём реалистичные файлы внутри папки, чтобы Проводник показал иконки, типы и размеры
    with open(os.path.join(dist_dir, "GenID_VOLS_SKS.exe"), "wb") as f:
        f.write(b"MZ" + b"\x00" * 1024 * 450)
    with open(os.path.join(dist_dir, "cables_db.json"), "w", encoding="utf-8") as f:
        f.write('{"Подвесной самонесущий": {}}')
    with open(os.path.join(dist_dir, "Инструкция_пользователя.pdf"), "wb") as f:
        f.write(b"%PDF-1.4\n" + b"0" * 1024 * 120)
    with open(os.path.join(internal_dir, "python311.dll"), "wb") as f:
        f.write(b"\x00" * 1024)

    # Открываем реальный Проводник Windows на этой папке
    proc = subprocess.Popen(["explorer", dist_dir])
    time.sleep(2.5)  # Ждём полной отрисовки окна Проводника

    with mss.mss() as sct:
        # Снимаем центральную область экрана 1280x820, где открылось окно Проводника
        mon = sct.monitors[1]
        w = min(1280, mon["width"])
        h = min(820, mon["height"])
        left = (mon["width"] - w) // 2
        top = (mon["height"] - h) // 2
        sct_img = sct.grab({"top": top, "left": left, "width": w, "height": h})
        mss.tools.to_png(sct_img.rgb, sct_img.size, output=filename)
    print(f"Снят Проводник Windows: {filename}")
    try:
        proc.terminate()
    except Exception:
        pass


def create_dummy_attachments() -> list:
    """Создаёт 3 реалистичных файла приложений (СРО, Сертификат, Поверка) для Вкладки 7."""
    os.makedirs("demo_attachments", exist_ok=True)
    files_spec = [
        ("Выписка из реестра членов СРО № 0412-2026", "Vypiska_SRO_MTS.pdf", (30, 80, 150)),
        ("Сертификат соответствия на кабель КОС-ОКС", "Sertifikat_Kabel_OKS.pdf", (20, 120, 80)),
        ("Свидетельство о поверке рефлектометра OTDR", "Poverka_OTDR_2026.png", (160, 90, 20)),
    ]
    result = []
    for title, fname, color in files_spec:
        fpath = os.path.abspath(os.path.join("demo_attachments", fname))
        img = Image.new("RGB", (800, 1100), (255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.rectangle([(40, 40), (760, 1060)], outline=color, width=6)
        draw.rectangle([(40, 40), (760, 140)], fill=color)
        draw.ellipse([(520, 820), (680, 980)], outline=(30, 90, 200), width=4)  # Имитация синей печати
        if fname.endswith(".pdf"):
            img.save(fpath, "PDF")
        else:
            img.save(fpath, "PNG")
        result.append((title, fpath))
    return result


def generate_demo_map_scheme(img_path: str):
    """Генерирует детализированный ситуационный план местности / здания для Вкладки 6."""
    img = Image.new("RGB", (1100, 720), (236, 240, 233))
    draw = ImageDraw.Draw(img)
    # Дороги и кварталы (имитация подложки Яндекс.Карт)
    draw.rectangle([(0, 290), (1100, 355)], fill=(255, 255, 255), outline=(210, 210, 210), width=2)
    draw.rectangle([(480, 0), (545, 720)], fill=(255, 255, 255), outline=(210, 210, 210), width=2)
    # Здания
    draw.rectangle([(120, 90), (420, 250)], fill=(226, 222, 213), outline=(175, 170, 160), width=3)
    draw.rectangle([(600, 390), (960, 620)], fill=(226, 222, 213), outline=(175, 170, 160), width=3)
    # Внутренние перегородки здания клиента
    draw.rectangle([(620, 410), (780, 600)], outline=(140, 140, 140), width=2)
    draw.rectangle([(780, 410), (940, 600)], outline=(140, 140, 140), width=2)
    img.save(img_path, "PNG")


def build_sample_pdf_and_render(app, out_png: str):
    """Собирает реальный PDF с приложенными СРО/сертификатами и рендерит превью."""
    sample_pdf = "sample_id_output.pdf"
    info = {k: v.get() for k, v in app.inputs.items()}
    info["include_vols"] = True
    info["cable_category"] = app.cable_cat_var.get()
    info["total_phys_m"] = int(float(info.get("phys_length_m", "240")))
    info["total_opt_m"] = round(app.otdr_1550[0]["length_m"], 1) if app.otdr_1550 else 242.1

    nodes = [e.get() for e in app.node_entries]
    segments = [
        {"drum": e[0].get(), "got_m": int(e[1].get() or 120), "length_m": int(e[2].get() or 120), "cable_kind": e[3].get()}
        for _, e in app.seg_rows
    ]
    fibers = [
        {"num": e[0].get(), "module_color": e[1].get(), "fiber_color": e[2].get(), "port_b": e[3].get(), "note": e[4].get()}
        for _, e in app.fiber_rows
    ]
    rack_cfg = {
        "enabled": True,
        "mode": "constructor",
        "image_path": "",
        "total_u": int(app.rack_u_ent.get() or 18),
        "items": [
            {"u_start": int(u.get() or 1), "u_height": int(h.get() or 1), "name": n.get(), "highlight": hl.get()}
            for _, u, h, n, hl in app.rack_rows
        ],
    }
    cross_cfg = {
        "name": app.cross_name_ent.get(),
        "port_type": app.cross_type_var.get(),
        "ports": int(app.cross_ports_ent.get() or 16),
    }
    sks_key = app.sks_cable_var.get()
    full_j = list(getattr(app, "_full_sks_journal_cache", []))
    sks_cfg = {
        "enabled": True,
        "ports_per_panel": int(app.sks_ppp_var.get()),
        "cat_label": SKS_CABLE_LIBRARY.get(sks_key, {}).get("cat", "Cat.5e"),
        "cable_mark": sks_key.split("(")[0].strip(),
        "journal": full_j,
        "fluke": generate_fluke_test_results(full_j, sks_key),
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
        pix = doc[p_idx].get_pixmap(dpi=150)
        mode = "RGBA" if pix.alpha else "RGB"
        pages_pil.append(Image.frombytes(mode, [pix.width, pix.height], pix.samples).convert("RGB"))
    doc.close()

    canvas = Image.new("RGB", (TARGET_W, TARGET_H), (35, 39, 46))
    gap = 40
    max_h = 980
    scaled = []
    for p_img in pages_pil:
        ratio = max_h / p_img.height
        scaled.append(p_img.resize((int(p_img.width * ratio), max_h), Image.Resampling.LANCZOS))

    total_w = sum(im.width for im in scaled) + gap * (len(scaled) - 1)
    cur_x = (TARGET_W - total_w) // 2
    for im in scaled:
        canvas.paste(im, (cur_x, (TARGET_H - max_h) // 2))
        cur_x += im.width + gap

    canvas.save(out_png, "PNG")
    print(f"Сформирован скриншот итогового PDF: {out_png}")


def capture_all_screens():
    """Этап 1: Симуляция Проводника, импорта файлов и захват всех 7 вкладок."""
    # 01. Реальный Проводник Windows с папкой _internal и cables_db.json
    capture_simulated_explorer("01_folder.png")

    app = ExecutiveDocApp()
    app.geometry("1280x840")
    app.update()
    time.sleep(0.8)

    # 02. Главное окно при запуске
    grab_window(app, "02_main_top.png")

    # 03. Вкладка 1: Вводим марку на 16 ОВ, длину 240 м, 1 муфту и запускаем автозаполнение
    app.inputs["cable_mark"].delete(0, "end")
    app.inputs["cable_mark"].insert(0, "КОС-ОКС-16(4x4)G.652D-Д/Н-7 кН")
    app.inputs["phys_length_m"].delete(0, "end")
    app.inputs["phys_length_m"].insert(0, "240")
    app.inputs["splice_count"].delete(0, "end")
    app.inputs["splice_count"].insert(0, "1")
    app.auto_calculate_project(silent=True)
    grab_window(app, "03_tab1_info.png")

    # 04. Вкладка 2: ВОЛС Трасса и Барабаны (уже заполнена с 1 муфтой и 2 барабанами)
    app.tabview.set("2. ВОЛС: Трасса и Барабаны")
    grab_window(app, "04_tab2_route.png")

    # 05. Вкладка 3: ВОЛС Разварка и OTDR (симулируем загрузку реальных .sor файлов)
    app.tabview.set("3. ВОЛС: Разварка и OTDR")
    app.otdr_1550 = [generate_theoretical_otdr(i + 1, 240.0, 1550, 1) for i in range(16)]
    app.otdr_1310 = [generate_theoretical_otdr(i + 1, 240.0, 1310, 1) for i in range(16)]
    for item in app.otdr_1550:
        item["synthetic"] = False  # Показываем статус "из .sor"
    for item in app.otdr_1310:
        item["synthetic"] = False
    app._update_otdr_status()
    grab_window(app, "05_tab3_fibers.png")

    # 06. Вкладка 4: СКС Журнал (симулируем генерацию на 48 портов)
    app.tabview.set("4. СКС: Журнал и Панели")
    app.sks_ports_ent.delete(0, "end")
    app.sks_ports_ent.insert(0, "48")
    app.auto_generate_sks()
    grab_window(app, "06_tab4_sks.png")

    # 07. Вкладка 5: Стойка 19" и Кросс (симулируем импорт спецификации шкафа 18U)
    app.tabview.set("5. Стойка 19\" и Кросс")
    app.rack_u_ent.delete(0, "end")
    app.rack_u_ent.insert(0, "18")
    for r, *_ in app.rack_rows:
        r.destroy()
    app.rack_rows.clear()
    for it in (
        (1, 1, "Блок силовых розеток 19\" 8xSchuko", False),
        (3, 2, "Источник бесперебойного питания ИБП 1500ВА", False),
        (6, 1, "Коммутатор доступа ПАО «МТС» 48G", False),
        (8, 1, "Оптический кросс КРС-16/16 SC/APC (проект.)", True),
        (10, 2, "Патч-панель СКС 48 портов Cat.5e (проект.)", True),
        (13, 1, "Кабельный организатор 19\" 1U (проект.)", True),
    ):
        app.add_rack_row(it)
    grab_window(app, "07_tab5_rack.png")

    # 08. Вкладка 6: Схемы зданий и Фото (симулируем карту, трассы ВОЛС/СКС, знаки и выноску)
    app.tabview.set("6. Схемы зданий и Фото")
    demo_plan = os.path.abspath("demo_map_plan.png")
    generate_demo_map_scheme(demo_plan)
    app.scheme_editor._append_image(demo_plan, "Схема расположения зданий — Участок трассы", "Схема расположения зданий / Генплан")
    app.scheme_editor.items[0]["shapes"] = {
        "lines": [
            {"kind": "proj", "pts": [(270, 250), (270, 320), (510, 320), (510, 480), (650, 480)]},
            {"kind": "sks", "pts": [(650, 480), (850, 480), (850, 550)]},
        ],
        "markers": [
            {"type": "pole", "pt": (270, 250)},
            {"type": "splice", "pt": (510, 320)},
            {"type": "node", "pt": (650, 480)},
            {"type": "rj45", "pt": (850, 550)},
        ],
        "callouts": [
            {"pt": (510, 320), "offset": (45, -75), "text": "Промежуточная муфта МОГ-1 на опоре", "bbox": None},
            {"pt": (650, 480), "offset": (-190, 65), "text": "Серверная: Кросс КРС-16 и стойка 19\"", "bbox": None},
        ],
    }
    app.scheme_editor.redraw()
    grab_window(app, "08_tab6_schemes.png")

    # 09. Вкладка 7: Приложения (симулируем добавление сканов СРО, Сертификата и Поверки)
    app.tabview.set("7. Приложения (СРО / Паспорта)")
    for att_title, att_path in create_dummy_attachments():
        app._add_att_row(att_title, att_path)
    grab_window(app, "09_tab7_attach.png")

    # 10. Итоговый PDF со всеми сшитыми разделами
    build_sample_pdf_and_render(app, "10_result_pdf.png")
    app.destroy()


def prepare_base_image(img_path: str) -> Image.Image:
    """Масштабирует скриншот под 1920x1080 с сохранением пропорций на тёмном фоне."""
    bg = Image.new("RGB", (TARGET_W, TARGET_H), (30, 30, 30))
    if not os.path.exists(img_path):
        print(f"[Внимание] Файл не найден: {img_path} — будет использован тёмный фон.")
        return bg
    img = Image.open(img_path).convert("RGB")
    img.thumbnail((TARGET_W, TARGET_H), Image.Resampling.LANCZOS)
    x = (TARGET_W - img.width) // 2
    y = (TARGET_H - img.height) // 2
    bg.paste(img, (x, y))
    return bg


def create_zoom_clip(img_path: str, duration: float, zoom_end: float = 1.06) -> VideoClip:
    """Создаёт видеоклип с плавным приближением (эффект живой камеры)."""
    base_img = prepare_base_image(img_path)

    def make_frame(t):
        progress = t / max(0.01, duration)
        scale = 1.0 + (zoom_end - 1.0) * progress
        new_w = int(TARGET_W * scale)
        new_h = int(TARGET_H * scale)
        resized = base_img.resize((new_w, new_h), Image.Resampling.BILINEAR)
        left = (new_w - TARGET_W) // 2
        top = (new_h - TARGET_H) // 2
        cropped = resized.crop((left, top, left + TARGET_W, top + TARGET_H))
        return np.array(cropped)

    return VideoClip(make_frame, duration=duration)


def render_video():
    """Этап 2: Сборка MP4-видео из скриншотов и 4 аудиофайлов."""
    all_clips = []
    for audio_file, slides in BLOCKS:
        if not os.path.exists(audio_file):
            raise FileNotFoundError(f"Не найден аудиофайл: {audio_file}")

        audio = AudioFileClip(audio_file)
        total_dur = audio.duration

        block_clips = []
        for idx, (img_file, weight) in enumerate(slides):
            z_end = 1.05 if idx % 2 == 0 else 1.02
            clip = create_zoom_clip(img_file, duration=total_dur * weight, zoom_end=z_end)
            block_clips.append(clip)

        block_video = concatenate_videoclips(block_clips, method="compose").with_audio(audio)
        all_clips.append(block_video)

    final_video = concatenate_videoclips(all_clips, method="compose")
    final_video.write_videofile(
        "GenID_VOLS_SKS_Video_Manual.mp4",
        fps=FPS,
        codec="libx264",
        audio_codec="aac"
    )
    print("Готово! Видео сохранено как GenID_VOLS_SKS_Video_Manual.mp4")


if __name__ == "__main__":
    capture_all_screens()
    render_video()
