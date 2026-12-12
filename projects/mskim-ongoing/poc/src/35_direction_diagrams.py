"""분류 보고서용 데이터 흐름·문서 판독·시점·트리 설명 도해를 만든다."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import pandas as pd
import joblib
import subprocess

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'out/direction/illustrations'
NAVY='#193744'; TEAL='#17665F'; ORANGE='#AD5130'; MUTED='#4F6570'
BG='#F6F8F5'; EDGE='#CAD6D4'; PAPER='#FFFFFF'; PALE='#E2EEE9'; WARM='#FAEAE0'
font_path=subprocess.check_output(['fc-match','Apple SD Gothic Neo:lang=ko','-f','%{file}'],text=True)
def font(n): return ImageFont.truetype(font_path,n)
def board(h):
    im=Image.new('RGB',(1600,h),BG)
    return im,ImageDraw.Draw(im)
def txt(d,x,y,s,size=32,fill=NAVY):
    d.text((x,y),s,font=font(size),fill=fill,anchor='lt')
def card(d,x,y,w,h,fill=PAPER):
    d.rounded_rectangle((x,y,x+w,y+h),radius=20,fill=fill,outline=EDGE,width=2)
def arrow(d,x1,y1,x2,y2):
    d.line((x1,y1,x2,y2),fill=TEAL,width=4)
    ux,uy=np.array([x2-x1,y2-y1])/np.hypot(x2-x1,y2-y1)
    d.polygon([(x2,y2),(x2-16*ux+7*uy,y2-16*uy-7*ux),(x2-16*ux-7*uy,y2-16*uy+7*ux)],fill=TEAL)
def pipeline():
    im,d=board(494)
    items=[('기사','제목·발췌문','방향과 전망 표현'),('기준금리','금리 변경일','월말 수준과 변화폭'),('정부 정책','발표일·제목','강화·완화·공급'),('유튜브','게시일·영상 제목','상승·하락·대출 표현')]
    for i,(a,b,c) in enumerate(items):
        x=18+i*396;card(d,x,20,376,155)
        txt(d,x+22,40,a,34,TEAL);txt(d,x+22,90,b,27);txt(d,x+22,130,c,25,MUTED)
        d.line((x+188,175,x+188,209,802,209),fill=TEAL,width=3)
    arrow(d,802,210,802,242)
    card(d,147,250,1306,98,PALE);txt(d,187,284,'기준월과 자치구로 결합   ·   같은 달의 전국 정책·금리는 여러 구가 공유',34)
    arrow(d,800,352,800,381);card(d,183,389,1234,82)
    txt(d,218,415,'1개월 분류기           3개월 분류기           6개월 분류기           12개월 분류기',31)
    im.save(OUT/'four_sources.png')
def documents():
    im,d=board(506)
    for x,title,date,quote1,quote2,field,value in [
        (20,'신문 기사','서울경제  |  2019.01.20','서울 집값','10주째 하락','읽어낸 표현','서울 · 집값 · 하락'),
        (821,'정책 보도자료','금융위원회  |  2025.06.27','수도권 중심의','가계부채 관리 강화 방안','읽어낸 표현','가계부채 · 관리 강화')]:
        card(d,x,16,755,466);txt(d,x+35,45,title,31,TEAL);txt(d,x+35,101,date,26,MUTED)
        d.line((x+35,151,x+720,151),fill=EDGE,width=3)
        txt(d,x+35,183,quote1,42);d.rounded_rectangle((x+30,249,x+692,313),radius=8,fill=WARM)
        txt(d,x+35,261,quote2,43)
        txt(d,x+35,352,field,25,MUTED);txt(d,x+35,393,value,36,ORANGE)
    im.save(OUT/'document_reading.png')
def timeline():
    im,d=board(430)
    data=[('2025년 4월','거래 입력','신고 시차 2개월','3,675.86만원/㎡'),('2025년 6월','월말에 예측','6월 뉴스·정책·금리','예측 당시의 입력 확정'),('2025년 12월','6개월 정답','12월 가격 / 6월 가격','실현 변동률 −6.78%'),('2026년 2월','학습 가능월','정답에 신고 여유 추가','그 이후 학습에 편입')]
    for i,(date,title,a,b) in enumerate(data):
        x=31+i*391;txt(d,x,46,date,34,TEAL if i<2 else ORANGE)
        if i<3:arrow(d,x+20,136,x+380,136)
        d.ellipse((x,122,x+28,150),fill=TEAL if i<2 else ORANGE)
        card(d,x,185,356,197,PALE if i<2 else WARM)
        txt(d,x+18,207,title,33);txt(d,x+18,279,a,25);txt(d,x+18,323,b,24,MUTED)
    im.save(OUT/'forecast_clock.png')
def tree():
    pack=joblib.load(ROOT/'out/direction/models/forest_full_6m.joblib')
    panel=pd.read_parquet(ROOT/'out/direction/panel.parquet')
    case=panel.query("gu=='강남구' and ym=='2025-06'")
    tr=pack['estimator'][1].estimators_[0]; ft=pack['features'];v=pack['estimator'][0].transform(case[ft])
    nodes=tr.decision_path(v).indices; names={'rate_change':'금리 변화','tone_index_feature':'뉴스 논조','jeonse_ratio':'전세가율','tone_coverage':'방향 판정률','policy_net_3m':'정책 방향'}
    im,d=board(550)
    for i,node in enumerate(nodes[:-1]):
        j=i if i<3 else 5-i
        x=25+j*530;y=22 if i<3 else 245
        key=ft[tr.tree_.feature[node]];scale=100 if key=='tone_coverage' else 1
        unit={'rate_change':'%p','jeonse_ratio':'%','tone_coverage':'%'}.get(key,'')
        sign='≤' if tr.tree_.children_left[node]==nodes[i+1] else '>'
        card(d,x,y,470,157,PALE if i%2==0 else PAPER)
        txt(d,x+17,y+22,f'{i+1}   {names[key]}',32,TEAL)
        txt(d,x+17,y+87,f'{v[0,tr.tree_.feature[node]]*scale:.3f}  {sign}  {tr.tree_.threshold[node]*scale:.3f} {unit}',29)
        if i<2:arrow(d,x+474,y+79,x+525,y+79)
        elif i==2:arrow(d,x+240,y+162,x+240,y+216)
        elif i in (3,4):arrow(d,x-4,y+79,x-54,y+79)
    leaf=nodes[-1];score=tr.predict_proba(v)[0,1];weight=tr.tree_.weighted_n_node_samples[leaf]
    card(d,26,433,1524,88,WARM);txt(d,51,458,f'첫 나무의 잎   ·   복원추출 가중치 기준 상승 {round(weight*score)}/{int(weight)}건   →   상승 점수 {100*score:.1f}%',32,ORANGE)
    im.save(OUT/'classifier_path.png')
if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    pipeline();documents();timeline();tree()
