"""Ham dosyalari saatlik tek tabloda birlestirir ve yalnizca teklif aninda
(D-1 12:30) bilinen bilgilerle oznitelik uretir."""
from pathlib import Path
import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
RAW, PROC = KOK / "data" / "raw", KOK / "data" / "processed"


def saatlik(yol, kolon):
    d = pd.read_csv(yol)
    z = pd.to_datetime(d["date"].str.slice(0, 19))
    s = pd.Series(pd.to_numeric(d[kolon], errors="coerce").values, index=z)
    return s[~s.index.duplicated()].sort_index()


def tek(desen):
    b = sorted(RAW.glob(desen))
    if len(b) != 1:
        raise SystemExit(f"{desen}: tek dosya bekleniyordu, bulunan: {[x.name for x in b]}")
    return b[0]


def ham_tablo():
    t = pd.DataFrame(index=pd.date_range("2024-01-01", "2025-12-31 23:00", freq="h"))
    t["ptf"] = saatlik(RAW / "ptf.csv", "price")
    t["smf"] = saatlik(RAW / "smf.csv", "systemMarginalPrice")
    t["g_gz"] = saatlik(tek("uretim_gz_*.csv"), "total")
    t["uevm"] = saatlik(tek("uevm_*.csv"), "total")
    t["kgup_ilk"] = saatlik(tek("kgup_ilk_*.csv"), "toplam")
    for f in ("hava_ecmwf_00z", "hava_icon", "hava_gfs"):
        h = pd.read_csv(RAW / f"{f}.csv", parse_dates=["zaman"]).drop_duplicates("zaman")
        t = t.join(h.set_index("zaman"))
    return t


def oznitelikler(t, cap):
    """Teklif aninda (D-1 12:30) bilinen oznitelikler: arsivlenmis hava tahminleri ve
    santralin en gec D-2 gunune ait uretimi."""
    x = pd.DataFrame(index=t.index)
    h, gun = t.index.hour, t.index.normalize()
    x["saat"] = h
    doy = t.index.dayofyear.values
    x["yil_sin"], x["yil_cos"] = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
    # --- hava tahmini ---
    for v in ("wind_speed_10m", "wind_speed_100m", "wind_speed_200m", "wind_gusts_10m", "temperature_2m"):
        x["ec_" + v] = t["ec_" + v]
    rad = np.deg2rad(t["ec_wind_direction_100m"])
    x["ec_u"], x["ec_v"] = -t.ec_wind_speed_100m * np.sin(rad), -t.ec_wind_speed_100m * np.cos(rad)
    rho = t.ec_surface_pressure * 100 / (287.05 * (t.ec_temperature_2m + 273.15))
    x["ec_guc"] = rho * t.ec_wind_speed_100m ** 3
    x["ec_kayma"] = t.ec_wind_speed_200m - t.ec_wind_speed_10m
    for m in ("icon", "gfs"):
        for v in ("wind_speed_10m", "wind_speed_80m", "wind_speed_120m"):
            x[f"{m}_{v}"] = t[f"{m}_{v}"]
        r = np.deg2rad(t[f"{m}_wind_direction_80m"])
        x[f"{m}_u"], x[f"{m}_v"] = -t[f"{m}_wind_speed_80m"] * np.sin(r), -t[f"{m}_wind_speed_80m"] * np.cos(r)
    x["ens_ort"] = pd.concat([t.ec_wind_speed_100m, t.icon_wind_speed_120m, t.gfs_wind_speed_120m], axis=1).mean(axis=1)
    x["ens_std"] = pd.concat([t.ec_wind_speed_100m, t.icon_wind_speed_120m, t.gfs_wind_speed_120m], axis=1).std(axis=1)
    gs = pd.Series(gun, t.index)
    for ad, s in (("ec100", t.ec_wind_speed_100m), ("icon_120", t.icon_wind_speed_120m), ("gfs_120", t.gfs_wind_speed_120m)):
        for k in (-3, -2, -1, 1, 2, 3):      # ayni gunun komsu saatleri
            x[f"{ad}_{k:+d}"] = s.shift(-k).where(gs.shift(-k).eq(gs))
    x["ec100_gunort"] = t.ec_wind_speed_100m.groupby(gun).transform("mean")
    # --- santral: son bilinen uretim ve emreamadelik gostergesi (<= D-2) ---
    g = (t.g_gz / cap)
    x["g_l48"] = g.shift(48)
    gd = g.groupby(gun).agg(["mean", "max"])
    for ad, s in {"g_ort_d2": gd["mean"].shift(2), "g_max7": gd["max"].rolling(7, min_periods=1).max().shift(2),
                  "g_max30": gd["max"].rolling(30, min_periods=5).max().shift(2)}.items():
        x[ad] = s.reindex(gun).values
    return x


URETIM = ["saat", "yil_sin", "yil_cos", "ec_", "icon_", "gfs_", "ens_", "ec100", "g_"]


def sec(x, onek):
    return [c for c in x.columns if any(c == o or c.startswith(o) for o in onek)]
