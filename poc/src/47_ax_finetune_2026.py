"""SKT A.X 인코더를 2026년 기사의 LLM 판정으로 미세조정한다 (인코더와 분류 헤드를 함께 학습).

헤드는 두 가지다. single은 내용 토큰 평균 하나, multi는 CLS·평균·최댓값을 이어 붙인 것(한국은행 '다중표현'을 이렇게 해석했다).
에폭 수는 2026-01~06 학습 → 07~08 검증 손실로 고르고, 같은 일정으로 01~08을 다시 학습해 09~11을 예측한다.
--select f1은 검증 F1로 고르는 사후 비교이며 모형 이름에 _f1sel이 붙는다 (손실 기준이 1에폭에서 멈춘 실행이 있어 추가).
방향 과제는 내림 기사가 적어 클래스 가중 교차엔트로피를 쓴다. 시점 과제는 현재·미래 두 출력을 함께 학습한다.
실행: TOKENIZERS_PARALLELISM=false poc/.venv/bin/python -I poc/src/47_ax_finetune_2026.py [--tasks dir,time,rel] [--seeds 42]
결과: poc/out/article_clf_2026/finetune_scores.csv, finetune_predictions.parquet, finetune_vs_baselines.csv (46번을 먼저 실행)
"""
import argparse
import sys
import time
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from huggingface_hub import snapshot_download
from sklearn.metrics import f1_score, hamming_loss
from torch import nn
from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
base = import_module('46_article_classifiers_2026')
vectors = import_module('45_ax_article_vectors_2026')
OUT = base.OUT
VAL_START = '2026-07'
BATCH, RATE, MAX_EPOCHS = 16, 3e-5, 5
DEVICE = 'mps' if torch.backends.mps.is_available() else 'cuda' if torch.cuda.is_available() else 'cpu'


class Classifier(nn.Module):
    def __init__(self, encoder, outputs, multi):
        super().__init__()
        self.encoder, self.multi = encoder, multi
        self.drop = nn.Dropout(0.1)
        self.out = nn.Linear(encoder.config.hidden_size*(3 if multi else 1), outputs)

    def forward(self, input_ids, attention_mask, keep):
        hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        keep = keep.unsqueeze(-1)
        rep = (hidden*keep).sum(1)/keep.sum(1).clamp_min(1)
        if self.multi:
            rep = torch.cat([hidden[:, 0], rep, hidden.masked_fill(~keep, -1e4).max(1).values], dim=-1)
        return self.out(self.drop(rep))


def encode(tok, texts):
    batch = tok(texts, padding=True, truncation=True, max_length=vectors.MAX_LENGTH, return_tensors='pt',
                return_special_tokens_mask=True)
    keep = batch['attention_mask'].bool() & ~batch['special_tokens_mask'].bool()
    return dict(input_ids=batch['input_ids'].to(DEVICE), attention_mask=batch['attention_mask'].to(DEVICE), keep=keep.to(DEVICE))


def train(snapshot, tok, texts, y, fit_rows, eval_rows, epochs, multi, kind, seed):
    """epochs만큼 학습하면서 매 에폭 끝에 eval_rows의 손실과 확률을 기록한다. 일정은 항상 MAX_EPOCHS 기준이다."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    encoder = AutoModel.from_pretrained(snapshot, attn_implementation='eager', dtype=torch.float32)
    model = Classifier(encoder, 2 if kind == 'time' else len(np.unique(y)), multi).to(DEVICE)
    target = torch.tensor(y, dtype=torch.float32 if kind == 'time' else torch.long)
    if kind == 'time':
        loss_fn = nn.BCEWithLogitsLoss()
    else:
        counts = np.bincount(y[fit_rows])
        weight = torch.tensor(len(fit_rows)/(len(counts)*counts), dtype=torch.float32, device=DEVICE) if kind == 'dir' else None
        loss_fn = nn.CrossEntropyLoss(weight=weight)
    opt = torch.optim.AdamW(model.parameters(), lr=RATE, weight_decay=0.01)
    steps = int(np.ceil(len(fit_rows)/BATCH))*MAX_EPOCHS
    sched = get_linear_schedule_with_warmup(opt, int(0.1*steps), steps)
    history = []
    for epoch in range(epochs):
        model.train()
        order = rng.permutation(fit_rows)
        for start in range(0, len(order), BATCH):
            rows = order[start:start+BATCH]
            loss = loss_fn(model(**encode(tok, [texts[i] for i in rows])), target[rows].to(DEVICE))
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
        model.eval()
        logits = []
        with torch.inference_mode():
            for start in range(0, len(eval_rows), 64):
                logits.append(model(**encode(tok, [texts[i] for i in eval_rows[start:start+64]])))
        logits = torch.cat(logits)
        loss = loss_fn(logits, target[eval_rows].to(DEVICE)).item()
        proba = (torch.sigmoid(logits) if kind == 'time' else torch.softmax(logits, -1)).cpu().numpy()
        history.append((loss, proba))
    del model, encoder, opt
    if DEVICE == 'mps':
        torch.mps.empty_cache()
    return history


def save(scores, preds):
    """이전 실행 결과에 이번 결과를 합친다. 같은 과제·모형·시드는 새 값으로 바꾼다."""
    for frame, name, keys in ((pd.DataFrame(scores), 'finetune_scores.csv', ['task', 'model', 'seed']),
                              (pd.concat(preds), 'finetune_predictions.parquet', ['id', 'task', 'model', 'seed'])):
        path = OUT/name
        if path.exists():
            old = pd.read_csv(path) if name.endswith('.csv') else pd.read_parquet(path)
            frame = pd.concat([old, frame], ignore_index=True).drop_duplicates(keys, keep='last')
        frame.to_csv(path, index=False) if name.endswith('.csv') else frame.to_parquet(path, index=False)


def compare(reps=2000):
    """같은 시험 기사에서 미세조정 모형과 46번의 기준 모형을 짝지어 비교한다 (기사 재표집 95% 구간)."""
    ours = pd.read_parquet(OUT/'finetune_predictions.parquet')
    ref = pd.read_parquet(OUT/'predictions.parquet')
    parts = []
    for (kind, model, seed), g in ours.groupby(['task', 'model', 'seed']):
        proba = np.vstack(g.proba.to_numpy())
        if kind == 'time':
            for col, part in enumerate(('cur', 'fut')):
                parts.append(pd.DataFrame(dict(id=g.id.to_numpy(), task=part, model=model, seed=seed,
                                               pred=(proba[:, col] >= 0.5).astype(int).astype(str))))
        else:
            pred = np.array(['D', 'N', 'U'])[proba.argmax(1)] if kind == 'dir' else proba.argmax(1).astype(str)
            parts.append(pd.DataFrame(dict(id=g.id.to_numpy(), task=kind, model=model, seed=seed, pred=pred)))
    ours = pd.concat(parts, ignore_index=True)
    rng = np.random.default_rng(base.SEED)
    rows = []
    for (task, model, seed), g in ours.groupby(['task', 'model', 'seed']):
        f1 = (lambda a, b: f1_score(a, b, average='macro')) if task == 'dir' else (lambda a, b: f1_score(a, b, pos_label='1', zero_division=0))
        for other in ('rule', 'tfidf_lr', 'ax_mean_lr', 'ax_mean_lgbm'):
            r = ref[(ref.task == task) & (ref.model == other)]
            if r.empty:
                continue
            m = g.merge(r[['id', 'truth', 'pred']], on='id', suffixes=('', '_ref'), validate='one_to_one')
            assert len(m) == len(g) == len(r)
            y, a, b = (m[c].to_numpy(str) for c in ('truth', 'pred', 'pred_ref'))
            draws = rng.integers(0, len(y), (reps, len(y)))
            acc = [(a[i] == y[i]).mean()-(b[i] == y[i]).mean() for i in draws]
            f = [f1(y[i], a[i])-f1(y[i], b[i]) for i in draws]
            rows.append(dict(task=task, model=model, seed=seed, versus=other, n=len(y),
                             acc_diff=(a == y).mean()-(b == y).mean(), acc_lo=np.percentile(acc, 2.5), acc_hi=np.percentile(acc, 97.5),
                             f1_diff=f1(y, a)-f1(y, b), f1_lo=np.percentile(f, 2.5), f1_hi=np.percentile(f, 97.5)))
    out = pd.DataFrame(rows)
    out.to_csv(OUT/'finetune_vs_baselines.csv', index=False)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tasks', default='dir,time,rel')
    ap.add_argument('--variants', default='single,multi')
    ap.add_argument('--seeds', default='42')
    ap.add_argument('--select', default='loss', choices=['loss', 'f1'],
                    help='에폭 수를 고르는 검증 기준. loss가 처음 정한 방식이고, f1은 시험 결과를 본 뒤 추가한 사후 비교다')
    ap.add_argument('--compare-only', action='store_true', help='학습 없이 저장된 예측으로 비교표만 다시 만든다')
    args = ap.parse_args()
    if args.compare_only:
        print(compare().round(4).to_string(index=False))
        return
    data, feats = base.load()
    texts, ym = feats['text'].tolist(), data.ym.to_numpy(str)
    snapshot = snapshot_download(vectors.MODEL, revision=vectors.REVISION, local_files_only=True)
    tok = AutoTokenizer.from_pretrained(snapshot)
    rel = data.rel.eq('Y').to_numpy()
    classes = np.array(['D', 'N', 'U'])
    tasks = {'rel': (np.ones(len(data), bool), rel.astype(int)),
             'dir': (rel, np.searchsorted(classes, data.dir.to_numpy(str))),
             'time': (rel, np.column_stack([data.cur.eq('Y'), data.fut.eq('Y')]).astype(int))}
    scores, preds = [], []
    for kind in args.tasks.split(','):
        use, y = tasks[kind]
        early = np.flatnonzero(use & (ym < VAL_START))
        late = np.flatnonzero(use & (ym >= VAL_START) & (ym <= base.TRAIN_END))
        test = np.flatnonzero(use & (ym > base.TRAIN_END))
        for variant in args.variants.split(','):
            for seed in map(int, args.seeds.split(',')):
                began = time.time()
                val = train(snapshot, tok, texts, y, early, late, MAX_EPOCHS, variant == 'multi', kind, seed)
                if kind == 'time':
                    val_f1 = [np.mean([f1_score(y[late][:, c], p[:, c] >= 0.5, zero_division=0) for c in (0, 1)]) for _, p in val]
                else:
                    val_f1 = [f1_score(y[late], p.argmax(1), average='macro' if kind == 'dir' else 'binary') for _, p in val]
                best = int(np.argmax(val_f1) if args.select == 'f1' else np.argmin([loss for loss, _ in val])) + 1
                final = train(snapshot, tok, texts, y, np.concatenate([early, late]), test, best, variant == 'multi', kind, seed)
                proba = final[-1][1]
                name = 'ax_finetune' + ('_multi' if variant == 'multi' else '') + ('_f1sel' if args.select == 'f1' else '')
                common = dict(model=name, seed=seed, epochs=best, n_train=len(early)+len(late), n_test=len(test),
                              val_loss=' '.join(f'{loss:.3f}' for loss, _ in val), val_f1=' '.join(f'{v:.3f}' for v in val_f1))
                if kind == 'rel':
                    scores.append(dict(task='rel', **common, **base.score('rel', y[test], proba.argmax(1), proba[:, 1])))
                elif kind == 'dir':
                    scores.append(dict(task='dir', **common, **base.score('dir', classes[y[test]], classes[proba.argmax(1)])))
                else:
                    hard = (proba >= 0.5).astype(int)
                    for col, part in enumerate(('cur', 'fut')):
                        scores.append(dict(task=part, **common, hamming=hamming_loss(y[test], hard),
                                           **base.score(part, y[test][:, col], hard[:, col], proba[:, col])))
                preds.append(pd.DataFrame(dict(id=data.id.to_numpy()[test], task=kind, model=name, seed=seed, proba=list(proba))))
                print(f"{kind} {name} seed {seed}: 에폭 {best}, 정확도 {scores[-1]['accuracy']:.4f}, {time.time()-began:.0f}초", flush=True)
                save(scores, preds)
    pd.set_option('display.width', 250, 'display.max_columns', 40)
    if scores:
        print(pd.DataFrame(scores).drop(columns=['n_train', 'n_test']).round(4).to_string(index=False))
    print(compare().round(4).to_string(index=False))


if __name__ == '__main__':
    main()
