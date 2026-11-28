"""基于用户标注样本训练新版检测器（19类）。
- 数据：user_annotated_samples.jsonl + user_samples/
- 迁移学习：YOLOv8n COCO 预训练
- 输出：det-yolov8n-v2 模型 + 完整评估
"""
import os, json, shutil, time, sys
sys.path.insert(0,'/root/工作区/df-browse-decompiled/DeltaInventory/ml/scripts')
from common import Logger, dataset_version
from ultralytics import YOLO

ROOT='/root/工作区/df-browse-decompiled'
OUT='/root/盘点/model_output'
EXP=OUT+'/train_v2'; os.makedirs(EXP,exist_ok=True)
log=Logger(EXP+'/train.log')
classes=json.load(open(OUT+'/classes_user.json',encoding='utf-8'))
samples=[json.loads(l) for l in open(OUT+'/user_annotated_samples.jsonl',encoding='utf-8')]
samples=[s for s in samples if s.get('reviewed') and s.get('name')]
log.log(f'=== 基于用户标注训练 v2 | {len(samples)} 样本 | {len(classes)} 类 ===')

# 分层划分：每类尽量 train/val/test 都有（小样本，按视频划分会导致类覆盖不全）
import random
random.seed(42)
from collections import defaultdict, Counter
byc=defaultdict(list)
for s in samples: byc[s['name']].append(s)
train=[];val=[];test=[]
for c,lst in byc.items():
    random.shuffle(lst)
    if len(lst)>=4:
        n_te=max(1,len(lst)//4); n_va=1
        test+=lst[:n_te]; val+=lst[n_te:n_te+n_va]; train+=lst[n_te+n_va:]
    elif len(lst)==3:
        test+=[lst[0]]; val+=[lst[1]]; train+=[lst[2]]
    elif len(lst)==2:
        test+=[lst[0]]; train+=[lst[1]]
    else:
        train+=lst  # 仅1样本的类只能进train（测试无法覆盖，如实记录）
log.log(f'划分 train={len(train)} val={len(val)} test={len(test)} (仅1样本的类无法进test)')

# 准备 yolo 数据集目录（用用户裁剪的样本图，每样本一张小图）
ds=EXP+'/dataset'
for sp in ['train','val','test']:
    os.makedirs(ds+'/images/'+sp,exist_ok=True)
    os.makedirs(ds+'/labels/'+sp,exist_ok=True)
# 样本图本身就是物品裁剪（近似正方形），整图作为一个目标 bbox=[0.5,0.5,0.95,0.95]
name2id={c['name']:c['class_id'] for c in classes}
for sp,lst in [('train',train),('val',val),('test',test)]:
    for i,s in enumerate(lst):
        src=s['image'] if s['image'].startswith('/') else OUT+'/'+s['image']
        if not os.path.exists(src): continue
        dst=ds+'/images/%s/%03d_%s.png'%(sp,i,s.get('name','x')[:8])
        shutil.copy(src,dst)
        cid=name2id.get(s['name'])
        if cid is None: continue
        open(ds+'/labels/%s/%03d_%s.txt'%(sp,i,s.get('name','x')[:8]),'w').write(f'{cid} 0.5 0.5 0.95 0.95\n')
names=[c['name'] for c in classes]
cfg='path: %s\ntrain: images/train\nval: images/val\ntest: images/test\nnc: %d\nnames: %s\n'%(ds,len(names),json.dumps(names,ensure_ascii=False))
open(ds+'/dataset.yaml','w',encoding='utf-8').write(cfg)
log.log('训练样本各类: '+str(dict(Counter(s['name'] for s in train))))

# 迁移学习训练（小样本：更多epoch + 早停）
model=YOLO('/root/工作区/df-browse-decompiled/yolov8n.pt')
t0=time.time()
model.train(data=ds+'/dataset.yaml',epochs=60,imgsz=320,batch=8,name='v2',project=EXP,
            exist_ok=True,patience=20,save=True,verbose=False)
log.log(f'训练完成 {time.time()-t0:.1f}s')

# 评估
best=EXP+'/v2/weights/best.pt'; model=YOLO(best)
m=model.val(data=ds+'/dataset.yaml',split='test',imgsz=320,verbose=False)
box=m.box
res={'model_version':'det-yolov8n-v2-user','classes':names,
     'train':len(train),'val':len(val),'test':len(test),
     'precision':float(box.mp),'recall':float(box.mr),
     'mAP50':float(box.map50),'mAP50_95':float(box.map),
     'per_class':{names[i]:{'ap50':float(box.ap50[i]) if i<len(box.ap50) else 0.0,'ap50_95':float(box.ap[i]) if i<len(box.ap) else 0.0} for i in range(len(names))}}
json.dump(res,open(EXP+'/evaluation.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
log.log(f'TEST P={res["precision"]:.3f} R={res["recall"]:.3f} mAP50={res["mAP50"]:.3f} mAP50-95={res["mAP50_95"]:.3f}')
log.close()
print(json.dumps({k:res[k] for k in ['precision','recall','mAP50','mAP50_95','train','val','test']},ensure_ascii=False))
