"""用19类分类器对用户标注的每个格子裁剪做识别（给定ROI），与用户标注比较。"""
import os,json,torch
from PIL import Image
from torchvision import transforms,models
OUT='/root/盘点/model_output'
classes=json.load(open(OUT+'/classes_user.json',encoding='utf-8'))
names=[c['name'] for c in classes]
net=models.resnet18(weights=None);net.fc=torch.nn.Linear(net.fc.in_features,len(classes))
net.load_state_dict(torch.load(OUT+'/classifier19_best.pt',map_location='cpu'));net.eval()
tf=transforms.Compose([transforms.Resize((96,96)),transforms.ToTensor(),
    transforms.Normalize([0.485,0.456,0.406],[0.229,0.224,0.225])])
S=[json.loads(l) for l in open(OUT+'/user_annotated_samples.jsonl',encoding='utf-8') if json.loads(l).get('reviewed')]
fix={'Mini-14射手步枪':'Mini-14','MHS 战术头盔':'MHS战术头盔'}
res=[]
for s in S:
    p=s['image'] if s['image'].startswith('/') else OUT+'/'+s['image']
    im=Image.open(p).convert('RGB')
    with torch.no_grad(): out=net(tf(im)[None])[0]
    probs=out.softmax(0);pred=int(out.argmax());conf=float(probs[pred])
    gt=fix.get(s['name'],s['name'])
    res.append({'image':s['image'],'gt':gt,'pred':names[pred],'conf':round(conf,3),'ok':names[pred]==gt})
hit=sum(r['ok'] for r in res)
print('=== 19类分类器对42个用户裁剪的识别（给定ROI）===')
print('准确率 %d/%d = %.1f%%'%(hit,len(res),hit/len(res)*100))
print('\n识别错误:')
for r in res:
    if not r['ok']: print('  %-32s gt=%-16s pred=%-16s conf=%.2f'%(r['image'][:30],r['gt'],r['pred'],r['conf']))
print('\n低置信度(<0.5)样本:',sum(1 for r in res if r['conf']<0.5))
json.dump(res,open(OUT+'/classifier19_on_user_samples.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
