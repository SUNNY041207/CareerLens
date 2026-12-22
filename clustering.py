"""Skill co-occurrence in the active job snapshot. No member data or language model."""
import os

# Set before loading the OpenMP runtime, particularly on Windows.
os.environ.setdefault("OMP_NUM_THREADS", "1")

SEED = 42
MAX_SAMPLE = 2000


def analyse(jobs):
    import numpy as np
    from sklearn.cluster import KMeans
    from sklearn.metrics import pairwise_distances, silhouette_score
    from sklearn.preprocessing import MultiLabelBinarizer, normalize
    from threadpoolctl import threadpool_limits

    n = len(jobs)
    distinct = len({frozenset(j['skills']) for j in jobs})
    result = dict(n=n, distinct=distinct, sample=min(MAX_SAMPLE, n), runs=[], best=None, skipped=[])
    if n < 3 or distinct < 2:
        return result
    encoder = MultiLabelBinarizer(sparse_output=True)
    binary = encoder.fit_transform(j['skills'] for j in jobs)
    x = normalize(binary)
    result['dimensions'] = x.shape[1]
    baseline = np.asarray(binary.mean(axis=0)).ravel()
    sample = np.random.default_rng(SEED).choice(n, result['sample'], replace=False)
    with threadpool_limits(limits=1):
        distances = pairwise_distances(x[sample])
        np.fill_diagonal(distances, 0)
        for k in range(2, min(8, n - 1, distinct) + 1):
            model = KMeans(n_clusters=k, random_state=SEED, n_init=5, algorithm='lloyd').fit(x)
            labels = model.labels_
            if not 1 < len(set(labels[sample])) < len(sample):
                result['skipped'].append(dict(k=k, reason='抽样岗位未能形成有效分组'))
                continue
            score = silhouette_score(distances, labels[sample], metric='precomputed')
            groups = []
            for label in range(k):
                ids = np.flatnonzero(labels == label)
                if not len(ids):
                    continue
                counts = np.asarray(binary[ids].sum(axis=0)).ravel()
                rates = counts / len(ids)
                # Prefer skills overrepresented here to generic, high-frequency words.
                order = np.argsort(baseline - rates, kind='stable')
                terms = [dict(name=str(encoder.classes_[i]), count=int(counts[i]),
                              rate=float(rates[i]), base=float(baseline[i]))
                         for i in order if rates[i] > baseline[i]][:5]
                pair = None
                if len(terms) >= 2:
                    pair = int(np.count_nonzero(binary[ids][:, order[:2]].sum(axis=1) == 2))
                # Unit length rows: highest dot product = smallest distance to this center.
                affinity = x[ids] @ model.cluster_centers_[label]
                examples, seen = [], set()
                for idx in ids[np.argsort(-affinity, kind='stable')]:
                    job = jobs[idx]
                    if job['company'] not in seen:
                        examples.append(job)
                        seen.add(job['company'])
                        if len(examples) == 3:
                            break
                draw = np.random.default_rng([SEED, k, label]).choice(ids, min(5, len(ids)), replace=False)
                groups.append(dict(n=len(ids), terms=terms, pair=pair, examples=examples,
                                   audit=[jobs[i] for i in draw]))
            if len(groups) == k:
                groups.sort(key=lambda g: -g['n'])
                result['runs'].append(dict(k=k, score=float(score), sse=float(model.inertia_), groups=groups))
            else:
                result['skipped'].append(dict(k=k, reason='存在空簇'))
    if result['runs']:
        result['best'] = max(result['runs'], key=lambda run: run['score'])['k']
    return result
