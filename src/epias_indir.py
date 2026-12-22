"""EPIAS Seffaflik Platformu 2.0 veri indirici (santral + piyasa fiyatlari).

Calistirma:  python src/epias_indir.py
Kullanici adi/sifre yalnizca terminalde sorulur, hicbir dosyaya yazilmaz.
Alinan oturum bileti (TGT, ~2 saat gecerli) depo DISINDA, sistemin gecici
klasorunde 0600 izniyle saklanir; boylece tekrar calistirmada sifre sorulmaz.
"""
import calendar, getpass, os, sys, tempfile, threading, time, unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
import santral

BASE = os.environ.get("EPIAS_BASE", "https://seffaflik.epias.com.tr/electricity-service")
CAS = os.environ.get("EPIAS_CAS", "https://giris.epias.com.tr/cas/v1/tickets")
RAW = Path(os.environ.get("EPIAS_RAW", Path(__file__).resolve().parents[1] / "data" / "raw"))
TGT_FILE = Path(tempfile.gettempdir()) / f"epias_{os.getuid()}.tgt"
BASLANGIC, BITIS = (2024, 1), (2025, 12)


def sade(s):
    s = (s if isinstance(s, str) else "").replace("ı", "i").replace("İ", "I")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()


def bilet_al():
    if TGT_FILE.exists() and time.time() - TGT_FILE.stat().st_mtime < 100 * 60:
        return TGT_FILE.read_text().strip()
    if not sys.stdin.isatty():
        sys.exit("Gecerli EPIAS bileti yok: betigi bir terminalde calistirip giris yapin.")
    print("EPIAS Seffaflik Platformu girisi (kayit: https://kayit.epias.com.tr)")
    for _ in range(3):
        k = input("E-posta: ").strip()
        p = getpass.getpass("Sifre (ekranda gorunmez): ")
        r = requests.post(CAS, data={"username": k, "password": p},
                          headers={"Accept": "text/plain"}, timeout=30)
        del p
        if r.status_code in (200, 201) and r.text.strip().startswith("TGT"):
            fd = os.open(TGT_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(r.text.strip())
            print("Giris basarili.")
            return r.text.strip()
        print(f"Giris basarisiz (HTTP {r.status_code}), tekrar deneyin.")
    sys.exit(1)


S = requests.Session()


KILIT, SON_ISTEK = threading.Lock(), [0.0]


def hiz_siniri(aralik=0.9):
    """Platform siniri 80 istek/dk; istekler arasina en az 0,9 sn konur."""
    with KILIT:
        time.sleep(max(0, SON_ISTEK[0] + aralik - time.time()))
        SON_ISTEK[0] = time.time()


def istek(yol, govde=None, deneme=6):
    """govde None ise GET, degilse POST. 429/5xx icin bekleyip yeniden dener."""
    for i in range(deneme):
        hiz_siniri()
        try:
            r = (S.get(BASE + yol, timeout=60) if govde is None
                 else S.post(BASE + yol, json=govde, timeout=60))
        except requests.RequestException as e:
            hata = str(e)
        else:
            if r.status_code == 200:
                return r.json()
            hata = f"HTTP {r.status_code}: {r.text[:300]}"
            if r.status_code in (400, 401, 403, 404, 406):
                break
            if r.status_code == 429:
                time.sleep(25)
        time.sleep(1.5 * 2 ** i)
    raise RuntimeError(f"{yol} {govde} -> {hata}")


def ogeler(j):
    if isinstance(j, list):
        return j
    for k in ("items", "body", "content"):
        if k in j and j[k] is not None:
            return ogeler(j[k]) if isinstance(j[k], dict) else j[k]
    return []


def aylar():
    y, m = BASLANGIC
    while (y, m) <= BITIS:
        yield (f"{y}-{m:02d}-01T00:00:00+03:00",
               f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]}T00:00:00+03:00")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def seri(ad, yol, ek=None):
    """Aylik parcalar halinde indirir, data/raw/<ad>.csv olarak kaydeder."""
    hedef = RAW / f"{ad}.csv"
    if hedef.exists():
        print(f"  {ad}: zaten var, atlandi"); return pd.read_csv(hedef)
    def ay(a):
        return ogeler(istek(yol, {"startDate": a[0], "endDate": a[1], **(ek or {})}))
    try:
        with ThreadPoolExecutor(3) as ex:
            satir = [s for p in ex.map(ay, list(aylar())) for s in p]
    except RuntimeError as e:
        print(f"  {ad}: HATA {e}"); return None
    df = pd.DataFrame(satir).drop_duplicates()
    if df.empty:
        print(f"  {ad}: BOS"); return None
    df.to_csv(hedef, index=False)
    print(f"  {ad}: {len(df)} satir  [{df['date'].min()} .. {df['date'].max()}]")
    return df


def liste(ad, yol, govde=None):
    d = pd.DataFrame(ogeler(istek(yol, govde)))
    d.to_csv(RAW / f"liste_{ad}.csv", index=False)
    print(f"  liste {ad}: {len(d)}")
    return d


def eslesen(d, kolonlar, *kosullar):
    m = pd.Series(False, index=d.index)
    for k in kolonlar:
        if k in d:
            s = d[k].map(sade)
            for kos in kosullar:
                m |= s.map(lambda x: all(p in x for p in kos))
    return d[m]


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    S.headers.update({"TGT": bilet_al(), "Accept": "application/json",
                      "Content-Type": "application/json", "Accept-Language": "tr"})
    print("1) Piyasa fiyatlari")
    seri("ptf", "/v1/markets/dam/data/mcp")
    seri("smf", "/v1/markets/bpm/data/system-marginal-price")
    seri("sistem_yonu", "/v1/markets/bpm/data/system-direction")
    print("2) Santral kimlikleri")
    kos = ((santral.EIC,),)
    gz = eslesen(liste("gercek_zamanli", "/v1/generation/data/powerplant-list"),
                 ["eic"], *kos)
    ve = eslesen(liste("uevm", "/v1/generation/data/injection-quantity-powerplant-list"),
                 ["eic"], *kos)
    print(gz.to_string(), "\n", ve.to_string())
    print("3) Santral uretimi")
    for _, r in gz.iterrows():
        seri(f"uretim_gz_{r['id']}", "/v1/generation/data/realtime-generation", {"powerPlantId": int(r["id"])})
    for _, r in ve.iterrows():
        seri(f"uevm_{r['id']}", "/v1/generation/data/injection-quantity", {"powerplantId": int(r["id"])})
    print("4) Santralin kendi plani (KGUP)")
    for oid in (santral.ORG_ID,):
        u = liste(f"uevcb_{oid}", "/v1/generation/data/uevcb-list",
                  {"organizationId": oid, "startDate": "2025-01-01T00:00:00+03:00"})
        print(u.to_string())
        for _, b in u.iterrows():
            ek = {"organizationId": oid, "uevcbId": int(b["id"]), "region": "TR1"}
            seri(f"kgup_ilk_{b['id']}", "/v1/generation/data/dpp-first-version", ek)
            seri(f"kgup_{b['id']}", "/v1/generation/data/dpp", ek)
    print("INDIRME BITTI ->", RAW)


if __name__ == "__main__":
    main()
