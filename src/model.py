"""Tahmin ve teklif katmani.
(1) Uretim: kantil regresyon ormani (Extra-Trees) ile saatlik olasilik dagilimi.
(2) Teklif: fiyat seviyesine bagli kantil kurali  tau(p) = a + b * p / tavan,  b >= 0.
    (a, b) gecmis orneklem disi tahminlerde GERCEKLESEN uzlastirma kaybini enkucukler."""
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor
from piyasa import uzlastir
from veri import URETIM, sec

TAU = np.array([.02, .05, .1, .15, .2, .25, .3, .35, .4, .45, .5, .55, .6, .65, .7, .75, .8, .85, .9, .95, .98])
P_ORMAN = dict(n_estimators=400, min_samples_leaf=15, max_features=.4, n_jobs=2, random_state=0)
A_IZGARA = np.round(np.arange(.15, .701, .05), 2)
B_IZGARA = np.round(np.arange(0, .601, .05), 2)


def orman_kantil(X, y, Xt, par=P_ORMAN):
    """Meinshausen (2006): test noktasinin dustugu yapraklardaki egitim gozlemlerinin
    agirlikli ampirik dagilimindan kantiller."""
    et = ExtraTreesRegressor(**par).fit(X, y)
    Le, Lt = et.apply(X), et.apply(Xt)
    o = np.argsort(y, kind="stable"); ys = y[o]
    W = np.zeros((len(Xt), len(y)), dtype=np.float32)
    for k in range(Le.shape[1]):
        es = Lt[:, k][:, None] == Le[:, k][None, :]
        W += es / es.sum(1, keepdims=True)
    C = np.cumsum(W[:, o], axis=1) / Le.shape[1]
    return np.stack([ys[np.minimum((C < q - 1e-6).sum(1), len(ys) - 1)] for q in TAU], axis=1)


def _xy(x, y):
    X = x[sec(x, URETIM)].ffill().bfill()            # yalniz gun basi/sonu komsu saat bosluklari
    return X.to_numpy(np.float32), y.to_numpy()


def orneklem_disi(x, y, idx, kat=6, ara=72, agac=120):
    """Egitim penceresi icinde ardisik bloklarla capraz tahmin (bloklar arasi 3 gun bosluk)."""
    X, Y = _xy(x, y)
    return np.concatenate([orman_kantil(X[d], Y[d], X[b], P_ORMAN | dict(n_estimators=agac)) for b in np.array_split(idx, kat)
                           for d in [idx[(idx < b[0] - ara) | (idx > b[-1] + ara)]]])


def miktar(Q, tau):
    """Her satirin kantil fonksiyonunu tau noktasinda okur."""
    j = np.clip(np.searchsorted(TAU, tau) - 1, 0, len(TAU) - 2)
    i = np.arange(len(Q)); w = np.clip((tau - TAU[j]) / (TAU[j + 1] - TAU[j]), 0, 1)
    return Q[i, j] * (1 - w) + Q[i, j + 1] * w


def kural_ogren(Q, g, ptf, smf, tavan):
    """Toplam kaybi (dengesizlik + KUPST) enkucukleyen (a, b) ve sabit tau (b = 0)."""
    ust = (g * ptf).sum()
    J = np.array([[ust - uzlastir(miktar(Q, np.clip(a + b * ptf / tavan, .02, .98)), g, ptf, smf)["net"].sum()
                   for b in B_IZGARA] for a in A_IZGARA])
    i, j = np.unravel_index(J.argmin(), J.shape)
    return (A_IZGARA[i], B_IZGARA[j]), A_IZGARA[J[:, 0].argmin()], J


def lot(q):
    return np.round(np.maximum(q, 0), 1)             # 1 lot = 0,1 MWh
