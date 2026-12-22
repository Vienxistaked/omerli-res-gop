"""Saatlik sonuclardan rapor tablolarini uretir (results/*.csv)."""
import numpy as np
import pandas as pd
from piyasa import uzlastir
from santral import CAP
from veri import KOK, PROC, RAW, saatlik
from model import TAU

SONUC = KOK / "results"
STR = {"t_naif": "Naif (D-2 üretimi)", "t_kgup": "İşletmeci planı (ilk KGÜP)", "t_medyan": "Medyan tahmin",
       "t_sabit": "Sabit kantil teklifi", "t_kademeli": "Fiyat kademeli teklif",
       "t_mukemmel": "Mükemmel öngörü (üst sınır)"}


def oku():
    return pd.read_csv(PROC / "saatlik_sonuc.csv", parse_dates=["zaman"], index_col="zaman")


def gelir(d, **kural):
    r = {}
    for k in STR:
        u = uzlastir(d[k].values, d.g.values, d.ptf.values, d.smf.values, **kural)
        r[k] = {a: np.sum(u[a]) / 1e6 for a in ("gop", "poz", "neg", "kupst", "net", "dengesizlik_maliyeti")}
        r[k] |= {"fazla_GWh": u["fazla"].sum() / 1e3, "eksik_GWh": u["eksik"].sum() / 1e3}
    r = pd.DataFrame(r).T
    ust = r.loc["t_mukemmel", "net"]
    r["kayip"] = ust - r.net
    r["yakalama_%"] = 100 * r.net / ust
    r["kayip_TL_MWh"] = r.kayip * 1e6 / d.g.sum()
    return r


def tahmin(d):
    r = {}
    for ad, k in (("Naif (D-2 üretimi)", "t_naif"), ("İşletmeci planı (ilk KGÜP)", "t_kgup"), ("Orman medyanı (bu çalışma)", "q50")):
        e = d[k] - d.g
        r[ad] = dict(MAE=e.abs().mean(), nMAE=100 * e.abs().mean() / CAP, RMSE=np.sqrt((e ** 2).mean()),
                     sapma=e.mean(), R2=1 - (e ** 2).sum() / ((d.g - d.g.mean()) ** 2).sum())
    return pd.DataFrame(r).T


def kantil(d):
    Q = d[[f"q{int(round(a*100)):02d}" for a in TAU]].values
    g = d.g.values[:, None]
    pin = np.maximum(TAU * (g - Q), (TAU - 1) * (g - Q)).mean()
    return pd.Series({"ortalama_pinball_MWh": pin,
                      "kapsama_80_%": 100 * np.mean((d.g >= d.q10) & (d.g <= d.q90)),
                      "kapsama_90_%": 100 * np.mean((d.g >= d.q05) & (d.g <= d.q95))}), \
        pd.DataFrame({"nominal": TAU, "gozlenen": (g <= Q + 1e-9).mean(0)})


def onyukleme(d, a, b, B=4000):
    """Haftalik blok onyukleme ile yillik net gelir farki (a-b) icin %95 GA (milyon TL)."""
    f = (uzlastir(d[a].values, d.g.values, d.ptf.values, d.smf.values)["net"]
         - uzlastir(d[b].values, d.g.values, d.ptf.values, d.smf.values)["net"])
    h = pd.Series(f, d.index).groupby((d.index - d.index[0]).days // 7).sum().values / 1e6
    s = np.random.default_rng(0).choice(h, (B, len(h))).sum(1)
    return h.sum(), *np.percentile(s, [2.5, 97.5])


def main():
    s = oku()
    v, d = s.loc["2024-09":"2024-12"], s.loc["2025"]
    assert len(d) == 8760 and d[list(STR)].notna().all().all(), d[list(STR)].isna().sum()
    pd.options.display.width = 200; pd.options.display.max_columns = 30
    for ad, x in (("dogrulama_2024", v), ("test_2025", d)):
        g, t = gelir(x), tahmin(x)
        g.to_csv(SONUC / f"gelir_{ad}.csv", float_format="%.4f"); t.to_csv(SONUC / f"tahmin_{ad}.csv", float_format="%.4f")
        print("=====", ad); print(t.round(3)); print(g.round(2)); print(kantil(x)[0].round(2).to_dict())
    kantil(d)[0].to_csv(SONUC / "kantil_2025.csv"); kantil(d)[1].to_csv(SONUC / "kalibrasyon_2025.csv", index=False)
    ay = []
    for m, x in d.groupby(d.index.month):
        r = gelir(x); r["ay"] = m; r["uretim_GWh"] = x.g.sum() / 1e3; r["ptf_ort"] = x.ptf.mean(); ay.append(r)
    ay = pd.concat(ay); ay.to_csv(SONUC / "aylik_2025.csv", float_format="%.4f", index_label="strateji")
    print(ay.reset_index().pivot(index="ay", columns="index", values="kayip").round(2))
    b = {f"{a} - {c}": onyukleme(d, a, c) for a, c in (("t_kademeli", "t_medyan"), ("t_kademeli", "t_sabit"),
         ("t_sabit", "t_medyan"), ("t_kademeli", "t_kgup"), ("t_kademeli", "t_naif"))}
    b = pd.DataFrame(b, index=["fark_mTL", "alt", "ust"]).T; b.to_csv(SONUC / "onyukleme_2025.csv", float_format="%.5f"); print(b.round(2))
    # --- duyarlilik: 2026 yon bagimli k/l, n=0,05, KUPST'siz
    yon = pd.read_csv(RAW / "sistem_yonu.csv")
    yon = pd.Series(yon.systemDirection.values, pd.to_datetime(yon.date.str.slice(0, 19))).reindex(d.index)
    k26 = np.where(yon == "Enerji Açığı", .06, .03); l26 = np.where(yon == "Enerji Fazlası", .06, .03)
    duy = {"2025 kuralları": gelir(d).kayip, "n = 0,05": gelir(d, n=.05).kayip, "KÜPST hariç": gelir(d, n=0.).kayip,
           "2026 k/l kuralı": gelir(d, k=k26, l=l26).kayip}
    duy = pd.DataFrame(duy).T; duy.to_csv(SONUC / "duyarlilik_2025.csv", float_format="%.3f"); print(duy.round(2))


if __name__ == "__main__":
    main()
