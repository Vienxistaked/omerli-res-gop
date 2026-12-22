"""2025 yili uzlastirma kurallari (DUY md. 110-111 ve EPDK kurul kararlari).

Dengesizlik (RG 21.01.2025/32789, formul 17):
    pozitif (fazla uretim) : +EDM x min(PTF, SMF) x (1 - l)
    negatif (eksik uretim) : -EDM x max(PTF, SMF) x (1 + k),   k = l = 0,03
KUPST (formul 17a; EPDK 21.11.2024/13025, yururluk 01.01.2025):
    KUPSM = max(0, |UEVM - KGUP| - m x KGUP),  m = 0,17 (ruzgar)
    KUPST = KUPSM x max(750, PTF, SMF) x n,    n = 0,03 (ariza bildirimi < 40/ay)
"""
import numpy as np

K = L = 0.03
M_TOL, N_KUPST, KUPST_TABAN = 0.17, 0.03, 750.0


def ceza_birim(ptf, smf, k=K, l=L):
    """PTF'ye gore birim kayiplar: (fazla uretim, eksik uretim) TL/MWh."""
    return ptf - (1 - l) * np.minimum(ptf, smf), (1 + k) * np.maximum(ptf, smf) - ptf


def uzlastir(q, g, ptf, smf, k=K, l=L, m=M_TOL, n=N_KUPST, taban=KUPST_TABAN):
    """q: GOP'te eslesen satis (=KGUP), g: UEVM. Saatlik TL bilesenleri."""
    fazla, eksik = np.maximum(g - q, 0), np.maximum(q - g, 0)
    gop = q * ptf
    poz = fazla * np.minimum(ptf, smf) * (1 - l)
    neg = -eksik * np.maximum(ptf, smf) * (1 + k)
    kupsm = np.maximum(np.abs(g - q) - m * q, 0)
    kupst = -kupsm * np.maximum(np.maximum(ptf, smf), taban) * n
    return dict(gop=gop, poz=poz, neg=neg, kupst=kupst, net=gop + poz + neg + kupst,
                fazla=fazla, eksik=eksik, kupsm=kupsm,
                dengesizlik_maliyeti=g * ptf - (gop + poz + neg))
