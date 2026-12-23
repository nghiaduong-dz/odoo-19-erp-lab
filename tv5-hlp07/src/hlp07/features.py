import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import HashingVectorizer, TfidfTransformer, CountVectorizer
from sklearn.decomposition import TruncatedSVD
from .common import norm, tokens


def doc_text(d):
    return f"{d['title']} {d['body']}"


class BM25:
    def __init__(self, texts, k1=1.5, b=0.75):
        self.cv = CountVectorizer(tokenizer=tokens, token_pattern=None, lowercase=False, binary=False)
        tf = self.cv.fit_transform(texts).tocsr().astype(np.float32)
        n = tf.shape[0]
        df = np.asarray((tf > 0).sum(0)).ravel()
        self.idf = np.log(1 + (n - df + 0.5) / (df + 0.5)).astype(np.float32)
        dl = np.asarray(tf.sum(1)).ravel()
        avg = dl.mean()
        tf = tf.tocoo()
        denom = tf.data + k1 * (1 - b + b * dl[tf.row] / avg)
        w = self.idf[tf.col] * tf.data * (k1 + 1) / denom
        self.W = sparse.csr_matrix((w, (tf.row, tf.col)), shape=tf.shape)

    def scores(self, query):
        q = self.cv.transform([query])
        q.data[:] = 1
        return np.asarray((self.W @ q.T).todense()).ravel()


class TextVectorizer:
    """word 1-2gram + char_wb 3-5gram hashed TF-IDF, accent-insensitive."""
    def __init__(self, nf=2 ** 15):
        self.w = HashingVectorizer(n_features=nf, analyzer="word", ngram_range=(1, 2), preprocessor=norm,
                                   token_pattern=r"[a-z0-9_.\-]+", alternate_sign=False, norm=None)
        self.c = HashingVectorizer(n_features=nf, analyzer="char_wb", ngram_range=(3, 5), preprocessor=norm,
                                   alternate_sign=False, norm=None)
        self.tfidf = TfidfTransformer(sublinear_tf=True)
        self.nf = nf * 2

    def _raw(self, texts):
        return sparse.hstack([self.w.transform(texts), self.c.transform(texts)]).tocsr()

    def fit(self, texts):
        self.tfidf.fit(self._raw(texts)); return self

    def transform(self, texts):
        return self.tfidf.transform(self._raw(texts)).tocsr().astype(np.float32)


def lsa_init(X, dim=128, seed=0):
    svd = TruncatedSVD(n_components=dim, random_state=seed, algorithm="randomized", n_iter=5)
    svd.fit(X)
    return svd.components_.T.astype(np.float32)  # F x D


def l2(z, eps=1e-8):
    return z / (np.linalg.norm(z, axis=1, keepdims=True) + eps)
