"""Rapor sekilleri (baski icin, acik zemin)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np
import pandas as pd
from degerlendir import oku, SONUC
from santral import CAP
from veri import KOK, PROC

F = KOK / "figures"
MAVI, TURUNCU, TURKUAZ, MUREKKEP, IKINCIL, IZGARA, GRI = \
    "#257de0", "#f47230", "#00b894", "#191919", "#666666", "#e6e6e6", "#b8b8b8"
plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.edgecolor": GRI, "axes.labelcolor": IKINCIL,
                     "xtick.color": IKINCIL, "ytick.color": IKINCIL, "text.color": MUREKKEP, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": IZGARA, "grid.linewidth": .6,
                     "axes.axisbelow": True, "legend.frameon": False, "figure.dpi": 200, "savefig.bbox": "tight"})
AY = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def virgul(v, n=1):
    return f"{v:,.{n}f}".replace(",", " ").replace(".", ",")


def akis():
    fig, ax = plt.subplots(figsize=(6.7, 2.35)); ax.set(xlim=(-1, 101), ylim=(0, 36)); ax.axis("off")
    kutu = [(0, 20, 21, 14, "Hava tahmini", "ECMWF 00Z (D-1)\nICON, GFS arşivi"),
            (0, 1, 21, 14, "EPİAŞ verisi", "PTF, SMF, üretim\n(en geç D-2)"),
            (27, 20, 21, 14, "Üretim modeli", "Kantil regresyon\normanı: q(τ)"),
            (27, 1, 21, 14, "Teklif kuralı", "τ(p) = a + b·p/tavan\ngeçmiş kayıptan"),
            (54, 10.5, 21, 14, "Teklif eğrisi", "Her p seviyesi için\nmiktar = q(τ(p))"),
            (81, 10.5, 19, 14, "GÖP teklifi", "24 saat × 11\nfiyat kademesi")]
    for x, y, w, h, b, a in kutu:
        son = x > 80
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", lw=1,
                                    ec=MAVI if son else GRI, fc="#eaf3fd" if son else "white"))
        ax.text(x + w / 2, y + h - 3.4, b, ha="center", va="center", weight="bold", fontsize=8.6)
        ax.text(x + w / 2, y + 4.9, a, ha="center", va="center", fontsize=7.4, color=IKINCIL, linespacing=1.3)
    for a, b in (((21, 27), (27, 27)), ((21, 8), (27, 8)), ((48, 27), (54, 19.5)), ((48, 8), (54, 15.5)), ((75, 17.5), (81, 17.5))):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=IKINCIL, lw=1, shrinkA=1, shrinkB=1))
    fig.savefig(F / "sekil1_akis.png"); plt.close(fig)


def yelpaze(d, bas, gun=7):
    x = d.loc[bas:pd.Timestamp(bas) + pd.Timedelta(days=gun) - pd.Timedelta(hours=1)]
    fig, ax = plt.subplots(figsize=(6.7, 2.5))
    ax.fill_between(x.index, x.q05, x.q95, color="#cce3fd", lw=0, label="%90 aralık")
    ax.fill_between(x.index, x.q25, x.q75, color="#84b9f3", lw=0, label="%50 aralık")
    ax.plot(x.index, x.q50, color=MAVI, lw=1.6, label="Medyan tahmin")
    ax.plot(x.index, x.g, color=MUREKKEP, lw=1.4, label="Gerçekleşen (UEVM)")
    ax.set_ylabel("MWh"); ax.set_ylim(0, 1.06 * CAP); ax.set_xlim(x.index[0], x.index[-1])
    ax.xaxis.set_major_locator(matplotlib.dates.DayLocator())
    ax.set_xticks(pd.date_range(bas, periods=gun)); ax.set_xticklabels([f"{t.day} {AY[t.month-1]}" for t in pd.date_range(bas, periods=gun)])
    ax.legend(ncol=4, loc="lower center", bbox_to_anchor=(.5, 1.0), fontsize=8, handlelength=1.6)
    fig.savefig(F / "sekil2_tahmin.png"); plt.close(fig)


def aylik():
    a = pd.read_csv(SONUC / "aylik_2025.csv")
    fig, ax = plt.subplots(figsize=(6.7, 2.3)); w = .36; x = np.arange(12)
    for k, c, s, ad in (("t_kgup", TURUNCU, -1, "İşletmeci planı (ilk KGÜP)"), ("t_kademeli", MAVI, 1, "Kademeli teklif")):
        ax.bar(x + s * (w / 2 + .015), a[a.strateji == k].sort_values("ay").kayip, w, color=c, label=ad)
    ax.set_xticks(x, AY); ax.grid(axis="x", visible=False); ax.set_ylabel("Kayıp (milyon TL)")
    ax.legend(ncol=2, loc="lower center", bbox_to_anchor=(.5, 1.0), fontsize=8)
    fig.savefig(F / "sekil5_aylik.png"); plt.close(fig)


def egri(d, saatler):
    e = pd.read_csv(PROC / "teklif_egrileri.csv", parse_dates=["zaman"], index_col="zaman")
    fig, axs = plt.subplots(1, len(saatler), figsize=(6.7, 2.35), sharey=True)
    for ax, z in zip(axs, saatler):
        z = pd.Timestamp(z); r = d.loc[z]; m = e.loc[z].values; p = e.columns.astype(float).values * r.tavan
        ax.axhline(r.ptf, color=IKINCIL, lw=1, ls=(0, (4, 3)))
        ax.axvline(r.g, color=MUREKKEP, lw=1.2)
        ax.plot(m, p, color=MAVI, lw=2, marker="o", ms=3.5)
        ax.plot([r.t_kademeli], [r.ptf], "o", color=TURUNCU, ms=8, mec="white", mew=1.5, zorder=5)
        lo, hi = min(m.min(), r.g), max(m.max(), r.g); pay = max(.03 * CAP, (hi - lo) * .2)
        ax.set_xlim(max(0, lo - pay), min(1.025 * CAP, hi + pay)); ax.set_ylim(-120, 3560)
        ax.set_title(f"{z.day} {AY[z.month-1]}, {z:%H}:00", fontsize=9, loc="left", color=MUREKKEP); ax.set_xlabel("Satış miktarı (MWh)")
    axs[0].set_ylabel("Fiyat (TL/MWh)")
    h = [plt.Line2D([], [], color=MAVI, lw=2, marker="o", ms=3.5), plt.Line2D([], [], color=IKINCIL, lw=1, ls=(0, (4, 3))),
         plt.Line2D([], [], color=TURUNCU, marker="o", ls="", ms=7), plt.Line2D([], [], color=MUREKKEP, lw=1.2)]
    fig.legend(h, ["Teklif eğrisi", "Gerçekleşen PTF", "Eşleşen miktar", "Gerçekleşen üretim"], ncol=4, loc="lower center", bbox_to_anchor=(.5, .97), fontsize=8)
    fig.tight_layout(); fig.savefig(F / "sekil4_egri.png"); plt.close(fig)


def kural():
    b = pd.read_csv(SONUC / "bant_2024.csv")
    fig, ax = plt.subplots(figsize=(4.6, 2.35)); x = np.linspace(0, 1, 50)
    ax.plot(x, b.a[0] + b.b[0] * x, color=MAVI, lw=2, label="Öğrenilen kural τ(p)")
    ax.scatter(b.oran, b.tau_en_iyi, s=np.clip(b.saat / 14, 25, None), color=TURUNCU, ec="white", lw=1.2, zorder=4, label="Bandın en iyi τ'su")
    ax.axhline(.5, color=GRI, lw=1); ax.text(0.0, .507, "medyan", fontsize=8, color=IKINCIL)
    ax.set(xlabel="PTF / azami fiyat", ylabel="Kantil düzeyi τ", xlim=(-.03, 1.05), ylim=(.1, .8))
    ax.xaxis.set_major_formatter(lambda v, _: virgul(v)); ax.yaxis.set_major_formatter(lambda v, _: virgul(v))
    ax.legend(ncol=2, loc="lower center", bbox_to_anchor=(.5, 1.0), fontsize=8)
    fig.savefig(F / "sekil3_kural.png"); plt.close(fig)


if __name__ == "__main__":
    F.mkdir(exist_ok=True)
    d = oku().loc["2025"]
    akis()
    hafta = pd.Series((d.q50 - d.g).abs().values, d.index).resample("W-SUN").agg(["mean", "count"])
    hafta = hafta[hafta["count"] == 168]["mean"].sort_values()
    son = hafta.index[len(hafta) // 2]; bas = (son - pd.Timedelta(days=6)).normalize()
    print("medyan hatali hafta:", bas.date(), round(hafta.iloc[len(hafta) // 2], 1))
    yelpaze(d, bas); kural(); aylik()
    # ayni gunde en dusuk, orta ve en yuksek PTF: fiyat yayilimi en genis gunlerden, uretimi orta duzeyde olan
    g = d.groupby(d.index.date).agg(mn=("ptf", "min"), mx=("ptf", "max"), u=("g", "mean"))
    gun = d.loc[str(g[(g.u.between(.3 * CAP, .6 * CAP)) & (g.mn > 0)].eval("mx-mn").idxmax())].sort_values("ptf")
    egri(d, sorted([gun.index[0], gun.index[(gun.ptf - (gun.ptf.min() + gun.ptf.max()) / 2).abs().argmin()], gun.index[-1]]))
