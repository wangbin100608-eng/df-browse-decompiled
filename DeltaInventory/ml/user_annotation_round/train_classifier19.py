"""基于用户标注样本训练 19 类分类器（给定格子裁剪 -> 物品名）。
这些高质量裁剪样本的正确用途是分类，不是整图检测。"""
import os, json, random, shutil, time
import numpy as np
from PIL import Image
import torch, torch.nn as nn, torch.optim as optim
from torchvision import models, transforms
from torch.utils.data import Dataset, DataLoader

OUT='/root/盘点/model_output'
classes=json.load(open(OUT+'/classes_user.json',encoding='utf-8'))
name2id={c['name']:c['class_id'] for c in classes}
S=[json.loads(l) for l in open(OUT+'/user_annotated_samples.jsonl',encoding='utf-8') if json.loads(l).get('reviewed')]
# 修正类名对齐
fix={'Mini-14射手步枪':'Mini-14','MHS 战术头盔':'MHS战术头盔'}
for s in S: s['name']=fix.get(s['name'],s['name'])

class DS(Dataset):
    def __init__(self,lst):
        self.lst=lst
        self.tf=transforms.Compose([transforms.Resize((96,96)),transforms.ToTensor(),
            transforms.Normalize([0.485,0.456,0.406],[0.229,0.224,0.225])])
    def __len__(self):return len(self.lst)
    def __getitem__(self,i):
        s=self.lst[i]
        p=s['image'] if s['image'].startswith('/') else OUT+'/'+s['image']
        im=Image.open(p).convert('RGB')
        return self.tf(im),name2id[s['name']]

# 分层划分
random.seed(42)
byc={}
for s in S: byc.setdefault(s['name'],[]).append(s)
tr=[];va=[];te=[]
for c,l in byc.items():
    random.shuffle(l)
    if len(l)>=4: te+=[l[0]];va+=[l[1]];tr+=l[2:]
    elif len(l)==3: te+=[l[0]];va+=[l[1]];tr+=[l[2]]
    elif len(l)==2: te+=[l[0]];tr+=[l[1]]
    else: tr+=l
print('划分 train',len(tr),'val',len(va),'test',len(te))
tl=DataLoader(DS(tr),batch_size=16,shuffle=True)
vl=DataLoader(DS(va),batch_size=16)
tel=DataLoader(DS(te),batch_size=16)

net=models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
net.fc=nn.Linear(net.fc.in_features,len(classes))
crit=nn.CrossEntropyLoss();opt=optim.Adam(net.parameters(),lr=1e-4)
for ep in range(25):
    net.train();loss=0
    for x,y in tl:
        opt.zero_grad();l=crit(net(x),y);l.backward();opt.step();loss+=l.item()*len(x)
    net.eval();correct=0
    with torch.no_grad():
        for x,y in vl: correct+=(net(x).argmax(1)==y).sum().item()
    print('epoch',ep+1,'loss %.3f'%(loss/len(tr)),'val_acc %.3f'%(correct/max(1,len(va))))
# 评估 test
net.eval();yt=[];yp=[]
with torch.no_grad():
    for x,y in tel: yp.extend(net(x).argmax(1).numpy().tolist());yt.extend(y.numpy().tolist())
acc=sum(a==b for a,b in zip(yt,yp))/max(1,len(yt))
print('TEST acc %.3f (%d/%d)'%(acc,sum(a==b for a,b in zip(yt,yp)),len(yt)))
# 各类别
for i,c in enumerate(classes):
    idx=[j for j,t in enumerate(yt) if t==c['class_id']]
    if idx: print('  %-18s %d/%d'%(c['name'],sum(yp[j]==c['class_id'] for j in idx),len(idx)))
torch.save(net.state_dict(),OUT+'/classifier19_best.pt')
json.dump({'classes':[c['name'] for c in classes],'train':len(tr),'val':len(va),'test':len(te),
           'acc':acc,'correct':sum(a==b for a,b in zip(yt,yp))},open(OUT+'/classifier19_eval.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
