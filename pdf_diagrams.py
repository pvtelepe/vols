import math
import textwrap
import matplotlib.patches as patches
import numpy as np

def fit_text_in_box(
    ax,
    x,
    y,
    text,
    max_width_mm,
    base_fontsize=8.0,
    min_fontsize=4.5,
    max_lines=3,
    ha="left",
    va="center",
    fontweight="normal",
    style="normal",
):
  if not text:
    return
  clean_text = " ".join(str(text).split())
  safe_w = max(2.0, float(max_width_mm) - 1.2)

  for fs in np.arange(base_fontsize, min_fontsize - 0.1, -0.5):
    char_w_mm = fs * 0.235
    max_chars = max(4, int(safe_w / char_w_mm))
    if max_lines == 1:
      if len(clean_text) <= max_chars:
        ax.text(
            x, y, clean_text, ha=ha, va=va,
            fontsize=float(fs), fontweight=fontweight, style=style,
        )
        return
    else:
      wrapped = textwrap.wrap(
          clean_text, width=max_chars, break_long_words=True, break_on_hyphens=True
      )
      if len(wrapped) <= max_lines:
        ax.text(
            x, y, "\n".join(wrapped), ha=ha, va=va,
            fontsize=float(fs), fontweight=fontweight, style=style, linespacing=1.08,
        )
        return

  char_w_mm = min_fontsize * 0.235
  max_chars = max(4, int(safe_w / char_w_mm))
  if max_lines == 1:
    final_str = textwrap.shorten(clean_text, width=max_chars, placeholder="..")
  else:
    wrapped = textwrap.wrap(
        clean_text, width=max_chars, break_long_words=True, break_on_hyphens=True
    )
    if len(wrapped) > max_lines:
      wrapped = wrapped[:max_lines]
      wrapped[-1] = wrapped[-1][: max(1, max_chars - 2)] + ".."
    final_str = "\n".join(wrapped)
  ax.text(
      x, y, final_str, ha=ha, va=va,
      fontsize=float(min_fontsize), fontweight=fontweight, style=style, linespacing=1.08,
  )


def draw_skeleton_and_lengths(ax, nodes, segments, cable_mark, mode="skeleton"):
    """
    Рисует векторную схему трассы:
    mode='skeleton' -> ВОЛС-ПТ-3 (Скелетная схема)
    mode='lengths_pt' -> ВОЛС-ПТ-4 (Строительные длины и муфты)
    mode='lengths_pte' -> ВОЛС-ПТЭ-4 (Строительные длины на магистрали)
    """
    if not nodes:
        nodes = ["Узел А (Опора / Коммутатор)", "Узел Б (Кросс клиента)"]
    if not segments:
        segments = [{"length_m": 170, "opt_length_m": 172, "drum": "1"}]

    n_count = len(nodes)
    x_start, x_end = 45.0, 252.0
    xs = np.linspace(x_start, x_end, max(2, n_count))
    y_line = 125.0

    for i in range(len(xs) - 1):
        x1, x2 = float(xs[i]), float(xs[i + 1])
        ax.plot([x1 + 5, x2 - 5], [y_line, y_line], color="black", linewidth=1.3)
        seg = segments[i] if i < len(segments) else segments[-1]
        phys_l = seg.get("length_m", 170)
        opt_l = seg.get("opt_length_m", phys_l)
        mid_x = (x1 + x2) / 2.0

        if mode == "skeleton":
            ax.text(mid_x, y_line + 3.5, cable_mark, ha="center", va="bottom", fontsize=8.5, style="italic")
            # Размерная линия сверху (L каб)
            ax.plot([x1 + 5, x1 + 5], [y_line + 14, y_line + 19], color="black", linewidth=0.9)
            ax.plot([x2 - 5, x2 - 5], [y_line + 14, y_line + 19], color="black", linewidth=0.9)
            ax.annotate("", xy=(x2 - 5, y_line + 16.5), xytext=(x1 + 5, y_line + 16.5),
                        arrowprops=dict(arrowstyle="<->", lw=0.9, color="black"))
            ax.text(mid_x, y_line + 18, f"L каб={phys_l} м", ha="center", va="bottom", fontsize=8.5, style="italic")

            # Размерная линия снизу (L опт)
            ax.plot([x1 + 5, x1 + 5], [y_line - 12, y_line - 17], color="black", linewidth=0.9)
            ax.plot([x2 - 5, x2 - 5], [y_line - 12, y_line - 17], color="black", linewidth=0.9)
            ax.annotate("", xy=(x2 - 5, y_line - 14.5), xytext=(x1 + 5, y_line - 14.5),
                        arrowprops=dict(arrowstyle="<->", lw=0.9, color="black"))
            ax.text(mid_x, y_line - 13.5, f"L опт={opt_l} м", ha="center", va="bottom", fontsize=8.5, style="italic")
        else:
            lbl = f"строит. длина {i + 1}" if mode == "lengths_pte" else f"{phys_l}"
            ax.text(mid_x, y_line + 3.5, f"{phys_l}", ha="center", va="bottom", fontsize=8.5, style="italic")
            ax.plot([x1 + 5, x1 + 5], [y_line + 14, y_line + 19], color="black", linewidth=0.9)
            ax.plot([x2 - 5, x2 - 5], [y_line + 14, y_line + 19], color="black", linewidth=0.9)
            ax.annotate("", xy=(x2 - 5, y_line + 16.5), xytext=(x1 + 5, y_line + 16.5),
                        arrowprops=dict(arrowstyle="<->", lw=0.9, color="black"))
            ax.text(mid_x, y_line + 18, lbl, ha="center", va="bottom", fontsize=8.5, style="italic")

    # Отрисовка узлов (Опора/запас, Муфты, Кросс)
    for idx, x in enumerate(xs):
        node_name = nodes[idx] if idx < len(nodes) else f"Точка {idx + 1}"
        if idx == 0:
            # Оптический запас (двойной круг с заливкой внутри)
            ax.add_patch(patches.Circle((x, y_line), 3.5, fill=False, edgecolor="black", linewidth=1.1))
            ax.add_patch(patches.Circle((x, y_line), 1.6, fill=True, facecolor="black"))
            fit_text_in_box(ax, x, y_line + 9.5, node_name, max_width_mm=55, base_fontsize=8.0, max_lines=3, ha="center")
        elif idx == len(xs) - 1:
            # Оптический кросс (прямоугольник)
            ax.add_patch(patches.Rectangle((x - 5, y_line - 2.5), 14, 5, fill=False, edgecolor="black", linewidth=1.1))
            fit_text_in_box(ax, x + 2, y_line + 9.5, node_name, max_width_mm=60, base_fontsize=8.0, max_lines=3, ha="center")
        else:
            # Промежуточная муфта (ромб / капсула)
            ax.add_patch(patches.Rectangle((x - 4, y_line - 2.5), 8, 5, fill=True, facecolor="#dddddd", edgecolor="black", linewidth=1.1))
            fit_text_in_box(ax, x, y_line + 9.5, node_name, max_width_mm=50, base_fontsize=8.0, max_lines=3, ha="center")
def draw_fiber_distribution(ax, nodes, fibers, cable_mark):
  """Форма ВОЛС-ПТ-6: Схема распределения ОВ по модулям."""
  start_node = nodes[0] if nodes else "Узел А"
  end_node = nodes[-1] if len(nodes) > 1 else "Узел Б"

  fit_text_in_box(
      ax,
      95,
      165,
      start_node,
      max_width_mm=65,
      base_fontsize=8.5,
      max_lines=3,
      ha="center",
  )
  fit_text_in_box(
      ax,
      202,
      165,
      end_node,
      max_width_mm=65,
      base_fontsize=8.5,
      max_lines=3,
      ha="center",
  )

  # Пунктирные границы узлов
  ax.add_patch(
      patches.Rectangle(
          (55, 85),
          80,
          68,
          fill=False,
          edgecolor="black",
          linewidth=0.8,
          linestyle="--",
      )
  )
  ax.add_patch(
      patches.Rectangle(
          (162, 85),
          80,
          68,
          fill=False,
          edgecolor="black",
          linewidth=0.8,
          linestyle="--",
      )
  )

  # Центральный блок кабеля
  ax.add_patch(
      patches.Rectangle(
          (126, 95), 45, 48, fill=False, edgecolor="black", linewidth=1.1
      )
  )
  fit_text_in_box(
      ax,
      148.5,
      119,
      cable_mark,
      max_width_mm=42,
      base_fontsize=8.5,
      max_lines=3,
      ha="center",
      style="italic",
  )

  # Ввод кабеля слева и справа
  ax.plot([108, 126], [138, 138], color="black", linewidth=1.0)
  ax.plot([108, 126], [116, 116], color="black", linewidth=1.0)
  ax.plot([171, 189], [138, 138], color="black", linewidth=1.0)
  ax.plot([171, 189], [116, 116], color="black", linewidth=1.0)
  ax.text(
      117, 139.5, "модули", ha="center", va="bottom", fontsize=7, style="italic"
  )
  ax.text(
      180, 139.5, "модули", ha="center", va="bottom", fontsize=7, style="italic"
  )

  # Вывод волокон (до 16 штук) и кроссовые розетки справа
  show_fibers = fibers[:16]
  y_top = 136.0
  step_y = min(3.8, 36.0 / max(1, len(show_fibers)))

  ax.text(98, y_top + 2.5, "ОВ", ha="center", va="bottom", fontsize=7.5)
  ax.text(199, y_top + 2.5, "ОВ", ha="center", va="bottom", fontsize=7.5)

  # Блок кросса справа
  cross_h = max(16.0, len(show_fibers) * step_y + 4)
  ax.add_patch(
      patches.Rectangle(
          (224, y_top - cross_h + 2),
          14,
          cross_h,
          fill=False,
          edgecolor="black",
          linewidth=0.9,
      )
  )
  ax.plot(
      list((230, 230)),
      list((y_top - cross_h + 2, y_top + 2)),
      color="black",
      linewidth=0.7,
  )


  for idx, fib in enumerate(show_fibers):
    fy = y_top - idx * step_y
    lbl = f"{fib.get('num', idx + 1)} {fib.get('fiber_color', '')}"
    ax.plot([86, 108], [fy, fy], color="black", linewidth=0.7)
    ax.text(97, fy + 0.4, lbl, ha="center", va="bottom", fontsize=6.5)

    ax.plot([189, 224], [fy, fy], color="black", linewidth=0.7)
    ax.text(203, fy + 0.4, lbl, ha="center", va="bottom", fontsize=6.5)
    # Сварка (кружок) и номер порта в кроссе
    ax.add_patch(
        patches.Circle(
            (227, fy), 0.7, fill=False, edgecolor="black", linewidth=0.7
        )
    )
    port_num = fib.get("port_b", str(idx + 1))
    ax.text(234, fy, str(port_num), ha="center", va="center", fontsize=6.5)


def draw_cross_facade(
    ax, cross_title, port_type, total_ports, used_ports, target_desc
):
  """Форма ВОЛС-ПТ-7 (лист 2): Схема расположения розеток на оптическом кроссе."""
  ax.text(
      105,
      245,
      "Схема расположения розеток на оптическом кроссе",
      ha="center",
      va="center",
      fontsize=12,
      fontweight="bold",
      style="italic",
  )
  ax.text(
      105,
      237,
      cross_title,
      ha="center",
      va="center",
      fontsize=10.5,
      style="italic",
  )
  ax.text(
      105,
      230,
      f"Тип разъемов {port_type}",
      ha="center",
      va="center",
      fontsize=10.5,
      style="italic",
  )

  # Корпус 19" кросса
  bx, by, bw, bh = 35.0, 200.0, 140.0, 16.0
  ax.add_patch(
      patches.Rectangle(
          (bx, by), bw, bh, fill=False, edgecolor="black", linewidth=1.1
      )
  )

  cols = min(24, max(8, int(total_ports)))
  port_w = 3.2
  port_h = 4.6
  gap = min(2.2, (82.0 - cols * port_w) / max(1, cols))
  start_x = bx + 6.0
  py = by + (bh - port_h) / 2.0

  for p in range(1, cols + 1):
    px = start_x + (p - 1) * (port_w + gap)
    is_used = p in used_ports
    ax.add_patch(
        patches.Rectangle(
            (px, py),
            port_w,
            port_h,
            fill=is_used,
            facecolor="#00e600" if is_used else "white",
            edgecolor="black",
            linewidth=0.8,
        )
    )
    ax.text(
        px + port_w / 2.0,
        py + port_h + 1.5,
        str(p),
        ha="center",
        va="bottom",
        fontsize=6.5,
        style="italic",
    )

  # Сплайс-окно / шильдик справа на фасаде кросса
  label_x = start_x + cols * (port_w + gap) + 4.0
  if label_x + 12 < bx + bw:
    ax.add_patch(
        patches.Rectangle(
            (label_x, py),
            bx + bw - label_x - 6.0,
            port_h,
            fill=False,
            edgecolor="black",
            linewidth=0.8,
        )
    )

  # Легенда занятых портов
  if used_ports:
    p_min, p_max = min(used_ports), max(used_ports)
    p_str = (
        f"Порты {p_min}–{p_max}" if p_min != p_max else f"Порт {p_min}"
    )
    ax.text(
        bx,
        by - 15,
        f"{p_str} — {target_desc}",
        ha="left",
        va="center",
        fontsize=9.5,
        style="italic",
    )


def draw_rack_facade(ax, total_u, rack_items, rack_title="Телекоммуникационный шкаф 19\""):
  """Отрисовка фасада 19" стойки по юнитам (настраиваемый лист)."""
  ax.text(
      105,
      268,
      f"Схема размещения оборудования в стойке ({rack_title}, {total_u}U)",
      ha="center",
      va="center",
      fontsize=11.5,
      fontweight="bold",
      style="italic",
  )

  total_u = max(6, min(42, int(total_u)))
  rx, ry_top, rw = 48.0, 252.0, 92.0
  u_h_mm = min(8.5, 195.0 / total_u)
  rh = total_u * u_h_mm

  # Внешний контур шкафа
  ax.add_patch(
      patches.Rectangle(
          (rx - 4, ry_top - rh - 4),
          rw + 8,
          rh + 8,
          fill=False,
          edgecolor="black",
          linewidth=1.4,
      )
  )
  ax.add_patch(
      patches.Rectangle(
          (rx, ry_top - rh),
          rw,
          rh,
          fill=False,
          edgecolor="black",
          linewidth=0.9,
      )
  )

  # Сетка юнитов
  for u in range(1, total_u + 1):
    uy = ry_top - u * u_h_mm
    ax.plot(
        [rx, rx + rw],
        [uy, uy],
        color="#cccccc",
        linewidth=0.4,
        linestyle=":",
    )
    ax.text(
        rx - 6,
        uy + u_h_mm / 2.0,
        f"{u}U",
        ha="right",
        va="center",
        fontsize=6.5,
        color="#444444",
    )

  # Установленное оборудование
  for item in rack_items:
    u_s = max(1, min(total_u, int(item.get("u_start", 1))))
    u_cnt = max(1, min(total_u - u_s + 1, int(item.get("u_height", 1))))
    name = item.get("name", "Оборудование")
    hl = bool(item.get("highlight", False))

    by = ry_top - (u_s + u_cnt - 1) * u_h_mm
    bh = u_cnt * u_h_mm
    ax.add_patch(
        patches.Rectangle(
            (rx, by),
            rw,
            bh,
            fill=True,
            facecolor="#d9f2d9" if hl else "#f2f2f2",
            edgecolor="#cc0000" if hl else "black",
            linewidth=1.2 if hl else 0.8,
        )
    )
    fit_text_in_box(
        ax,
        rx + rw / 2.0,
        by + bh / 2.0,
        name,
        max_width_mm=rw - 4,
        base_fontsize=7.5,
        min_fontsize=5.5,
        max_lines=2,
        ha="center",
        fontweight="bold" if hl else "normal",
    )
def draw_sks_patch_panels_facade(
    ax, total_ports: int, ports_per_panel: int, used_ports_set: set, cat_label: str = "Cat.5e"
):
  """Отрисовка фасада медных патч-панелей RJ-45 (по 24/48 портов, для СКС)."""
  ax.text(
      105,
      270,
      f"Схема расположения портов на коммутационных патч-панелях СКС ({cat_label})",
      ha="center",
      va="center",
      fontsize=11.0,
      fontweight="bold",
      style="italic",
  )

  total_ports = max(1, int(total_ports))
  ports_per_panel = 48 if int(ports_per_panel) >= 48 else 24
  panel_count = math.ceil(total_ports / ports_per_panel)

  y_top = 252.0
  panel_gap = 28.0 if ports_per_panel == 24 else 38.0

  for p_idx in range(panel_count):
    if y_top < 35.0:
      break
    p_num = p_idx + 1
    rows_in_panel = 2 if ports_per_panel == 48 else 1
    bh = 15.0 * rows_in_panel
    bx, bw = 18.0, 174.0
    by = y_top - bh

    ax.text(
        bx,
        y_top + 2.5,
        f"Патч-панель ПП-{p_num} ({ports_per_panel} портов RJ-45, {cat_label})",
        ha="left",
        va="bottom",
        fontsize=8.5,
        fontweight="bold",
        style="italic",
    )
    ax.add_patch(
        patches.Rectangle(
            (bx, by), bw, bh, fill=False, edgecolor="black", linewidth=1.1
        )
    )

    cols = 24
    pw, ph = 5.0, 5.2
    gap = (bw - 12.0 - cols * pw) / max(1, cols - 1)
    start_x = bx + 6.0

    for r in range(rows_in_panel):
      py = y_top - 9.5 - r * 14.0
      for c in range(cols):
        local_port = r * 24 + c + 1
        global_port = p_idx * ports_per_panel + local_port
        if global_port > total_ports:
          break
        px = start_x + c * (pw + gap)
        is_used = global_port in used_ports_set
        ax.add_patch(
            patches.Rectangle(
                (px, py),
                pw,
                ph,
                fill=is_used,
                facecolor="#38bdf8" if is_used else "white",
                edgecolor="black",
                linewidth=0.7,
            )
        )
        ax.text(
            px + pw / 2.0,
            py + ph + 1.0,
            f"{local_port:02d}",
            ha="center",
            va="bottom",
            fontsize=5.2,
        )

    y_top = by - (panel_gap - bh)

def draw_rack_image_page(ax, pil_img, rack_title: str = "Фасад телекоммуникационной стойки 19\""):
  """Вставляет загруженную картинку/скриншот стойки на лист ИД."""
  ax.text(
      105,
      270,
      rack_title,
      ha="center",
      va="center",
      fontsize=11.5,
      fontweight="bold",
      style="italic",
  )
  if pil_img is None:
    ax.text(105, 150, "Изображение стойки не загружено", ha="center", va="center", fontsize=10)
    return

  arr = np.asarray(pil_img)
  ih, iw = arr.shape[:2]
  box_x, box_y, box_w, box_h = 18.0, 24.0, 174.0, 236.0
  sc = min(box_w / iw, box_h / ih)
  dw, dh = iw * sc, ih * sc
  x0 = box_x + (box_w - dw) / 2.0
  y0 = box_y + (box_h - dh) / 2.0
  ax.imshow(arr, extent=list((x0, x0 + dw, y0, y0 + dh)), aspect="auto")
