"""Teklif kuralinin gerekcesi: 2024 (Mart-Aralik) orneklem disi tahminlerinde PTF bandina gore
en dusuk kaybi veren kantil duzeyi. 2025 verisi kullanilmaz."""
import numpy as np
import pandas as pd
import calistir as C
import model as M
from piyasa import ceza_birim, uzlastir

if __name__ == "__main__":
    t, x = C.hazirla()
    idx = np.flatnonzero((x.index < "2025-01-01") & x.ec_wind_speed_100m.notna())
    Q = M.orneklem_disi(x, t.g_gz / C.CAP, idx) * C.CAP; k = t.iloc[idx]
    g, p, s = k.g_gz.values, k.ptf.values, k.smf.values
    J = (g * p)[:, None] - np.stack([uzlastir(q, g, p, s)["net"] for q in Q.T], 1)
    kes = [-.01, .2, .4, .6, .8, .95, 1.]
    b = pd.cut(k.ptf / k.tavan, kes, labels=False).values
    af, ae = ceza_birim(p, s); r = p / k.tavan.values
    d = pd.DataFrame([dict(oran=r[b == i].mean(), saat=(b == i).sum(), fazla=af[b == i].mean(), eksik=ae[b == i].mean(),
                           tau_en_iyi=M.TAU[J[b == i].sum(0).argmin()]) for i in range(6)])
    (a, c), sabit, _ = M.kural_ogren(Q, g, p, s, k.tavan.values)
    d["tau_kural"] = a + c * d.oran; d["a"], d["b"] = a, c
    d.to_csv(C.SONUC / "bant_2024.csv", index=False, float_format="%.4f"); print(d.round(3).to_string())
