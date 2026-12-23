import math
import os
import tempfile
import textwrap
import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from pypdf import PdfReader, PdfWriter

from pdf_diagrams import (
    draw_cross_facade,
    draw_fiber_distribution,
    draw_rack_facade,
    draw_rack_image_page,
    draw_skeleton_and_lengths,
    draw_sks_patch_panels_facade,
    fit_text_in_box,
)
from scheme_editor import render_annotated_pil
from sor_and_calc import CABLE_LIBRARY

plt.rcParams["font.sans-serif"] = ["Arial", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

def new_page(landscape=False):
  w, h = (297.0, 210.0) if landscape else (210.0, 297.0)
  fig = plt.figure(figsize=(w / 25.4, h / 25.4))
  ax = fig.add_axes(list((0, 0, 1, 1)))
  ax.set_xlim(0, w)
  ax.set_ylim(0, h)
  ax.axis("off")
  return fig, ax, w, h

def draw_header_footer(ax, w, h, info, form_code="", page_num=None, show_signed=False):
  top_y = h - 7.0
  left_x = 12.0
  right_x = w - 12.0

  fit_text_in_box(
      ax, left_x, top_y,
      f"Подключение клиента: {info['address']}",
      max_width_mm=w - 65, base_fontsize=7.5, max_lines=1, ha="left",
  )
  fit_text_in_box(
      ax, left_x, top_y - 3.8,
      f"Участок: {info['route_title']}",
      max_width_mm=w - 65, base_fontsize=7.5, max_lines=1, ha="left",
  )
  if form_code:
    ax.text(right_x, top_y - 1.5, f"Форма {form_code}", ha="right", va="center", fontsize=7.5, style="italic")

  if show_signed:
    ax.text(left_x, 8.0, "Составил _________________________", ha="left", va="center", fontsize=8.0, style="italic")

  if page_num is not None:
    ax.text(right_x, 8.0, f"- {page_num} -", ha="right", va="center", fontsize=8.0, style="italic")

def draw_section_title_page(pdf, info, main_title, is_main_cover=False, show_cable_stats=True):
  fig, ax, w, h = new_page(landscape=False)
  if is_main_cover:
    ax.text(105, 282, info["contractor"], ha="center", va="center", fontsize=11, style="italic")
    ax.text(105, 205, main_title, ha="center", va="center", fontsize=18, fontweight="bold", style="italic")
    ax.text(105, 188, "Подключение клиента:", ha="center", va="center", fontsize=12, style="italic")
    fit_text_in_box(ax, 105, 179, info["address"], max_width_mm=170, base_fontsize=12, max_lines=2, ha="center")
    ax.text(105, 14, f"г. {info['city']} {info['year']} г.", ha="center", va="center", fontsize=9.5, style="italic")
  else:
    ax.text(14, 286, f"Подключение клиента: {info['address']}", ha="left", va="center", fontsize=7.5, style="italic")
    ax.text(14, 282, f"Строительно-монтажная организация: {info['contractor']}", ha="left", va="center", fontsize=7.5, style="italic")

    ax.text(105, 248, main_title, ha="center", va="center", fontsize=15, fontweight="bold", style="italic")
    ax.text(105, 238, "Кабельной линии связи на участке:", ha="center", va="center", fontsize=11, style="italic")
    fit_text_in_box(ax, 105, 230, info["route_title"], max_width_mm=180, base_fontsize=11, max_lines=2, ha="center")

    if show_cable_stats:
      l_total_m = str(info["total_phys_m"])
      lines = [
          f"Марка кабеля — {info['cable_mark']}",
          f"Длина трассы — {l_total_m} м",
          f"Длина кабеля (всего) — {l_total_m} м в том числе:",
          f"Подвесной линейный — {info.get('len_air_m', '0')} м",
          f"По зданию — {info.get('len_building_m', l_total_m)} м",
          f"В грунте — {info.get('len_ground_m', '0')} м",
          f"В канализации — {info.get('len_duct_m', '0')} м",
          f"Под водой — {info.get('len_water_m', '0')} м",
      ]
      y = 198.0
      for ln in lines:
        ax.text(24, y, ln, ha="left", va="center", fontsize=9.5, style="italic")
        y -= 5.5


    ax.text(24, 130, f"Год прокладки — {info['year']} г.", ha="left", va="center", fontsize=9.5, style="italic")
    ax.text(24, 124, f"Документация составлена — {info['date_full']} г.", ha="left", va="center", fontsize=9.5, style="italic")

    ax.text(24, 98, "Ответственный представитель подрядчика", ha="left", va="center", fontsize=9.0, style="italic")
    ax.text(24, 90, info["contractor"], ha="left", va="center", fontsize=9.5, style="italic")
    ax.plot(list((24, 85)), list((87, 87)), color="black", linewidth=0.7)

    ax.text(132, 90, info["signer_name"], ha="center", va="center", fontsize=9.5, style="italic")
    ax.plot(list((115, 150)), list((87, 87)), color="black", linewidth=0.7)
    ax.text(153, 89, "/", ha="center", va="center", fontsize=11)
    ax.plot(list((156, 182)), list((87, 87)), color="black", linewidth=0.7)
    ax.text(185, 89, "/", ha="center", va="center", fontsize=11)

    ax.text(24, 76, "Ответственный исполнитель", ha="left", va="center", fontsize=9.0, style="italic")
    ax.plot(list((24, 85)), list((65, 65)), color="black", linewidth=0.7)
    ax.plot(list((115, 150)), list((65, 65)), color="black", linewidth=0.7)
    ax.text(153, 67, "/", ha="center", va="center", fontsize=11)
    ax.plot(list((156, 182)), list((65, 65)), color="black", linewidth=0.7)
    ax.text(185, 67, "/", ha="center", va="center", fontsize=11)

    ax.text(105, 14, f"г. {info['city']} {info['year']} г.", ha="center", va="center", fontsize=8.5, style="italic")

  pdf.savefig(fig)
  plt.close(fig)

def draw_table_grid(ax, x_cols, y_top, row_heights, cell_texts, bold_rows=None, align_cols=None):
  bold_rows = bold_rows or set()
  align_cols = align_cols or {}
  y = y_top
  for r_idx, base_rh in enumerate(row_heights):
    row_data = cell_texts[r_idx] if r_idx < len(cell_texts) else []
    # Проверяем, нужно ли увеличить высоту строки под многострочный текст
    max_est_lines = 1
    for c_idx in range(len(x_cols) - 1):
      txt = str(row_data[c_idx]) if c_idx < len(row_data) else ""
      col_w = (x_cols[c_idx + 1] - x_cols[c_idx]) - 2.0
      chars_per_ln = max(4, int(col_w / (6.5 * 0.235)))
      est_l = max(1, math.ceil(len(txt) / chars_per_ln))
      max_est_lines = max(max_est_lines, min(3, est_l))

    rh = max(base_rh, max_est_lines * 3.4 + 2.2)

    ax.add_patch(
        patches.Rectangle(
            (x_cols[0], y - rh), x_cols[-1] - x_cols[0], rh,
            fill=False, edgecolor="black", linewidth=0.7,
        )
    )
    for c_idx in range(len(x_cols) - 1):
      if c_idx > 0:
        ax.plot(list((x_cols[c_idx], x_cols[c_idx])), list((y - rh, y)), color="black", linewidth=0.7)
      txt = str(row_data[c_idx]) if c_idx < len(row_data) else ""
      if not txt:
        continue
      ha = align_cols.get(c_idx, "center")
      tx = x_cols[c_idx] + 1.5 if ha == "left" else (x_cols[c_idx] + x_cols[c_idx + 1]) / 2.0
      fw = "bold" if r_idx in bold_rows else "normal"
      fit_text_in_box(
          ax, tx, y - rh / 2.0, txt,
          max_width_mm=(x_cols[c_idx + 1] - x_cols[c_idx]) - 1.5,
          base_fontsize=7.2, min_fontsize=4.5, max_lines=3, ha=ha, fontweight=fw,
      )
    y -= rh
  return y

def draw_otdr_grid_page(pdf, info, otdr_chunk, page_num):
  fig, ax, w, h = new_page(landscape=False)
  ax.text(
      105, 284,
      "Рефлектограммы измерений затухания ОВ смонтированных участков",
      ha="center", va="center", fontsize=12.5, fontweight="bold", style="italic",
  )
  ax.text(105, 277, "А-В", ha="center", va="center", fontsize=10, style="italic")

  slot_w, slot_h = 88.0, 62.0
  cols_x = list((14.0, 108.0))
  rows_y = list((210.0, 145.0, 80.0, 15.0))

  for idx, item in enumerate(otdr_chunk[:8]):
    r, c = idx // 2, idx % 2
    bx, by = cols_x[c], rows_y[r]
    ax.add_patch(patches.Rectangle((bx, by), slot_w, slot_h, fill=False, edgecolor="#666666", linewidth=0.6))
    ax.add_patch(patches.Rectangle((bx + 1, by + slot_h - 5), 52, 4, fill=True, facecolor="#1e5aa8", edgecolor="none"))
    ax.text(bx + 2, by + slot_h - 3, f"Файл: {item.get('filename', '')[:22]}", ha="left", va="center", fontsize=5.2, color="white")

    sub_ax = fig.add_axes(list(((bx + 7) / w, (by + 16) / h, 45.0 / w, (slot_h - 23) / h)))
    if item.get("distances_m") and item.get("levels_db"):
      dists_km = list(d / 1000.0 for d in item["distances_m"])
      sub_ax.plot(dists_km, item["levels_db"], color="#111111", linewidth=0.6)
    sub_ax.grid(True, linestyle=":", linewidth=0.35, alpha=0.8)
    sub_ax.tick_params(labelsize=4.5, pad=1)
    sub_ax.set_ylabel("дБ", fontsize=4.8, labelpad=1)

    px, py = bx + 55.0, by + slot_h - 2.0
    ax.add_patch(patches.Rectangle((px, py - 3.5), 31.5, 3.5, fill=True, facecolor="#1e5aa8", edgecolor="black", linewidth=0.4))
    ax.text(px + 1, py - 1.8, "Параметр         Значение", ha="left", va="center", fontsize=4.8, color="white")

    params = (
        ("Длина ОВ", f"{item.get('length_m', 0) / 1000.0:.3f} км"),
        ("Диапазон", f"{item.get('range_m', 1250) / 1000.0:.3f} км"),
        ("Длина волны", f"{item.get('wavelength', '1550 нм')}"),
        ("Импульс", f"{item.get('pulse_ns', 30)} нс"),
        ("Затухание", f"{item.get('attn_db_km', 0):.3f} дБ/км"),
        ("Полн. потери", f"{item.get('total_loss_db', 0):.3f} дБ"),
        ("Коэф. прелом.", f"{item.get('ior', 1.4683)}"),
        ("Дата", f"{info.get('date_full', '')}"),
    )
    cur_y = py - 3.5
    for k, v in params:
      ax.add_patch(patches.Rectangle((px, cur_y - 3.3), 31.5, 3.3, fill=False, edgecolor="#999999", linewidth=0.3))
      ax.text(px + 0.8, cur_y - 1.7, k, ha="left", va="center", fontsize=4.5)
      ax.text(px + 30.8, cur_y - 1.7, v, ha="right", va="center", fontsize=4.5)
      cur_y -= 3.3

    ax.text(
        bx + 2, by + 9.5,
        f"№1: 0.000 км  |  №2: {item.get('length_m', 0) / 1000.0:.3f} км   Потери: {item.get('total_loss_db', 0):.3f} дБ",
        ha="left", va="center", fontsize=5.0,
    )

  if page_num is not None:
    ax.text(w - 12, 8.0, f"- {page_num} -", ha="right", va="center", fontsize=8.0, style="italic")
  pdf.savefig(fig)
  plt.close(fig)

def draw_cable_specs_page(pdf, info, page_num):
  fig, ax, w, h = new_page(landscape=False)
  draw_header_footer(ax, w, h, info, "ВОЛС-ПТЭ-3", page_num, show_signed=True)
  ax.text(105, 268, "Технические данные и особенности конструкции проложенного кабеля", ha="center", va="center", fontsize=11.5, fontweight="bold", style="italic")
  ax.text(105, 261, info["cable_mark"], ha="center", va="center", fontsize=11, style="italic")

  spec = CABLE_LIBRARY.get(info.get("cable_category", ""), list(CABLE_LIBRARY.values())[0])
  ax.add_patch(patches.Rectangle((16, 172), 178, 80, fill=True, facecolor="#25639a", edgecolor="black", linewidth=0.8))
  ax.add_patch(patches.Rectangle((30, 200), 48, 24, fill=True, facecolor="#1f2937", edgecolor="white", linewidth=0.8))
  ax.add_patch(patches.Rectangle((78, 203), 38, 18, fill=True, facecolor="#e5d5b7", edgecolor="black", linewidth=0.6))
  ax.add_patch(patches.Rectangle((116, 206), 34, 12, fill=True, facecolor="#2563eb", edgecolor="white", linewidth=0.6))
  ax.add_patch(patches.Rectangle((150, 210), 32, 4, fill=True, facecolor="#f3f4f6", edgecolor="black", linewidth=0.6))
  ax.text(105, 180, spec["layers"], ha="center", va="center", fontsize=7.5, color="white", fontweight="bold")

  wrapped_desc = "\n".join(textwrap.wrap(spec["desc"], width=95))
  ax.text(16, 165, wrapped_desc, ha="left", va="top", fontsize=8.5, style="italic")

  ttx_rows = (
      ("Диапазон рабочих температур", spec["temp_work"]),
      ("Механическая прочность на разрыв", "указана в марке кабеля"),
      ("Температура монтажа", spec["temp_mount"]),
      ("Максимально допустимое раздавливающее усилие", spec["crush"]),
      ("Радиус изгиба кабеля при прокладке и эксплуатации", spec["bend_cable"]),
      ("Длина участка осевого закручивания под угол ±360°", spec["twist"]),
      ("Допустимый радиус изгиба в канализации", spec["bend_duct"]),
      ("Допустимый статический радиус изгиба модуля", spec["bend_module"]),
  )
  cy = 132.0
  for k, v in ttx_rows:
    ax.text(22, cy, k, ha="left", va="center", fontsize=8.5, style="italic")
    ax.text(115, cy, v, ha="left", va="center", fontsize=8.5, style="italic")
    cy -= 7.2
  pdf.savefig(fig)
  plt.close(fig)

def draw_sks_section_pages(pdf, info, sks_cfg, start_p_num):
  """Раздел СКС: Титульный лист, Фасад патч-панелей, многостраничный Кабельный журнал и Протокол Fluke."""
  p_num = start_p_num
  journal = sks_cfg.get("journal", [])
  fluke_res = sks_cfg.get("fluke", [])
  ports_per_panel = int(sks_cfg.get("ports_per_panel", 24))
  cat_label = sks_cfg.get("cat_label", "Cat.5e")

  draw_section_title_page(pdf, info, "Структурированная кабельная система (СКС)", show_cable_stats=False)
  p_num += 1

  fig, ax, w, h = new_page(landscape=False)
  draw_header_footer(ax, w, h, info, "СКС-ПТ-1", p_num, show_signed=True)
  used_set = set(range(1, len(journal) + 1))
  draw_sks_patch_panels_facade(ax, len(journal), ports_per_panel, used_set, cat_label)
  pdf.savefig(fig)
  plt.close(fig)
  p_num += 1

  rows_per_page = 32
  j_chunks = list(journal[i : i + rows_per_page] for i in range(0, max(1, len(journal)), rows_per_page))
  x_kj = list((12.0, 26.0, 50.0, 74.0, 120.0, 174.0, 198.0))
  for ch_idx, chunk in enumerate(j_chunks):
    fig, ax, w, h = new_page(landscape=False)
    draw_header_footer(ax, w, h, info, "СКС-КЖ-2", p_num)
    sub_t = f" (Лист {ch_idx + 1} из {len(j_chunks)})" if len(j_chunks) > 1 else ""
    ax.text(105, 274, f"Кабельный журнал СКС{sub_t}", ha="center", va="center", fontsize=11.5, fontweight="bold", style="italic")
    kj_rows = [["№", "Порт ПП", "Розетка", "Помещение / РМ", "Марка кабеля", "Длина, м"]]
    for idx_r, r in enumerate(chunk, start=ch_idx * rows_per_page + 1):
      kj_rows.append([
          str(idx_r), r.get("port_id", ""), r.get("outlet_id", ""),
          r.get("room", ""), r.get("cable_mark", "")[:32], str(r.get("length_m", "")),
      ])
    draw_table_grid(ax, x_kj, 260.0, [8.0] + [7.2] * (len(kj_rows) - 1), kj_rows, bold_rows={0}, align_cols={3: "left", 4: "left"})
    pdf.savefig(fig)
    plt.close(fig)
    p_num += 1

  f_chunks = list(fluke_res[i : i + rows_per_page] for i in range(0, max(1, len(fluke_res)), rows_per_page))
  x_fl = list((12.0, 32.0, 52.0, 72.0, 94.0, 120.0, 148.0, 174.0, 198.0))
  for ch_idx, chunk in enumerate(f_chunks):
    fig, ax, w, h = new_page(landscape=False)
    draw_header_footer(ax, w, h, info, "СКС-ПТЭ-3", p_num)
    sub_t = f" (Лист {ch_idx + 1} из {len(f_chunks)})" if len(f_chunks) > 1 else ""
    ax.text(105, 274, f"Протокол сертификации линий СКС (Fluke DSX-5000){sub_t}", ha="center", va="center", fontsize=11.0, fontweight="bold", style="italic")
    fl_rows = [["Порт ПП", "Розетка", "Длина, м", "Задерж., нс", "IL, дБ", "NEXT, дБ", "RL, дБ", "Статус"]]
    for r in chunk:
      fl_rows.append([
          r.get("port_id", ""), r.get("outlet_id", ""), str(r.get("length_m", "")),
          str(r.get("prop_delay_ns", "")), str(r.get("il_db", "")).replace(".", ","),
          str(r.get("next_db", "")).replace(".", ","), str(r.get("rl_db", "")).replace(".", ","),
          r.get("result", "PASS"),
      ])
    draw_table_grid(ax, x_fl, 260.0, [8.0] + [7.2] * (len(fl_rows) - 1), fl_rows, bold_rows={0})
    pdf.savefig(fig)
    plt.close(fig)
    p_num += 1

  return p_num

def _append_attachments_and_calc_pages(writer: PdfWriter, attachments: list) -> list:
  info_list = []
  for att in attachments:
    path = att.get("path", "")
    title = att.get("title", "Приложение")
    if not path or not os.path.exists(path):
      continue
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
      try:
        reader = PdfReader(path)
        for p in reader.pages:
          writer.add_page(p)
        info_list.append((title, len(reader.pages)))
      except Exception:
        pass
    elif ext in (".png", ".jpg", ".jpeg", ".bmp"):
      tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf").name
      with PdfPages(tmp_pdf) as tmp_pp:
        fig, ax, w, h = new_page(landscape=False)
        pil = Image.open(path).convert("RGB")
        arr = np.asarray(pil)
        ih, iw = arr.shape[:2]
        sc = min(186.0 / iw, 265.0 / ih)
        dw, dh = iw * sc, ih * sc
        ax.imshow(arr, extent=list(((w - dw) / 2, (w + dw) / 2, (h - dh) / 2, (h + dh) / 2)), aspect="auto")
        tmp_pp.savefig(fig)
        plt.close(fig)
      reader = PdfReader(tmp_pdf)
      writer.add_page(reader.pages[0])
      info_list.append((title, 1))
      try:
        os.remove(tmp_pdf)
      except Exception:
        pass
  return info_list
def build_executive_pdf(
    output_pdf: str,
    info: dict,
    nodes: list,
    segments: list,
    fibers: list,
    otdr_1310: list,
    otdr_1550: list,
    scheme_items: list,
    rack_cfg: dict,
    cross_cfg: dict,
    sks_cfg: dict,
    attachments: list,
):
  """Полная сборка Исполнительной документации (ВОЛС + СКС + Стойка-картинка + Приложения)."""
  att_writer = PdfWriter()
  att_summary = _append_attachments_and_calc_pages(att_writer, attachments)

  has_vols = bool(info.get("include_vols", True))
  has_sks = bool(sks_cfg.get("enabled", False))
  has_rack = bool(rack_cfg.get("enabled", False))

  otdr_all = otdr_1550 + otdr_1310
  otdr_pages_cnt = max(1, math.ceil(len(otdr_all) / 8)) if otdr_all else 0
  scheme_pages_cnt = max(1, math.ceil(len(scheme_items) / 2)) if scheme_items else 1

  sks_journal = sks_cfg.get("journal", [])
  sks_table_pages = max(1, math.ceil(len(sks_journal) / 32)) if has_sks else 0

  cur_p = 3
  def next_range(cnt):
    nonlocal cur_p
    if cnt <= 0:
      return "-"
    s, e = cur_p, cur_p + cnt - 1
    cur_p += cnt
    return str(s) if s == e else f"{s}–{e}"

  opis_sections = []

  if has_vols:
    opis_pt = [
        ("1", "Титульный лист паспорта трассы ВОЛС", "1", next_range(1)),
        ("2", "Скелетная схема ВОЛС и основные данные цепей кабеля", "1", next_range(1)),
        ("3", "Схема размещения строительных длин и смонтированных муфт", "1", next_range(1)),
        ("4", "Схемы распределения ОВ", "1", next_range(1)),
        ("5", "Схема расшивки кабеля на участке регенерации", "1", next_range(1)),
        ("6", "Схема расположения розеток на оптическом кроссе", "1", next_range(1)),
    ]
    if has_rack:
      opis_pt.append(("7", "Схема размещения оборудования в стойке 19\"", "1", next_range(1)))
    opis_pt.append((str(len(opis_pt) + 1), "Планы ввода кабеля, схемы зданий и размещения оборудования", str(scheme_pages_cnt), next_range(scheme_pages_cnt)))
    opis_pt.append((str(len(opis_pt) + 1), "Ведомость проложенных строительных длин ВОК", "1", next_range(1)))
    opis_sections.append(("Паспорт трассы ВОЛС", opis_pt))

    opis_pte = [
        ("1", "Титульный лист электрического паспорта", "1", next_range(1)),
        ("2", "Технические данные и особенности конструкции ВОК", "1", next_range(1)),
        ("3", "Схемы размещения на магистрали строительных длин ВОК и муфт", "1", next_range(1)),
        ("4", "Протокол монтажа оптических кроссов", "1", next_range(1)),
    ]
    if otdr_pages_cnt > 0:
      opis_pte.append(("5", "Рефлектограммы измерений затухания ОВ смонтированных участков", str(otdr_pages_cnt), next_range(otdr_pages_cnt)))
    opis_pte.append((str(len(opis_pte) + 1), "Протокол измерения затухания регенерационного участка", "1", next_range(1)))
    opis_sections.append(("Паспорт трассы электрический (ВОЛС)", opis_pte))

  if has_sks:
    opis_sks = [
        ("1", "Титульный лист раздела СКС", "1", next_range(1)),
        ("2", "Схема расположения портов на коммутационных патч-панелях", "1", next_range(1)),
        ("3", "Кабельный журнал СКС", str(sks_table_pages), next_range(sks_table_pages)),
        ("4", "Протокол сертификации линий СКС (Fluke DSX-5000)", str(sks_table_pages), next_range(sks_table_pages)),
    ]
    if not has_vols:
      if has_rack:
        opis_sks.append((str(len(opis_sks) + 1), "Схема размещения оборудования в стойке 19\"", "1", next_range(1)))
      opis_sks.append((str(len(opis_sks) + 1), "Схемы зданий и поэтажные планы прокладки СКС", str(scheme_pages_cnt), next_range(scheme_pages_cnt)))
    opis_sections.append(("Структурированная кабельная система (СКС)", opis_sks))

  opis_rd = []
  if has_vols:
    opis_rd.extend([
        ("1", "Титульный лист рабочей документации", "1", next_range(1)),
        ("2", "Протокол входного контроля строительных длин ВОК", "1", next_range(1)),
        ("3", "Отчет о прокладке ВОК", "1", next_range(1)),
        ("4", "Протокол контроля кабеля после прокладки", "1", next_range(1)),
    ])
  for idx_a, (a_title, a_cnt) in enumerate(att_summary, start=len(opis_rd) + 1):
    opis_rd.append((str(idx_a), a_title, str(a_cnt), next_range(a_cnt)))
  if opis_rd:
    opis_sections.append(("Рабочая документация и приложения", opis_rd))

  body_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf").name
  with PdfPages(body_pdf) as pdf:
    draw_section_title_page(pdf, info, "ИСПОЛНИТЕЛЬНАЯ ДОКУМЕНТАЦИЯ", is_main_cover=True)

    fig, ax, w, h = new_page(landscape=False)
    draw_header_footer(ax, w, h, info, "", page_num=None)
    ax.text(105, 276, "Опись документов", ha="center", va="center", fontsize=13, fontweight="bold", style="italic")

    x_op = list((14.0, 28.0, 128.0, 152.0, 174.0, 198.0))
    rows_op = [["", "", "Кол-во листов", "№ страниц", "Примечание"]]
    bold_op = {0}
    for sec_name, sec_rows in opis_sections:
      bold_op.add(len(rows_op))
      rows_op.append(["", sec_name, "", "", ""])
      for r_num, r_name, r_cnt, r_rng in sec_rows:
        rows_op.append([r_num, r_name, r_cnt, r_rng, ""])

    rh_op = [7.0 if i in bold_op else 6.0 for i in range(len(rows_op))]
    draw_table_grid(ax, x_op, 268.0, rh_op, rows_op, bold_rows=bold_op, align_cols={1: "left"})
    pdf.savefig(fig)
    plt.close(fig)

    p_num = 3

    def render_rack_and_schemes(cur_page):
      if has_rack:
        fig, ax, w, h = new_page(landscape=False)
        draw_header_footer(ax, w, h, info, "ВОЛС-ПТ-7А", cur_page, show_signed=True)
        if rack_cfg.get("mode") == "image" and rack_cfg.get("image_path") and os.path.exists(rack_cfg["image_path"]):
          pil_rk = Image.open(rack_cfg["image_path"]).convert("RGB")
          draw_rack_image_page(ax, pil_rk)
        else:
          draw_rack_facade(ax, rack_cfg.get("total_u", 12), rack_cfg.get("items", []))
        pdf.savefig(fig)
        plt.close(fig)
        cur_page += 1

      for s_idx in range(scheme_pages_cnt):
        fig, ax, w, h = new_page(landscape=True)
        draw_header_footer(ax, w, h, info, "ВОЛС-ПТ-9", cur_page, show_signed=True)
        ax.text(148.5, 195, "Схемы расположения зданий, планы ввода и размещения оборудования", ha="center", va="center", fontsize=11.0, fontweight="bold", style="italic")
        chunk = scheme_items[s_idx * 2 : s_idx * 2 + 2]
        slots_x = list((14.0, 152.0))
        for j, sc_it in enumerate(chunk):
          pil_sc = render_annotated_pil(sc_it["path"], sc_it["shapes"])
          if pil_sc:
            arr = np.asarray(pil_sc)
            ih, iw = arr.shape[:2]
            sc = min(130.0 / iw, 138.0 / ih)
            dw, dh = iw * sc, ih * sc
            x0 = slots_x[j] + (130.0 - dw) / 2.0
            y0 = 42.0 + (138.0 - dh) / 2.0
            ax.imshow(arr, extent=list((x0, x0 + dw, y0, y0 + dh)), aspect="auto")
          fit_text_in_box(ax, slots_x[j] + 65.0, 184.0, sc_it.get("title", ""), max_width_mm=130, base_fontsize=8.5, max_lines=1, ha="center", fontweight="bold")

        if has_vols:
          ax.plot(list((16.0, 30.0)), list((28.0, 28.0)), color="#dc1414", linewidth=1.8, linestyle="--")
          ax.text(33, 28, f"— Кабель ВОЛС ({info['cable_mark']}), проектир.", ha="left", va="center", fontsize=8.0, style="italic")
        if has_sks:
          ax.plot(list((16.0, 30.0)), list((21.0, 21.0)), color="#0e7490", linewidth=1.8, linestyle="--")
          ax.text(33, 21, f"— Кабель СКС ({sks_cfg.get('cable_mark', 'Cat.5e')}), проектир.", ha="left", va="center", fontsize=8.0, style="italic")
        pdf.savefig(fig)
        plt.close(fig)
        cur_page += 1
      return cur_page

    if has_vols:
      draw_section_title_page(pdf, info, "Паспорт трассы")
      p_num += 1

      fig, ax, w, h = new_page(landscape=True)
      draw_header_footer(ax, w, h, info, "ВОЛС-ПТ-3", p_num, show_signed=True)
      ax.text(148.5, 192, "Скелетная схема ВОЛС и основные данные цепей кабеля", ha="center", va="center", fontsize=11.5, fontweight="bold", style="italic")
      draw_skeleton_and_lengths(ax, nodes, segments, info["cable_mark"], mode="skeleton")
      ax.text(14, 24, f"Общая оптическая длина проложенного кабеля = {info['total_opt_m']} м", ha="left", va="center", fontsize=8.5, style="italic")
      ax.text(14, 19, f"Общая физическая длина проложенного кабеля = {info['total_phys_m']} м", ha="left", va="center", fontsize=8.5, style="italic")
      pdf.savefig(fig)
      plt.close(fig)
      p_num += 1

      fig, ax, w, h = new_page(landscape=True)
      draw_header_footer(ax, w, h, info, "ВОЛС-ПТ-4", p_num, show_signed=True)
      ax.text(148.5, 192, "Схема размещения строительных длин и смонтированных муфт", ha="center", va="center", fontsize=11.0, fontweight="bold", style="italic")
      draw_skeleton_and_lengths(ax, nodes, segments, info["cable_mark"], mode="lengths_pt")
      pdf.savefig(fig)
      plt.close(fig)
      p_num += 1

      fig, ax, w, h = new_page(landscape=True)
      draw_header_footer(ax, w, h, info, "ВОЛС-ПТ-6", p_num, show_signed=True)
      ax.text(148.5, 192, "Схема распределения ОВ", ha="center", va="center", fontsize=12, fontweight="bold", style="italic")
      draw_fiber_distribution(ax, nodes, fibers, info["cable_mark"])
      pdf.savefig(fig)
      plt.close(fig)
      p_num += 1

      fig, ax, w, h = new_page(landscape=False)
      draw_header_footer(ax, w, h, info, "ВОЛС-ПТ-7", p_num, show_signed=True)
      ax.text(105, 274, "Схема расшивки кабеля на участке регенерации", ha="center", va="center", fontsize=11.5, fontweight="bold", style="italic")
      x_sw = list((12.0, 28.0, 56.0, 78.0, 100.0, 148.0, 164.0, 182.0, 198.0))
      sw_rows = [["№ ОВ", "Кабель", "Модуль", "Волокно", "Направление", "Порт Б", "Модуль Б", "Длина, м"]]
      for f in fibers[:24]:
        sw_rows.append([f.get("num", ""), info["cable_mark"], f.get("module_color", ""), f.get("fiber_color", ""), nodes[0] if nodes else "", f.get("port_b", ""), f.get("module_color", ""), str(info["total_phys_m"])])
      draw_table_grid(ax, x_sw, 258.0, list((7.0,)) + list((6.5,)) * (len(sw_rows) - 1), sw_rows, bold_rows={0})
      pdf.savefig(fig)
      plt.close(fig)
      p_num += 1

      fig, ax, w, h = new_page(landscape=False)
      draw_header_footer(ax, w, h, info, "ВОЛС-ПТ-7", p_num, show_signed=True)
      used_p = list(int(f["port_b"]) for f in fibers if str(f.get("port_b", "")).isdigit())
      draw_cross_facade(
          ax,
          f"Фасад кросса {cross_cfg.get('name', 'КРС-16/8')}",
          cross_cfg.get("port_type", "SC/APC"),
          cross_cfg.get("ports", 8),
          used_p,
          nodes[0] if nodes else "",
      )
      pdf.savefig(fig)
      plt.close(fig)
      p_num += 1

      p_num = render_rack_and_schemes(p_num)

      fig, ax, w, h = new_page(landscape=False)
      draw_header_footer(ax, w, h, info, "ВОЛС-ПТ-14", p_num)
      ax.text(105, 272, "Ведомость проложенных строительных длин ВОК", ha="center", va="center", fontsize=11.5, fontweight="bold", style="italic")
      x_sd = list((12.0, 34.0, 50.0, 102.0, 122.0, 142.0, 160.0, 178.0, 198.0))
      sd_rows = [["№ барабана", "№ стр. дл.", "Смежные участки", "Получено, м", "Проложено, м", "Остаток, м", "Дата", "Тип ВОК"]]
      for idx_s, seg in enumerate(segments, start=1):
        l_p = seg.get("length_m", 170)
        l_g = seg.get("got_m", l_p)
        sd_rows.append([seg.get("drum", "С-339584"), str(idx_s), info["route_title"][:28], str(l_g), str(l_p), str(max(0, l_g - l_p)), info["date_short"], seg.get("cable_kind", "подвесной")])
      draw_table_grid(ax, x_sd, 256.0, list((8.0,)) + list((7.0,)) * (len(sd_rows) - 1), sd_rows, bold_rows={0})
      pdf.savefig(fig)
      plt.close(fig)
      p_num += 1

      draw_section_title_page(pdf, info, "Паспорт трассы электрический")
      p_num += 1
      draw_cable_specs_page(pdf, info, p_num)
      p_num += 1

      fig, ax, w, h = new_page(landscape=True)
      draw_header_footer(ax, w, h, info, "ВОЛС-ПТЭ-4", p_num, show_signed=True)
      ax.text(148.5, 192, "Схема размещения на магистрали строительных длин ОК и смонтированных муфт", ha="center", va="center", fontsize=11.0, fontweight="bold", style="italic")
      draw_skeleton_and_lengths(ax, nodes, segments, info["cable_mark"], mode="lengths_pte")
      pdf.savefig(fig)
      plt.close(fig)
      p_num += 1

      fig, ax, w, h = new_page(landscape=False)
      draw_header_footer(ax, w, h, info, "ВОЛС-ПТЭ-6", p_num)
      ax.text(105, 272, "Протокол монтажа оптического кросса", ha="center", va="center", fontsize=11.5, fontweight="bold", style="italic")
      x_kr = list((12.0, 26.0, 48.0, 72.0, 88.0, 110.0, 136.0, 174.0, 198.0))
      kr_rows = [["№ ОВ", "Модуль", "Цвет ОВ", "Порт", "Адаптер", "Затух. сварки, дБ", "Адрес", "Опт. длина, км"]]
      for f in fibers[:24]:
        kr_rows.append([f.get("num", ""), f.get("module_color", ""), f.get("fiber_color", ""), f.get("port_b", ""), cross_cfg.get("port_type", "SC/APC"), "0,02", info["address"][:24], f"{info['total_opt_m'] / 1000.0:.3f}"])
      draw_table_grid(ax, x_kr, 258.0, list((8.0,)) + list((6.5,)) * (len(kr_rows) - 1), kr_rows, bold_rows={0})
      pdf.savefig(fig)
      plt.close(fig)
      p_num += 1

      for ch_i in range(otdr_pages_cnt):
        draw_otdr_grid_page(pdf, info, otdr_all[ch_i * 8 : ch_i * 8 + 8], p_num)
        p_num += 1

      fig, ax, w, h = new_page(landscape=False)
      draw_header_footer(ax, w, h, info, "ВОЛС-ПТЭ-8", p_num)
      ax.text(105, 274, "Протокол\nИзмерения затухания ОВ смонтированного кабеля на участке регенерации", ha="center", va="center", fontsize=11.0, fontweight="bold", style="italic")
      y_t = 258.0
      for wl_lbl, o_list in (("1550 нм", otdr_1550), ("1310 нм", otdr_1310)):
        ax.text(14, y_t, f"Установочные параметры: длина волны {wl_lbl}; длительность импульса 30 нс.", ha="left", va="center", fontsize=8.5, style="italic")
        y_t -= 5.0
        x_pr = list((14.0, 32.0, 68.0, 114.0, 158.0, 196.0))
        pr_rows = [["№ ОВ", "Цвет", "Затухание суммарное (дБ)", "Затухание км (дБ/км)", "Опт. длина (км)"]]
        for i_f, f in enumerate(fibers[:12]):
          m = o_list[i_f] if i_f < len(o_list) else {}
          pr_rows.append([
              f.get("num", i_f + 1), f.get("fiber_color", ""),
              f"{m.get('total_loss_db', 0.08):.3f}".replace(".", ","),
              f"{m.get('attn_db_km', 0.22):.3f}".replace(".", ","),
              f"{m.get('length_m', info['total_opt_m']) / 1000.0:.3f}".replace(".", ","),
          ])
        y_t = draw_table_grid(ax, x_pr, y_t, list((8.0,)) + list((6.5,)) * (len(pr_rows) - 1), pr_rows, bold_rows={0}) - 10.0
      pdf.savefig(fig)
      plt.close(fig)
      p_num += 1

    if has_sks:
      p_num = draw_sks_section_pages(pdf, info, sks_cfg, p_num)
      if not has_vols:
        p_num = render_rack_and_schemes(p_num)

    if has_vols:
      draw_section_title_page(pdf, info, "Рабочая документация")
      p_num += 1
      for form_c, title_rd in (
          ("ВОЛС-РД-4", "ПРОТОКОЛ № 1 входного контроля строительной длины ВОК"),
          ("ВОЛС-РД-5", "Отчет о прокладке кабеля"),
          ("ВОЛС-РД-6", "ПРОТОКОЛ № 2 измерения затухания ОВ после прокладки"),
      ):
        fig, ax, w, h = new_page(landscape=False)
        draw_header_footer(ax, w, h, info, form_c, p_num)
        ax.text(105, 272, title_rd, ha="center", va="center", fontsize=11.0, fontweight="bold")
        x_rd = list((14.0, 32.0, 62.0, 94.0, 134.0, 166.0, 196.0))
        rd_rows = [["№ ОВ", "Модуль", "Цвет ОВ", "Затух. А-Б (дБ/км)", "Дата", "Опт. длина, м"]]
        for i_f, f in enumerate(fibers[:16]):
          m = otdr_1550[i_f] if i_f < len(otdr_1550) else {}
          rd_rows.append([f.get("num", i_f + 1), f.get("module_color", ""), f.get("fiber_color", ""), f"{m.get('attn_db_km', 0.195):.3f}".replace(".", ","), info["date_full"], str(info["total_opt_m"])])
        draw_table_grid(ax, x_rd, 256.0, list((8.0,)) + list((6.5,)) * (len(rd_rows) - 1), rd_rows, bold_rows={0})
        pdf.savefig(fig)
        plt.close(fig)
        p_num += 1

  final_writer = PdfWriter()
  body_reader = PdfReader(body_pdf)
  for page in body_reader.pages:
    final_writer.add_page(page)
  for page in att_writer.pages:
    final_writer.add_page(page)

  with open(output_pdf, "wb") as f_out:
    final_writer.write(f_out)

  try:
    os.remove(body_pdf)
  except Exception:
    pass
