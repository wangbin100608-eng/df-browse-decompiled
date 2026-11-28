"""用修改后的 v2 模型重新输出识别清单（与 v1 相同帧，公平对比）。"""
import os, json, cv2
from ultralytics import YOLO
OUT='/root/盘点/model_output'
VID='/root/工作区/物资分析_完整资料/01_原始视频'
classes=[c['name'] for c in json.load(open(OUT+'/classes_user.json',encoding='utf-8'))]
model=YOLO(OUT+'/train_v2/v2/weights/best.pt')
videos={'v1':VID+'/视频一_111428.mp4','v2':VID+'/视频二_104159.mp4'}
times=[0.0,1.25,2.25,2.75,3.0,5.75,7.25,7.75,8.75]
report={}
for tag,path in videos.items():
    cap=cv2.VideoCapture(path); dets=[]
    for t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000); ok,frame=cap.read()
        if not ok: continue
        res=model.predict(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB),imgsz=320,conf=0.25,verbose=False)[0]
        items=[{'class':classes[int(b.cls)] if int(b.cls)<len(classes) else str(b.cls),
                'conf':round(float(b.conf),3)} for b in res.boxes]
        dets.append({'t':t,'items':items})
    cap.release()
    agg={}
    for d in dets:
        for it in d['items']:
            n=it['class']
            if n not in agg or it['conf']>agg[n]['conf']: agg[n]={'conf':it['conf'],'first_t':d['t']}
    report[tag]={'frames':dets,'aggregated':agg}
json.dump(report,open(OUT+'/yolo_v2_output.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('=== v2 模型自己的输出（19类，conf≥0.25）===')
for tag,r in report.items():
    print('\n视频',tag,'识别',len(r['aggregated']),'类:')
    for n,v in sorted(r['aggregated'].items(),key=lambda x:-x[1]['conf']):
        print('  %-18s conf=%.2f'%(n,v['conf']))
