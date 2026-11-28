"""让模型自己输出：YOLOv8n 检测器在两视频的代表帧上推理，导出识别清单（不参考标注）。"""
import os, json, cv2
from collections import defaultdict
from ultralytics import YOLO

ROOT='/root/工作区/df-browse-decompiled'
VID='/root/工作区/物资分析_完整资料/01_原始视频'
OUT='/root/盘点/model_output'
os.makedirs(OUT,exist_ok=True)
classes=[c['name'] for c in json.load(open(ROOT+'/DeltaInventory/ml/dataset/classes.json',encoding='utf-8'))]
model=YOLO(ROOT+'/DeltaInventory/ml/experiments/detector_yolov8n/yolov8n/weights/best.pt')

videos={'v1':VID+'/视频一_111428.mp4','v2':VID+'/视频二_104159.mp4'}
times=[0.0,1.25,2.25,2.75,3.0,5.75,7.25,7.75,8.75]
report={}
for tag,path in videos.items():
    cap=cv2.VideoCapture(path)
    detections=[]
    for t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000)
        ok,frame=cap.read()
        if not ok: continue
        rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
        res=model.predict(rgb,imgsz=640,conf=0.25,verbose=False)[0]
        items=[]
        for box in res.boxes:
            cls=int(box.cls); conf=float(box.conf)
            items.append({'class':classes[cls] if cls<len(classes) else str(cls),
                          'cls_id':cls,'conf':round(conf,3),
                          'bbox':[round(v,1) for v in box.xywh[0].tolist()]})
        detections.append({'t':t,'items':items})
    cap.release()
    # 聚合：同类取最高置信度，去重
    agg={}
    for d in detections:
        for it in d['items']:
            n=it['class']
            if n not in agg or it['conf']>agg[n]['conf']:
                agg[n]={'conf':it['conf'],'first_t':d['t']}
    report[tag]={'frames':detections,'aggregated':agg}

json.dump(report,open(OUT+'/yolo_raw_output.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('=== 模型自己的输出（YOLOv8n，conf≥0.25，未参考标注）===')
for tag,r in report.items():
    print('\n视频',tag,'识别到',len(r['aggregated']),'类:')
    for n,v in sorted(r['aggregated'].items(),key=lambda x:-x[1]['conf']):
        print('  %-22s conf=%.2f @t=%.2f'%(n,v['conf'],v['first_t']))
