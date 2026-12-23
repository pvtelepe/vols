import random

# Библиотека типовых медных кабелей РФ для СКС
SKS_CABLE_LIBRARY = {
    "U/UTP Cat.5e 4x2x0.52 нг(А)-LS (внутренний)": {
        "cat": "Cat.5e",
        "shield": "Неэкранированный (U/UTP)",
        "freq_mhz": 100,
        "max_il_100m": 24.0,
        "min_next_100m": 30.1,
        "min_rl_100m": 17.0,
        "nwp": 0.69,
    },
    "U/UTP Cat.5e 4x2x0.52 нг(А)-HF (LSZH)": {
        "cat": "Cat.5e",
        "shield": "Неэкранированный (U/UTP), безгалогенный",
        "freq_mhz": 100,
        "max_il_100m": 24.0,
        "min_next_100m": 30.1,
        "min_rl_100m": 17.0,
        "nwp": 0.69,
    },
    "F/UTP Cat.5e 4x2x0.52 нг(А)-LS (экранированный)": {
        "cat": "Cat.5e",
        "shield": "Общий экран из фольги (F/UTP)",
        "freq_mhz": 100,
        "max_il_100m": 24.0,
        "min_next_100m": 30.1,
        "min_rl_100m": 17.0,
        "nwp": 0.72,
    },
    "U/UTP Cat.6 4x2x0.57 нг(А)-LS / HF": {
        "cat": "Cat.6",
        "shield": "Неэкранированный с крестообразным сепаратором",
        "freq_mhz": 250,
        "max_il_100m": 35.9,
        "min_next_100m": 33.1,
        "min_rl_100m": 12.0,
        "nwp": 0.68,
    },
    "S/FTP Cat.6A 4x2x0.57 нг(А)-HF (10 Гбит/с)": {
        "cat": "Cat.6A",
        "shield": "Индивидуальный и общий экран (S/FTP)",
        "freq_mhz": 500,
        "max_il_100m": 53.8,
        "min_next_100m": 27.9,
        "min_rl_100m": 12.0,
        "nwp": 0.76,
    },
    "U/UTP Cat.5e 4x2x0.52 PE (уличный с тросом / без)": {
        "cat": "Cat.5e",
        "shield": "Наружный полиэтилен (PE), от -40°C до +60°C",
        "freq_mhz": 100,
        "max_il_100m": 24.0,
        "min_next_100m": 30.1,
        "min_rl_100m": 17.0,
        "nwp": 0.69,
    },
}


def generate_sks_journal(
    total_ports: int,
    ports_per_panel: int = 24,
    cable_mark: str = "U/UTP Cat.5e 4x2x0.52 нг(А)-LS",
    min_len_m: int = 12,
    max_len_m: int = 68,
    rooms_prefix: str = "Офис / Каб.",
    seed: int = 101,
) -> list:
  """Генерирует кабельный журнал СКС на любое количество портов."""
  rng = random.Random(seed)
  total_ports = max(1, int(total_ports))
  ports_per_panel = max(8, int(ports_per_panel))
  min_l = max(3, min(min_len_m, max_len_m))
  max_l = max(min_l + 2, max_len_m)

  journal = []
  for idx in range(1, total_ports + 1):
    panel_num = (idx - 1) // ports_per_panel + 1
    port_in_panel = (idx - 1) % ports_per_panel + 1
    port_id = f"ПП{panel_num}-{port_in_panel:02d}"
    outlet_id = f"РМ-{idx:02d}" if total_ports < 100 else f"РМ-{idx:03d}"

    progress = (idx - 1) / max(1, total_ports - 1)
    base_l = min_l + (max_l - min_l) * progress
    length_m = int(round(max(3.0, min(90.0, base_l + rng.uniform(-4.5, 4.5)))))

    room_num = (idx - 1) // 2 + 1
    journal.append({
        "port_id": port_id,
        "panel_num": panel_num,
        "port_num": port_in_panel,
        "outlet_id": outlet_id,
        "room": f"{rooms_prefix} {room_num}",
        "cable_mark": cable_mark,
        "length_m": length_m,
        "status": "PASS",
    })
  return journal


def generate_fluke_test_results(
    journal: list, cable_key: str, seed: int = 202
) -> list:
  """Рассчитывает результаты сертификации линий СКС (имитация Fluke DSX-5000)."""
  default_spec = next(iter(SKS_CABLE_LIBRARY.values()))
  spec = SKS_CABLE_LIBRARY.get(cable_key, default_spec)
  max_il_limit = spec["max_il_100m"]
  min_next_limit = spec["min_next_100m"]
  min_rl_limit = spec["min_rl_100m"]
  freq = spec["freq_mhz"]

  results = []
  for idx, row in enumerate(journal):
    rng = random.Random(seed + idx * 31)
    length_m = float(row.get("length_m", 25))
    len_ratio = min(0.95, max(0.05, length_m / 100.0))

    il_val = round(
        max_il_limit * len_ratio * rng.uniform(0.72, 0.86)
        + rng.uniform(0.3, 0.8),
        1,
    )
    il_margin = round(max_il_limit - il_val, 1)

    next_margin = round(rng.uniform(4.2, 11.5), 1)
    next_val = round(min_next_limit + next_margin, 1)

    rl_margin = round(rng.uniform(3.5, 9.8), 1)
    rl_val = round(min_rl_limit + rl_margin, 1)

    prop_delay = int(round((length_m / (299792458.0 * spec["nwp"])) * 1e9))

    results.append({
        "port_id": row.get("port_id", ""),
        "outlet_id": row.get("outlet_id", ""),
        "cat": spec["cat"],
        "freq_mhz": freq,
        "length_m": int(length_m),
        "prop_delay_ns": prop_delay,
        "il_db": il_val,
        "il_limit_db": max_il_limit,
        "next_db": next_val,
        "next_margin_db": next_margin,
        "rl_db": rl_val,
        "rl_margin_db": rl_margin,
        "result": "PASS",
    })
  return results
