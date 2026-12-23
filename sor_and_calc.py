import csv
import json
import math
import os
import random
import re
import struct
import zipfile
import xml.etree.ElementTree as ET
import numpy as np

STANDARD_COLORS = (
    "синий",
    "оранжевый",
    "зеленый",
    "коричневый",
    "серый",
    "белый",
    "красный",
    "черный",
    "желтый",
    "фиолетовый",
    "розовый",
    "бирюзовый",
)

DEFAULT_CABLE_LIBRARY = {
    "Подвесной самонесущий (ОКС / ДПТ / ОКГТ)": {
        "desc": (
            "Применяется для подвеса на опорах связи, линий электропередач, освещения, "
            "контактной сети, между зданиями и сооружениями, а также для прокладки в трубах, "
            "блоках, коллекторах и внутри зданий. Диэлектрическая конструкция с периферийными "
            "силовыми элементами из стеклонитей и центральным диэлектрическим стержнем (ЦСЭ)."
        ),
        "temp_work": "-60°C...+70°C",
        "temp_mount": "-30°C...+50°C",
        "crush": "до 0,3 кН/см",
        "bend_cable": "не менее 15 диаметров кабеля",
        "twist": "не менее 4 метров",
        "bend_duct": "не менее 250 мм",
        "bend_module": "не менее 20 диаметров модуля",
        "layers": "Наружная оболочка из ПЭ | Силовые стеклонити | Модули ПБТ с гелем | ОВ G.652D | ЦСЭ",
    },
    "Подвесной «восьмерка» с выносным тросом (ОКСТ / ДПЛ)": {
        "desc": (
            "Применяется для подвеса на опорах воздушных линий связи, городского электротранспорта, "
            "между зданиями и сооружениями. Конструкция типа «8» с выносным силовым элементом "
            "из стального оцинкованного троса (или стеклопластикового прутка)."
        ),
        "temp_work": "-60°C...+70°C",
        "temp_mount": "-30°C...+50°C",
        "crush": "до 0,4 кН/см",
        "bend_cable": "не менее 20 диаметров кабеля",
        "twist": "не менее 4 метров",
        "bend_duct": "не менее 250 мм",
        "bend_module": "не менее 20 диаметров модуля",
        "layers": "Оболочка ПЭ | Выносной стальной трос | Оптический модуль с гидрофобным гелем | ОВ",
    },
    "В канализацию / грунт с гофроброней (ОКБ / ДПС)": {
        "desc": (
            "Применяется для прокладки в кабельной канализации, трубах, блоках, коллекторах, "
            "туннелях, на мостах и в грунтах всех групп (кроме мерзлотных). Броня из стальной "
            "гофрированной ленты обеспечивает защиту от грызунов и механических воздействий."
        ),
        "temp_work": "-40°C...+50°C",
        "temp_mount": "-10°C...+50°C",
        "crush": "до 0,5 кН/см",
        "bend_cable": "не менее 20 диаметров кабеля",
        "twist": "не менее 4 метров",
        "bend_duct": "не менее 250 мм",
        "bend_module": "не менее 20 диаметров модуля",
        "layers": "Наружная оболочка ПЭ | Стальная гофролента | Внутренняя оболочка | Модули с гелем | ЦСЭ",
    },
    "В грунт с проволочной броней (ОКП / ДПМ / ОМЗКГЦ)": {
        "desc": (
            "Применяется для прокладки непосредственно в грунт всех категорий, включая мерзлотные, "
            "через болота, водные преграды, в кабельной канализации и трубах. Бронированный покров "
            "из стальных оцинкованных проволок."
        ),
        "temp_work": "-50°C...+50°C",
        "temp_mount": "-15°C...+50°C",
        "crush": "до 0,7 кН/см",
        "bend_cable": "не менее 20 диаметров кабеля",
        "twist": "не менее 4 метров",
        "bend_duct": "не менее 300 мм",
        "bend_module": "не менее 20 диаметров модуля",
        "layers": "Наружная оболочка ПЭ | Стальные оцинкованные проволоки | Поясная изоляция | Модули | ЦСЭ",
    },
    "Внутриобъектовый / распределительный (ОКГ / ОКВ / ОВН)": {
        "desc": (
            "Применяется для вертикальной и горизонтальной прокладки внутри зданий и сооружений, "
            "в стояках, кабель-каналах, лотках, за фальшпотолками и для ввода в помещения. "
            "Оболочка из полимерной композиции, не распространяющей горение (нг(А)-HF / LSZH)."
        ),
        "temp_work": "-20°C...+60°C",
        "temp_mount": "-10°C...+50°C",
        "crush": "до 0,2 кН/см",
        "bend_cable": "не менее 10 диаметров кабеля",
        "twist": "не менее 2 метров",
        "bend_duct": "не менее 150 мм",
        "bend_module": "не менее 15 диаметров буфера",
        "layers": "Оболочка нг(А)-HF (LSZH) | Арамидные упрочняющие нити | Волокна в плотном буфере 0,9 мм",
    },
}

CABLE_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cables_db.json")

def load_cable_library() -> dict:
  """Загружает базу кабелей из внешнего файла cables_db.json (создает при первом запуске)."""
  if not os.path.exists(CABLE_DB_PATH):
    try:
      with open(CABLE_DB_PATH, "w", encoding="utf-8") as f:
        json.dump(DEFAULT_CABLE_LIBRARY, f, ensure_ascii=False, indent=2)
    except Exception:
      return dict(DEFAULT_CABLE_LIBRARY)
  try:
    with open(CABLE_DB_PATH, "r", encoding="utf-8") as f:
      data = json.load(f)
      if isinstance(data, dict) and data:
        return data
  except Exception:
    pass
  return dict(DEFAULT_CABLE_LIBRARY)

CABLE_LIBRARY = load_cable_library()


def parse_cable_mark(mark: str) -> dict:
    """Извлекает количество волокон, модулей, тип волокна и усилие из марки кабеля."""
    res = {
        "fiber_count": 8,
        "modules": 2,
        "fibers_per_module": 4,
        "fiber_std": "G.652.D",
        "tensile_kn": "7 кН",
    }
    if not mark:
        return res

    m_mod = re.search(r"\((\d+)\s*[xхXХ*]\s*(\d+)\)", mark)
    if m_mod:
        mods = int(m_mod.group(1))
        fpm = int(m_mod.group(2))
        if mods > 0 and fpm > 0:
            res["modules"] = mods
            res["fibers_per_module"] = fpm
            res["fiber_count"] = mods * fpm
    else:
        m_cnt = re.search(r"[-–](\d{1,3})(?:[А-Яа-яA-Za-z(]|$)", mark)
        if m_cnt:
            cnt = int(m_cnt.group(1))
            if cnt in (1, 2, 4, 6, 8, 12, 16, 24, 32, 36, 48, 64, 72, 96, 144):
                res["fiber_count"] = cnt
                if cnt <= 4:
                    res["modules"] = 1
                    res["fibers_per_module"] = cnt
                elif cnt <= 8:
                    res["modules"] = 2
                    res["fibers_per_module"] = cnt // 2
                elif cnt <= 16:
                    res["modules"] = 4
                    res["fibers_per_module"] = cnt // 4
                else:
                    res["modules"] = math.ceil(cnt / 12)
                    res["fibers_per_module"] = 12

    m_std = re.search(r"(G\.?\s*65\d(?:\.[A-Za-z0-9]+)?)", mark, re.IGNORECASE)
    if m_std:
        res["fiber_std"] = m_std.group(1).upper()

    m_kn = re.search(r"(\d+(?:[.,]\d+)?)\s*кН", mark, re.IGNORECASE)
    if m_kn:
        res["tensile_kn"] = f"{m_kn.group(1)} кН"

    return res


def get_fiber_color_scheme(fiber_count: int, modules: int, fibers_per_module: int) -> list:
    """Возвращает список словарей с номером ОВ, цветом модуля и цветом волокна."""
    rows = []
    idx = 1
    for m in range(modules):
        mod_color = "натурал" if modules == 1 else STANDARD_COLORS[m % len(STANDARD_COLORS)]
        for f in range(fibers_per_module):
            if idx > fiber_count:
                break
            fib_color = STANDARD_COLORS[f % len(STANDARD_COLORS)]
            rows.append({
                "num": idx,
                "module_num": m + 1,
                "module_color": mod_color,
                "fiber_color": fib_color,
            })
            idx += 1
    return rows


def parse_sor_file(filepath: str) -> dict:
    """Парсер бинарного файла рефлектограммы .sor (Telcordia SR-4731)."""
    with open(filepath, "rb") as f:
        raw = f.read()

    info = {
        "filename": os.path.basename(filepath),
        "wavelength_nm": 1550,
        "wavelength": "1550 нм",
        "length_m": 0.0,
        "total_loss_db": 0.0,
        "attn_db_km": 0.0,
        "ior": 1.4683,
        "pulse_ns": 30,
        "range_m": 1250,
        "distances_m": [],
        "levels_db": [],
        "synthetic": False,
    }

    fxd_pos = raw.find(b"FxdParams\x00")
    if fxd_pos != -1:
        p = fxd_pos + 10
        if p + 42 <= len(raw):
            (wl,) = struct.unpack_from("<H", raw, p + 6)
            if 8000 <= wl <= 17000:
                wl_nm = int(round(wl / 10.0))
                info["wavelength_nm"] = wl_nm
                info["wavelength"] = f"{wl_nm} нм"
            (pulse_w,) = struct.unpack_from("<H", raw, p + 18)
            if 3 <= pulse_w <= 20000:
                info["pulse_ns"] = pulse_w
            (ior_raw,) = struct.unpack_from("<I", raw, p + 20)
            ior = ior_raw / 100000.0
            if 1.4 <= ior <= 1.6:
                info["ior"] = round(ior, 4)
            else:
                ior = 1.4683
            (spacing_10ps,) = struct.unpack_from("<I", raw, p + 26)
            c_fiber = 299792458.0 / ior
            dx_m = (spacing_10ps * 1e-11 / 10000.0) * c_fiber
        else:
            dx_m = 1.0
    else:
        dx_m = 1.0
    pts_pos = raw.find(b"DataPts\x00")
    if pts_pos != -1:
        p = pts_pos + 8
        if p + 12 <= len(raw):
            (num_pts,) = struct.unpack_from("<I", raw, p)
            (sf_raw,) = struct.unpack_from("<H", raw, p + 10)
            scale_factor = sf_raw / 1000.0 if sf_raw > 0 else 1.0
            data_start = p + 12
            max_avail = (len(raw) - data_start) // 2
            count = min(num_pts, max_avail, 65536)
            if count > 10:
                raw_vals = struct.unpack_from(f"<{count}H", raw, data_start)
                levels = [(65535 - v) * 0.001 * scale_factor for v in raw_vals]
                dists = [i * dx_m for i in range(count)]
                info["distances_m"] = dists
                info["levels_db"] = levels
                info["length_m"] = round(dists[-1], 1)
                info["range_m"] = int(round(dists[-1]))

    key_pos = raw.find(b"KeyEvents\x00")
    if key_pos != -1:
        p = key_pos + 10
        if p + 2 <= len(raw):
            (num_events,) = struct.unpack_from("<H", raw, p)
            cur = p + 2
            for _ in range(num_events):
                if cur + 42 > len(raw):
                    break
                cur += 42
                end_str = raw.find(b"\x00", cur)
                if end_str == -1:
                    break
                cur = end_str + 1
            if cur + 4 <= len(raw):
                (e2e_raw,) = struct.unpack_from("<i", raw, cur)
                e2e_loss = e2e_raw * 0.001
def generate_theoretical_otdr(
    fiber_num: int,
    phys_length_m: float,
    wavelength_nm: int = 1550,
    splice_count: int = 0,
    seed: int = 42,
) -> dict:
  """Генерирует реалистичные теоретические измерения и кривую рефлектограммы."""
  rng = random.Random(seed + fiber_num * 17 + wavelength_nm)
  np_rng = np.random.default_rng(seed + fiber_num * 17 + wavelength_nm)

  opt_len_m = round(phys_length_m * rng.uniform(1.004, 1.012), 1)
  opt_len_km = max(0.01, opt_len_m / 1000.0)

  if wavelength_nm == 1310:
    base_db_km = rng.uniform(0.34, 0.37)
    ior = 1.4677
  else:
    base_db_km = rng.uniform(0.19, 0.22)
    ior = 1.4683

  splice_loss = splice_count * rng.uniform(0.02, 0.045)
  connector_loss = rng.uniform(0.03, 0.06)
  total_loss = round(opt_len_km * base_db_km + splice_loss + connector_loss, 3)
  attn_db_km = round(total_loss / opt_len_km, 3)

  max_range = max(500.0, math.ceil((opt_len_m * 1.6) / 250.0) * 250.0)
  num_pts = 600
  dists = np.linspace(0, max_range, num_pts)
  levels = np.zeros(num_pts)

  start_level = 24.0 if wavelength_nm == 1550 else 28.0
  noise_level = 3.2

  for i, d in enumerate(dists):
    if d <= 8.0:
      levels[i] = start_level + 4.5 * math.exp(-((d - 2.0) ** 2) / 4.0)
    elif d <= opt_len_m:
      slope = (d / 1000.0) * attn_db_km
      levels[i] = start_level - slope + np_rng.normal(0, 0.08)
      if abs(d - opt_len_m) < (max_range / 120.0):
        levels[i] += 5.2 * math.exp(
            -((d - opt_len_m) ** 2) / ((max_range / 220.0) ** 2)
        )
    else:
      levels[i] = noise_level + np_rng.normal(0, 0.45)

  return {
      "filename": f"Fiber{fiber_num:03d}_{wavelength_nm}_calc.sor",
      "wavelength_nm": wavelength_nm,
      "wavelength": f"{wavelength_nm} нм",
      "length_m": opt_len_m,
      "total_loss_db": total_loss,
      "attn_db_km": attn_db_km,
      "ior": ior,
      "pulse_ns": 30,
      "range_m": int(max_range),
      "distances_m": dists.tolist(),
      "levels_db": levels.tolist(),
      "synthetic": True,
  }

def import_rack_from_file(filepath: str) -> tuple:
  """Импортирует состав 19" стойки из .xlsx, .csv, .dxf или .vsdx."""
  ext = os.path.splitext(filepath)[1].lower()
  items = []
  max_u = 12

  if ext == ".csv":
    with open(filepath, "r", encoding="utf-8-sig") as f:
      rows = list(csv.reader(f, delimiter=";"))
      if rows and len(rows[0]) == 1:
        f.seek(0)
        rows = list(csv.reader(f, delimiter=","))
    for r in rows:
      if not r or not r[0].strip().isdigit():
        continue
      u_s = int(r[0].strip())
      u_h = int(r[1].strip()) if len(r) > 1 and r[1].strip().isdigit() else 1
      name = r[2].strip() if len(r) > 2 else "Оборудование"
      hl = "проект" in name.lower() or "кросс" in name.lower()
      items.append(
          {"u_start": u_s, "u_height": u_h, "name": name, "highlight": hl}
      )
      max_u = max(max_u, u_s + u_h - 1)

  elif ext == ".xlsx":
    import openpyxl

    wb = openpyxl.load_workbook(filepath, data_only=True)
    ws = wb.active
    for row in ws.iter_rows(values_only=True):
      if not row or row[0] is None:
        continue
      s0 = str(row[0]).strip()
      if not s0.isdigit():
        continue
      u_s = int(s0)
      u_h = (
          int(str(row[1]).strip())
          if len(row) > 1 and str(row[1]).strip().isdigit()
          else 1
      )
      name = str(row[2]).strip() if len(row) > 2 and row[2] else "Оборудование"
      hl = "проект" in name.lower() or "кросс" in name.lower()
      items.append(
          {"u_start": u_s, "u_height": u_h, "name": name, "highlight": hl}
      )
      max_u = max(max_u, u_s + u_h - 1)

  elif ext == ".dxf":
    import ezdxf

    doc = ezdxf.readfile(filepath)
    msp = doc.modelspace()
    texts = []
    for e in msp.query("TEXT MTEXT"):
      txt = e.dxf.text if e.dxftype() == "TEXT" else e.text
      txt = (
          re.sub(r"\\[A-Za-z0-9]+;", "", txt)
          .replace("{", "")
          .replace("}", "")
          .strip()
      )
      if txt:
        texts.append((e.dxf.insert.y, txt))
    texts.sort(key=lambda t: t[0], reverse=True)
    cur_u = 1
    for _, txt in texts:
      if len(txt) < 2 or txt.isdigit():
        continue
      u_h = 2 if "2u" in txt.lower() else (3 if "3u" in txt.lower() else 1)
      hl = "проект" in txt.lower() or "кросс" in txt.lower()
      items.append(
          {"u_start": cur_u, "u_height": u_h, "name": txt[:60], "highlight": hl}
      )
      cur_u += u_h
    max_u = max(12, cur_u)

  elif ext == ".vsdx":
    texts = []
    with zipfile.ZipFile(filepath, "r") as zf:
      for name in zf.namelist():
        if name.startswith("visio/pages/page") and name.endswith(".xml"):
          root = ET.fromstring(zf.read(name))
          for elem in root.iter():
            if elem.tag.endswith("Text") and elem.text:
              clean = elem.text.strip()
              if clean and len(clean) > 2 and not clean.isdigit():
                texts.append(clean)
    cur_u = 1
    for txt in texts:
      u_h = 2 if "2u" in txt.lower() else 1
      hl = "проект" in txt.lower() or "кросс" in txt.lower()
      items.append(
          {"u_start": cur_u, "u_height": u_h, "name": txt[:60], "highlight": hl}
      )
      cur_u += u_h
    max_u = max(12, cur_u)

  for std_u in (6, 9, 12, 15, 18, 24, 32, 42):
    if max_u <= std_u:
      max_u = std_u
      break

  return max_u, items
