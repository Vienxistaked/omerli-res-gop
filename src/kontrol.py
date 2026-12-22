"""Bagimsiz denetimler: (1) bilgi sizintisi, (2) uzlastirmanin ham CSV'den yeniden hesabi,
(3) teklif egrisi kurallari."""
import csv
import numpy as np
import pandas as pd
import calistir as C
from veri import PROC, RAW, ham_tablo, oznitelikler, tek

# (1) D gunu ozniteligi, D-1 12:30'da bilinmeyen veriler bozulunca degismemeli
t = ham_tablo(); x = oznitelikler(t, C.CAP)
rng = np.random.default_rng(0)
for D in pd.to_datetime(rng.choice(pd.date_range("2024-10-01", "2025-12-30"), 12, replace=False)):
    b = t.copy()
    son = b.index >= D - pd.Timedelta(days=1)          # D-1 ve sonrasi: uretim, SMF, KGUP bilinmiyor
    for k in ("g_gz", "uevm", "smf", "kgup_ilk"):
        b.loc[son, k] = 9999.
    b.loc[b.index >= D, "ptf"] = 9999.                 # D gunu PTF'si bilinmiyor
    hv = [k for k in b if k.startswith(("ec_", "icon_", "gfs_"))]
    b.loc[b.index >= D + pd.Timedelta(days=1), hv] = 9999.
    g = x.index.normalize() == D
    pd.testing.assert_frame_equal(x[g], oznitelikler(b, C.CAP)[g])
print("1) sizinti yok: 12 rastgele gunde oznitelikler gelecekten bagimsiz")

# (2) saf Python ile, ham dosyalardan 2025 net geliri
def oku(yol, k):
    with open(yol) as f:
        return {r["date"][:16]: float(r[k]) for r in csv.DictReader(f)}
P, S, U = oku(RAW / "ptf.csv", "price"), oku(RAW / "smf.csv", "systemMarginalPrice"), oku(tek("uevm_*.csv"), "total")
with open(PROC / "saatlik_sonuc.csv") as f:
    satir = [r for r in csv.DictReader(f) if r["zaman"].startswith("2025")]
for kol in ("t_kademeli", "t_medyan", "t_kgup"):
    net = kupst = 0.0
    for r in satir:
        z = r["zaman"][:16].replace(" ", "T"); q, p, s, u = float(r[kol]), P[z], S[z], U[z]
        net += q * p + ((u - q) * min(p, s) * 0.97 if u > q else -(q - u) * max(p, s) * 1.03)
        kupst += max(0.0, abs(u - q) - 0.17 * q) * max(750.0, p, s) * 0.03
    a = pd.read_csv(C.SONUC / "gelir_test_2025.csv", index_col=0).loc[kol, "net"]
    print(f"2) {kol}: bagimsiz {(net - kupst) / 1e6:.4f} mTL, tablo {a:.4f} mTL")
    assert abs((net - kupst) / 1e6 - a) < 2e-3
assert len(satir) == 8760

# (3) egriler: azalmayan, 0..kurulu guc, 0,1 MWh lot
E = pd.read_csv(PROC / "teklif_egrileri.csv", index_col=0).values
assert (np.diff(E, axis=1) >= -1e-9).all() and E.min() >= 0 and E.max() <= C.CAP and np.allclose(E * 10, np.round(E * 10))
print("3) teklif egrileri kurallara uygun:", E.shape)
