import math
import os
import textwrap
from tkinter import filedialog, messagebox
import urllib.parse
import webbrowser
import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont, ImageGrab, ImageTk

SCHEME_CATEGORIES = (
    "Схема расположения зданий / Генплан",
    "План этажа (ВОЛС)",
    "План этажа (СКС / розетки)",
    "Фотомонтаж / Узел связи",
)

def render_annotated_pil(image_path: str, shapes: dict) -> Image.Image | None:
  """Отрисовывает линии (ВОЛС/СКС), условные знаки и выноски поверх изображения."""
  if not image_path or not os.path.exists(image_path):
    return None
  try:
    img = Image.open(image_path).convert("RGB")
  except Exception:
    return None

  draw = ImageDraw.Draw(img)
  font_size = max(16, int(img.width * 0.015))
  font = ImageFont.load_default()
  for fp in (
      r"C:\Windows\Fonts\arial.ttf",
      "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
      "/System/Library/Fonts/Supplemental/Arial.ttf",
  ):
    if os.path.exists(fp):
      try:
        font = ImageFont.truetype(fp, font_size)
        break
      except Exception:
        pass

  line_w = max(3, int(img.width * 0.0035))

  # 1. Линии трассы: proj = ВОК проект (красный), dem = ВОК демонтаж (синий с Х), sks = витая пара СКС (бирюзово-синий)
  for line in shapes.get("lines", []):
    pts = line.get("pts", [])
    kind = line.get("kind", "proj")
    if kind == "proj":
      color = (220, 20, 20)
    elif kind == "sks":
      color = (14, 116, 144)
    else:
      color = (20, 60, 210)
    if len(pts) < 2:
      continue
    for i in range(len(pts) - 1):
      x1, y1 = pts[i]
      x2, y2 = pts[i + 1]
      dist = math.hypot(x2 - x1, y2 - y1)
      if dist == 0:
        continue
      dashes = max(1, int(dist / 20))
      for j in range(0, dashes, 2):
        t1, t2 = j / dashes, min((j + 1) / dashes, 1.0)
        sx, sy = x1 + (x2 - x1) * t1, y1 + (y2 - y1) * t1
        ex, ey = x1 + (x2 - x1) * t2, y1 + (y2 - y1) * t2
        draw.line(list(((sx, sy), (ex, ey))), fill=color, width=line_w)
      if kind == "dem":
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        xr = max(6, line_w * 2)
        draw.line(list(((mx - xr, my - xr), (mx + xr, my + xr))), fill=color, width=line_w)
        draw.line(list(((mx - xr, my + xr), (mx + xr, my - xr))), fill=color, width=line_w)

  # 2. Условные знаки (опора, муфта/запас, кросс/шкаф, розетка RJ-45)
  for mk in shapes.get("markers", []):
    x, y = mk.get("pt", (0, 0))
    mk_type = mk.get("type", "node")
    r = max(8, int(img.width * 0.008))
    if mk_type == "pole":
      draw.ellipse(list(((x - r, y - r), (x + r, y + r))), outline=(0, 0, 0), fill=(255, 255, 255), width=3)
    elif mk_type == "splice":
      draw.ellipse(list(((x - r, y - r), (x + r, y + r))), outline=(220, 20, 20), fill=(255, 255, 255), width=3)
      draw.ellipse(list(((x - r // 2, y - r // 2), (x + r // 2, y + r // 2))), fill=(220, 20, 20))
    elif mk_type == "rj45":
      draw.rectangle(list(((x - r, y - r), (x + r, y + r))), outline=(14, 116, 144), fill=(224, 242, 254), width=3)
      draw.text((x - r // 2, y - r // 2), "R", fill=(14, 116, 144), font=font)
    else:
      draw.rectangle(list(((x - r, y - r // 2), (x + r, y + r // 2))), outline=(220, 20, 20), width=3)

  # 3. Выноски с перетаскиваемым текстовым блоком
  for callout in shapes.get("callouts", []):
    x, y = callout.get("pt", (50, 50))
    dx, dy = callout.get("offset", (40, -60))
    text = callout.get("text", "")
    ox = max(8, min(img.width - 120, x + dx))
    oy = max(8, min(img.height - 40, y + dy))
    wrapped = "\n".join(textwrap.wrap(text, width=38)) if text else " "
    x0, y0, x1, y1 = draw.multiline_textbbox((ox, oy), wrapped, font=font)
    pad = 6
    box = (x0 - pad, y0 - pad, x1 + pad, y1 + pad)
    ax_pt = max(box[0], min(x, box[2]))
    ay_pt = max(box[1], min(y, box[3]))
    draw.line(list(((x, y), (ax_pt, ay_pt))), fill=(20, 60, 200), width=max(2, line_w - 1))
    draw.ellipse(list(((x - 4, y - 4), (x + 4, y + 4))), fill=(220, 20, 20))
    draw.rectangle(list(box), fill=(255, 255, 255), outline=(0, 0, 0), width=2)
    draw.multiline_text((ox, oy), wrapped, fill=(0, 0, 0), font=font)
    callout["bbox"] = box

  return img

class SchemeEditorFrame(ctk.CTkFrame):
  """Виджет вкладки для работы со схемами зданий, планами этажей, фото и Яндекс.Картами."""

  def __init__(self, master, get_address_cb):
    super().__init__(master)
    self.get_address_cb = get_address_cb
    self.items = []
    self.active_idx = -1
    self.mode = "line_proj"
    self.scale_factor = 1.0
    self.tk_image = None
    self.dragging_callout = None
    self.drag_start = (0, 0)

    self._build_ui()

  def _build_ui(self):
    top_bar = ctk.CTkFrame(self)
    top_bar.pack(fill="x", padx=5, pady=4)

    ctk.CTkButton(top_bar, text="📂 Добавить схему / фото", width=165, command=self.add_files).pack(side="left", padx=3)
    ctk.CTkButton(
        top_bar, text="🌍 Яндекс.Карты", width=125, fg_color="#d97706", hover_color="#b45309",
        command=self.open_yandex_maps
    ).pack(side="left", padx=3)
    ctk.CTkButton(
        top_bar, text="📋 Вставить скрин (Буфер)", width=165, fg_color="#1f8b4c", hover_color="#145c32",
        command=self.paste_from_clipboard
    ).pack(side="left", padx=3)

    ctk.CTkLabel(top_bar, text="Тип листа:").pack(side="left", padx=(8, 2))
    self.cat_var = ctk.StringVar(value=SCHEME_CATEGORIES[0])
    self.cat_menu = ctk.CTkOptionMenu(
        top_bar, variable=self.cat_var, values=list(SCHEME_CATEGORIES), width=220, command=self.on_cat_change
    )
    self.cat_menu.pack(side="left", padx=3)

    ctk.CTkButton(
        top_bar, text="🗑 Удалить", width=85, fg_color="#a83232", command=self.delete_current_item
    ).pack(side="right", padx=3)

    tools_bar = ctk.CTkFrame(self)
    tools_bar.pack(fill="x", padx=5, pady=3)

    for label, m_key, col in (
        ("➖ ВОК (проект)", "line_proj", "#b32424"),
        ("✖ ВОК (демонтаж)", "line_dem", "#1f538d"),
        ("➖ СКС (витая пара)", "line_sks", "#0e7490"),
        ("⭕ Опора", "mk_pole", "#444444"),
        ("🎯 Муфта / Запас", "mk_splice", "#444444"),
        ("🟥 Кросс / Шкаф", "mk_node", "#444444"),
        ("🔌 Розетка RJ-45", "mk_rj45", "#0e7490"),
        ("💬 Выноска", "callout", "#0f766e"),
    ):
      ctk.CTkButton(
          tools_bar, text=label, width=112, fg_color=col,
          command=lambda k=m_key: self.set_mode(k)
      ).pack(side="left", padx=2)

    ctk.CTkButton(tools_bar, text="↩ Отмена", width=72, fg_color="#555555", command=self.undo_last).pack(side="right", padx=2)

    meta_bar = ctk.CTkFrame(self)
    meta_bar.pack(fill="x", padx=5, pady=3)

    ctk.CTkLabel(meta_bar, text="Заголовок листа:").pack(side="left", padx=(4, 2))
    self.title_entry = ctk.CTkEntry(meta_bar, width=250)
    self.title_entry.pack(side="left", padx=3, fill="x", expand=True)
    self.title_entry.bind("<KeyRelease>", self.on_title_change)

    ctk.CTkLabel(meta_bar, text="Текст выноски:").pack(side="left", padx=(8, 2))
    self.callout_entry = ctk.CTkEntry(meta_bar, width=250)
    self.callout_entry.insert(0, "Прокладка кабеля по зданию")
    self.callout_entry.pack(side="left", padx=3, fill="x", expand=True)

    body = ctk.CTkFrame(self)
    body.pack(fill="both", expand=True, padx=5, pady=4)

    self.list_scroll = ctk.CTkScrollableFrame(body, width=215)
    self.list_scroll.pack(side="left", fill="y", padx=(0, 5))

    self.canvas = ctk.CTkCanvas(body, bg="#262626", highlightthickness=0)
    self.canvas.pack(side="left", fill="both", expand=True)
    self.canvas.bind("<ButtonPress-1>", self.on_press)
    self.canvas.bind("<B1-Motion>", self.on_drag)
    self.canvas.bind("<ButtonRelease-1>", self.on_release)
    self.canvas.bind("<ButtonPress-3>", self.on_right_click)
  def _line_kind_from_mode(self, mode: str) -> str:
    if mode == "line_proj":
      return "proj"
    if mode == "line_sks":
      return "sks"
    return "dem"

  def set_mode(self, mode: str):
    self.mode = mode
    if self.active_idx >= 0 and mode in ("line_proj", "line_dem", "line_sks"):
      self.items[self.active_idx]["shapes"]["lines"].append(
          {"kind": self._line_kind_from_mode(mode), "pts": []}
      )

  def open_yandex_maps(self):
    addr = self.get_address_cb().strip()
    if not addr:
      addr = "Нижний Новгород"
    params = urllib.parse.urlencode({"mode": "search", "text": addr, "z": "18"})
    base_url = "https://" + "yandex.ru" + "/maps/?"
    webbrowser.open(base_url + params)

  def paste_from_clipboard(self):
    try:
      grabbed = ImageGrab.grabclipboard()
      if isinstance(grabbed, Image.Image):
        os.makedirs("temp_maps", exist_ok=True)
        fname = f"scheme_clip_{len(self.items) + 1}.png"
        save_p = os.path.abspath(os.path.join("temp_maps", fname))
        grabbed.convert("RGB").save(save_p, "PNG")
        self._append_image(save_p, f"Схема расположения зданий ({len(self.items) + 1})", SCHEME_CATEGORIES[0])
      else:
        messagebox.showinfo(
            "Буфер пуст",
            "Сделайте скриншот карты или чертежа (Win + Shift + S) и нажмите эту кнопку снова.",
        )
    except Exception as e:
      messagebox.showerror("Ошибка буфера", f"Не удалось вставить скриншот:\n{e}")

  def add_files(self):
    paths = filedialog.askopenfilenames(
        title="Выберите схемы зданий, планы этажей или фото",
        filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp")],
    )
    for p in paths:
      base = os.path.splitext(os.path.basename(p))[0]
      self._append_image(p, f"{self.cat_var.get()} — {base}", self.cat_var.get())

  def _append_image(self, path: str, title: str, category: str):
    self.items.append({
        "title": title,
        "category": category,
        "path": path,
        "shapes": {"lines": [], "markers": [], "callouts": []},
    })
    self.select_item(len(self.items) - 1)

  def refresh_list_ui(self):
    for w in self.list_scroll.winfo_children():
      w.destroy()
    for idx, it in enumerate(self.items):
      fg = "#1f538d" if idx == self.active_idx else "#3a3a3a"
      btn = ctk.CTkButton(
          self.list_scroll,
          text=f"{idx + 1}. {it['title'][:22]}",
          fg_color=fg,
          anchor="w",
          command=lambda i=idx: self.select_item(i),
      )
      btn.pack(fill="x", pady=2)

  def select_item(self, idx: int):
    if 0 <= idx < len(self.items):
      self.active_idx = idx
      self.title_entry.delete(0, "end")
      self.title_entry.insert(0, self.items[idx]["title"])
      self.cat_var.set(self.items[idx].get("category", SCHEME_CATEGORIES[0]))
    else:
      self.active_idx = -1
      self.title_entry.delete(0, "end")
    self.refresh_list_ui()
    self.redraw()

  def on_title_change(self, event=None):
    if 0 <= self.active_idx < len(self.items):
      self.items[self.active_idx]["title"] = self.title_entry.get()
      self.refresh_list_ui()

  def on_cat_change(self, new_cat: str):
    if 0 <= self.active_idx < len(self.items):
      self.items[self.active_idx]["category"] = new_cat

  def delete_current_item(self):
    if 0 <= self.active_idx < len(self.items):
      self.items.pop(self.active_idx)
      new_idx = min(self.active_idx, len(self.items) - 1)
      self.select_item(new_idx)

  def undo_last(self):
    if not (0 <= self.active_idx < len(self.items)):
      return
    shapes = self.items[self.active_idx]["shapes"]
    if self.mode in ("line_proj", "line_dem", "line_sks") and shapes["lines"]:
      if shapes["lines"][-1]["pts"]:
        shapes["lines"][-1]["pts"].pop()
      else:
        shapes["lines"].pop()
    elif self.mode.startswith("mk_") and shapes["markers"]:
      shapes["markers"].pop()
    elif self.mode == "callout" and shapes["callouts"]:
      shapes["callouts"].pop()
    self.redraw()

  def on_right_click(self, event):
    if 0 <= self.active_idx < len(self.items) and self.mode in ("line_proj", "line_dem", "line_sks"):
      shapes = self.items[self.active_idx]["shapes"]
      shapes["lines"].append({"kind": self._line_kind_from_mode(self.mode), "pts": []})

  def on_press(self, event):
    if not (0 <= self.active_idx < len(self.items)):
      return
    ox = int(event.x / self.scale_factor)
    oy = int(event.y / self.scale_factor)
    shapes = self.items[self.active_idx]["shapes"]

    for idx in range(len(shapes["callouts"]) - 1, -1, -1):
      bbox = shapes["callouts"][idx].get("bbox")
      if bbox and bbox[0] <= ox <= bbox[2] and bbox[1] <= oy <= bbox[3]:
        self.dragging_callout = idx
        self.drag_start = (ox, oy)
        return

    if self.mode in ("line_proj", "line_dem", "line_sks"):
      kind = self._line_kind_from_mode(self.mode)
      if not shapes["lines"] or shapes["lines"][-1]["kind"] != kind:
        shapes["lines"].append({"kind": kind, "pts": []})
      shapes["lines"][-1]["pts"].append((ox, oy))
    elif self.mode.startswith("mk_"):
      shapes["markers"].append({"type": self.mode[3:], "pt": (ox, oy)})
    elif self.mode == "callout":
      shapes["callouts"].append({
          "pt": (ox, oy),
          "offset": (45, -65),
          "text": self.callout_entry.get(),
          "bbox": None,
      })

    self.redraw()

  def on_drag(self, event):
    if self.dragging_callout is None or not (0 <= self.active_idx < len(self.items)):
      return
    ox = int(event.x / self.scale_factor)
    oy = int(event.y / self.scale_factor)
    dx, dy = ox - self.drag_start[0], oy - self.drag_start[1]
    self.drag_start = (ox, oy)
    c = self.items[self.active_idx]["shapes"]["callouts"][self.dragging_callout]
    c["offset"] = (c["offset"][0] + dx, c["offset"][1] + dy)
    self.redraw()

  def on_release(self, event):
    self.dragging_callout = None

  def redraw(self):
    self.canvas.delete("all")
    if not (0 <= self.active_idx < len(self.items)):
      return
    it = self.items[self.active_idx]
    pil_img = render_annotated_pil(it["path"], it["shapes"])
    if not pil_img:
      return
    cw = max(600, self.canvas.winfo_width())
    ch = max(420, self.canvas.winfo_height())
    self.scale_factor = min(cw / pil_img.width, ch / pil_img.height)
    resized = pil_img.resize(
        (int(pil_img.width * self.scale_factor), int(pil_img.height * self.scale_factor)),
        Image.Resampling.LANCZOS,
    )
    self.tk_image = ImageTk.PhotoImage(resized)
    self.canvas.create_image(0, 0, anchor="nw", image=self.tk_image)

  def export_state(self) -> list:
    return self.items

  def load_state(self, items: list):
    self.items = items or []
    self.select_item(0 if self.items else -1)
