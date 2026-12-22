# Ömerli RES için GÖP tahmin ve teklif sistemi

EEM3146 Elektrik Piyasası Dersi, 2026-2027 Güz, ara sınav ödevi.

Ömerli RES (Silivri, 100 MWe, EIC `40W000000016065G`) için gün öncesi piyasasına (GÖP) saatlik,
fiyat kademeli satış teklifi üreten bir sistem. 2025 yılının 8.760 saatinde, yalnızca teklif anında
(D-1, 12:30) bilinen veriyle sınanmıştır.

Yazılım, aynı ders için hazırlanan [istanbul-res-gop](https://github.com/Vienxistaked/istanbul-res-gop) ile ortaktır;
santral verisi, eğitilen modeller ve sonuçlar Ömerli RES'e aittir. Santrale özgü ayarlar `src/santral.py` içindedir.

## Çalıştırma

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python src/calistir.py       # yürüyen pencere: eğitim + teklifler (~3-7 dk)
.venv/bin/python src/degerlendir.py    # gelir, dengesizlik, KÜPST tabloları -> results/
.venv/bin/python src/kural_analizi.py  # teklif kuralının 2024 gerekçesi
.venv/bin/python src/gorseller.py      # şekiller -> figures/
.venv/bin/python src/kontrol.py        # sızıntı ve uzlaştırma denetimleri
```

Ham veri `data/raw/` içinde hazırdır. Yeniden indirmek için dosyaları silip:

```bash
.venv/bin/python src/epias_indir.py    # EPİAŞ Şeffaflık hesabı ister; şifre dosyaya yazılmaz
.venv/bin/python src/hava_indir.py     # Open-Meteo arşivi, hesap gerekmez
```

## Yapı

| Dosya | İçerik |
|---|---|
| `src/santral.py` | Santrale özgü ayarlar: EIC, kurulu güç, konum |
| `src/epias_indir.py` | EPİAŞ Şeffaflık 2.0: PTF, SMF, sistem yönü, gerçek zamanlı üretim, UEVM, KGÜP |
| `src/hava_indir.py` | ECMWF IFS (D-1 00Z koşusu), ICON ve GFS arşiv tahminleri |
| `src/veri.py` | Birleştirme ve öznitelikler (üretim en geç D-2) |
| `src/piyasa.py` | 2025 dengesizlik ve KÜPST uzlaştırma kuralları |
| `src/model.py` | Kantil regresyon ormanı ve fiyata bağlı teklif kuralı |
| `src/calistir.py` | Aylık yeniden eğitimli yürüyen pencere deneyi |
| `src/degerlendir.py`, `src/gorseller.py` | Tablolar ve şekiller |
| `data/processed/` | Saatlik tahmin, teklif ve teklif eğrileri |

## Veri kaynakları

EPİAŞ Şeffaflık Platformu · Open-Meteo (ECMWF, DWD, NOAA; CC BY 4.0) · OpenStreetMap (türbin konumları; ODbL)
