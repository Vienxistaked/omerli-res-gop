"""Open-Meteo arsivinden, GOP kapanisindan once yayimlanmis hava TAHMINLERI.

Teslim gunu D icin GOP teklifleri D-1 12:30'da (09:30 UTC) kapanir.
 * ECMWF IFS HRES : D-1 00Z kosusu tek tek (single-runs API), ~07 UTC'de hazir.
 * ICON, GFS      : previous-runs API. D-1 00Z veya daha eski kosuya denk gelmesi icin
                    TSI 00-08 saatlerinde previous_day1, digerlerinde previous_day2.
Gerceklesen hava (reanaliz) hicbir yerde kullanilmaz.
"""
import sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
import requests
from santral import LAT, LON

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
ILK, SON = "2024-03-14", "2025-12-31"  # teslim gunleri
EC = ["wind_speed_10m", "wind_speed_100m", "wind_speed_200m", "wind_direction_100m",
      "wind_gusts_10m", "temperature_2m", "surface_pressure"]
PR = ["wind_speed_10m", "wind_speed_80m", "wind_speed_120m", "wind_direction_80m"]


def cek(url, p, deneme=7):
    for i in range(deneme):
        try:
            j = requests.get(url, params=p, timeout=45).json()
        except (requests.RequestException, ValueError):
            time.sleep(3); continue
        if "hourly" in j:
            return j["hourly"]
        if "not available" in str(j.get("reason", "")):
            return None
        time.sleep(2 * 2 ** i if "concurrent" in str(j) else 20)
    raise RuntimeError(f"{p}: yanit alinamadi")


def ecmwf(gun):
    kosu = (gun - pd.Timedelta(days=1)).strftime("%Y-%m-%dT00:00")
    h = cek("https://single-runs-api.open-meteo.com/v1/forecast",
            dict(latitude=LAT, longitude=LON, hourly=",".join(EC), models="ecmwf_ifs",
                 run=kosu, forecast_days=2, wind_speed_unit="ms"))
    if h is None:
        return gun, None
    d = pd.DataFrame(h)
    d["zaman"] = pd.to_datetime(d.pop("time")) + pd.Timedelta(hours=3)   # UTC -> TSI
    return gun, d[d.zaman.dt.normalize() == gun].rename(columns={c: "ec_" + c for c in EC})


def main_ecmwf():
    hedef = RAW / "hava_ecmwf_00z.csv"
    gunler = list(pd.date_range(ILK, SON))
    eski = pd.read_csv(hedef, parse_dates=["zaman"]) if hedef.exists() else pd.DataFrame()
    var = set(eski.zaman.dt.normalize()) if len(eski) else set()
    kalan = [g for g in gunler if g not in var]
    df, yok = eski, []
    for i in range(0, len(kalan), 60):                 # kesinti olursa kaldigi yerden surer
        with ThreadPoolExecutor(3) as ex:
            s = list(ex.map(ecmwf, kalan[i:i + 60]))
        yok += [g.date().isoformat() for g, d in s if d is None]
        df = pd.concat([df, *(d for _, d in s if d is not None)]).sort_values("zaman")
        df.to_csv(hedef, index=False)
        print("ECMWF", min(i + 60, len(kalan)), "/", len(kalan), flush=True)
    print("ECMWF:", len(df), "saat; eksik kosu:", len(yok), yok[:12])


def main_prev(model, on):
    kol = [f"{v}_previous_day{k}" for v in PR for k in (1, 2)]
    par = []
    for b in pd.date_range("2024-02-01", SON, freq="30D"):
        e = min(b + pd.Timedelta(days=29), pd.Timestamp(SON))
        par.append(pd.DataFrame(cek("https://previous-runs-api.open-meteo.com/v1/forecast",
            dict(latitude=LAT, longitude=LON, hourly=",".join(kol), models=model, wind_speed_unit="ms",
                 timezone="Europe/Istanbul", start_date=b.date().isoformat(), end_date=e.date().isoformat()))))
    d = pd.concat(par); d["zaman"] = pd.to_datetime(d.pop("time"))
    erken = d.zaman.dt.hour <= 8
    out = pd.DataFrame({"zaman": d.zaman})
    for v in PR:
        out[f"{on}_{v}"] = d[f"{v}_previous_day1"].where(erken, d[f"{v}_previous_day2"])
    out.to_csv(RAW / f"hava_{on}.csv", index=False)
    print(model, len(out), "bos oran", out.isna().mean().round(3).to_dict())


if __name__ == "__main__":
    isler = {"ecmwf": main_ecmwf, "icon": lambda: main_prev("icon_seamless", "icon"),
             "gfs": lambda: main_prev("gfs_seamless", "gfs")}
    for i in (sys.argv[1:] or isler):
        isler[i]()
