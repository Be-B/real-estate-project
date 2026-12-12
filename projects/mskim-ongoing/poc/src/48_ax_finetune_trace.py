"""미세조정이 진행되는 동안 값이 어떻게 바뀌는지 기록한다 (방향 과제, 설명용).

47번과 같은 설정으로 2026-01~08 관련 기사를 3에폭 학습하면서, 에폭마다 학습 벌점 평균과
시험 기사 한 건의 확률, 시험 정확도를 적는다. 에폭마다 시험 기사를 채점하므로 성능 평가가 아니라
과정 설명에만 쓴다. 맥북 GPU 연산은 실행마다 값이 조금 달라질 수 있다.
실행: TOKENIZERS_PARALLELISM=false poc/.venv/bin/python -I poc/src/48_ax_finetune_trace.py
결과: poc/out/article_clf_2026/finetune_trace.csv, finetune_trace.json
"""
import json
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from huggingface_hub import snapshot_download
from torch import nn
from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
ft = import_module('47_ax_finetune_2026')
base, vectors, DEVICE = ft.base, ft.vectors, ft.DEVICE
EPOCHS, SEED, EXAMPLE = 3, 42, '강남3구 집값 다 꺾였다'


def main():
    data, feats = base.load()
    texts, ym = feats['text'].tolist(), data.ym.to_numpy(str)
    rel, classes = data.rel.eq('Y').to_numpy(), np.array(['D', 'N', 'U'])
    y = np.searchsorted(classes, data.dir.to_numpy(str))
    train, test = np.flatnonzero(rel & (ym <= base.TRAIN_END)), np.flatnonzero(rel & (ym > base.TRAIN_END))
    example = next(i for i in test if EXAMPLE in data.title[i])
    snapshot = snapshot_download(vectors.MODEL, revision=vectors.REVISION, local_files_only=True)
    tok = AutoTokenizer.from_pretrained(snapshot)
    torch.manual_seed(SEED)
    model = ft.Classifier(AutoModel.from_pretrained(snapshot, attn_implementation='eager', dtype=torch.float32), 3, False).to(DEVICE)
    before = {k: v.detach().cpu().clone() for k, v in model.encoder.state_dict().items() if v.dtype.is_floating_point}
    counts = np.bincount(y[train])
    weight = torch.tensor(len(train)/(3*counts), dtype=torch.float32, device=DEVICE)
    loss_fn, target = nn.CrossEntropyLoss(weight=weight), torch.tensor(y)

    def proba(rows):
        model.eval()
        with torch.inference_mode():
            parts = [torch.softmax(model(**ft.encode(tok, [texts[i] for i in rows[s:s+64]])), -1).cpu() for s in range(0, len(rows), 64)]
        return torch.cat(parts).numpy()

    def vector(i):
        model.eval()
        with torch.inference_mode():
            e = ft.encode(tok, [texts[i]])
            hidden = model.encoder(input_ids=e['input_ids'], attention_mask=e['attention_mask']).last_hidden_state
            keep = e['keep'].unsqueeze(-1)
            return ((hidden*keep).sum(1)/keep.sum(1)).cpu().numpy()[0]

    def record(stage, steps, loss):
        p, one = proba(test), proba([example])[0]
        row = dict(stage=stage, steps=steps, train_loss=loss, p_down=one[0], p_neutral=one[1], p_up=one[2],
                   example_loss=-np.log(one[0]), test_accuracy=(p.argmax(1) == y[test]).mean())
        print({k: round(float(v), 3) if k != 'stage' else v for k, v in row.items()}, flush=True)
        return row

    start = vector(example)
    rows = [record('학습 전', 0, np.nan)]
    opt = torch.optim.AdamW(model.parameters(), lr=ft.RATE, weight_decay=0.01)
    per_epoch = int(np.ceil(len(train)/ft.BATCH))
    sched = get_linear_schedule_with_warmup(opt, int(0.1*per_epoch*ft.MAX_EPOCHS), per_epoch*ft.MAX_EPOCHS)
    rng = np.random.default_rng(SEED)
    for epoch in range(EPOCHS):
        model.train()
        order, losses = rng.permutation(train), []
        for s in range(0, len(order), ft.BATCH):
            batch = order[s:s+ft.BATCH]
            loss = loss_fn(model(**ft.encode(tok, [texts[i] for i in batch])), target[batch].to(DEVICE))
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            losses.append(loss.item())
        rows.append(record(f'{epoch+1}에폭 뒤', per_epoch*(epoch+1), float(np.mean(losses))))
    end = vector(example)
    after = {k: v.detach().cpu() for k, v in model.encoder.state_dict().items() if k in before}
    moved = sum((after[k]-before[k]).abs().sum().item() for k in before)
    size = sum(before[k].abs().sum().item() for k in before)
    info = dict(example_title=data.title[example], example_provider=data.provider[example], example_month=ym[example],
                example_label=str(classes[y[example]]), n_train=len(train), n_test=len(test),
                class_counts=dict(zip(classes.tolist(), counts.tolist())), class_weights=[round(w, 2) for w in weight.tolist()],
                encoder_numbers=sum(p.numel() for p in model.encoder.parameters()),
                head_numbers=sum(p.numel() for p in model.out.parameters()), steps_per_epoch=per_epoch, batch=ft.BATCH,
                rate=ft.RATE, vector_before=[round(float(v), 3) for v in start[:5]], vector_after=[round(float(v), 3) for v in end[:5]],
                vector_cosine=float(start@end/np.linalg.norm(start)/np.linalg.norm(end)), encoder_relative_change=moved/size)
    pd.DataFrame(rows).to_csv(base.OUT/'finetune_trace.csv', index=False)
    (base.OUT/'finetune_trace.json').write_text(json.dumps(info, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(info, ensure_ascii=False))


if __name__ == '__main__':
    main()
