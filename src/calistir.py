"""Uctan uca yuruyen-pencere (walk-forward) deneyi.
Her ay basinda modeller yalnizca o ana kadar bilinen veriyle yeniden egitilir;
2024 Eylul-Aralik dogrulama, 2025 Ocak-Aralik test donemidir."""
import os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
from santral import CAP
from veri import KOK, PROC, ham_tablo, oznitelikler
import model as M

SONUC = KOK / "results"
N_KADEME = 11                                          # yon basina en cok 32 kirilim serbest


def tavan(idx):
    """GOP/DGP azami fiyat limiti (EPDK; 3.400 TL: Kurul Karari 13423, 05.04.2025)."""
    return np.select([idx < pd.Timestamp("2024-07-01"), idx < pd.Timestamp("2025-04-05")], [2700., 3000.], 3400.)


def hazirla():
    t = ham_tablo()
    t["g"], t["tavan"] = t.uevm, tavan(t.index)
    return t, oznitelikler(t, CAP)


_V = {}


def _kur(t, x):
    _V.update(t=t, x=x)


def bir_ay(ay):
    t, x = _V["t"], _V["x"]
    b = pd.Timestamp(ay); e = b + pd.offsets.MonthEnd(1) + pd.Timedelta(hours=23)
    test = np.flatnonzero((x.index >= b) & (x.index <= e))
    egit = np.flatnonzero((x.index < b - pd.Timedelta(days=1)) & x.ec_wind_speed_100m.notna())   # D-2 sonuna kadar
    y = t.g_gz / CAP                                   # ertesi gun yayimlanan gercek zamanli uretim
    X, Y = M._xy(x, y)
    Q = M.orman_kantil(X[egit], Y[egit], X[test]) * CAP
    # teklif kurali yalniz gecmisin orneklem disi tahminlerinden ogrenilir
    k = t.iloc[egit]
    (a, c), sabit, _ = M.kural_ogren(M.orneklem_disi(x, y, egit) * CAP, k.g_gz.values, k.ptf.values, k.smf.values, k.tavan.values)
    s = t.iloc[test]
    d = pd.DataFrame({f"q{int(round(v*100)):02d}": q for v, q in zip(M.TAU, Q.T)}, index=s.index)
    d["a"], d["b"], d["tau_sabit"] = a, c, sabit
    d["t_medyan"], d["t_sabit"] = M.lot(d.q50), M.lot(M.miktar(Q, np.full(len(Q), sabit)))
    oran = np.linspace(0, 1, N_KADEME)                 # fiyat seviyeleri = oran x tavan
    E = np.column_stack([M.lot(M.miktar(Q, np.full(len(Q), np.clip(a + c * r, .02, .98)))) for r in oran])
    # GOP saatlik tekliflerinde ardisik kirilimlar arasi dogrusal enterpolasyon
    d["t_kademeli"] = M.lot(np.array([np.interp(p, oran * tv, m) for p, tv, m in zip(s.ptf, s.tavan, E)]))
    return d, pd.DataFrame(E, index=s.index, columns=[f"{r:.1f}" for r in oran])


def yuru(t, x, aylar):
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 4) // 2), initializer=_kur, initargs=(t, x)) as ex:
        r = list(ex.map(bir_ay, aylar))
    return pd.concat([a for a, _ in r]), pd.concat([b for _, b in r])


def main(ilk="2024-09-01", son="2025-12-01"):
    t0 = time.time()
    PROC.mkdir(parents=True, exist_ok=True); SONUC.mkdir(exist_ok=True)
    t, x = hazirla()
    d, egri = yuru(t, x, pd.date_range(ilk, son, freq="MS"))
    s = t.loc[d.index, ["ptf", "smf", "tavan", "g", "g_gz", "kgup_ilk"]].join(d)
    s["t_naif"] = M.lot(t.g_gz.shift(48).reindex(s.index))
    s["t_kgup"], s["t_mukemmel"] = s.kgup_ilk, s.g
    s.to_csv(PROC / "saatlik_sonuc.csv", float_format="%.3f", index_label="zaman")
    egri.to_csv(PROC / "teklif_egrileri.csv", float_format="%.1f", index_label="zaman")
    print("sure", round(time.time() - t0, 1), "sn")


if __name__ == "__main__":
    main(*sys.argv[1:])
