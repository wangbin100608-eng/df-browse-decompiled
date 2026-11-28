"""补充提取：从装备定位图/分区图里目视框出装备类样本（主提取器漏掉的类）。"""
import json, os
from PIL import Image, ImageDraw
BASE='/root/工作区/物资分析_完整资料/03_定位图片'
OUT='/root/盘点/model_output'; SDIR=OUT+'/user_samples'; os.makedirs(SDIR,exist_ok=True)
classes=json.load(open(OUT+'/classes_user.json',encoding='utf-8'))
name2id={c['name']:c['class_id'] for c in classes}
# (图相对路径, 标准类名, bbox, video) — 基于目视网格框选
EXTRA=[
 ('装备定位loc/v2_L_gear.png','MHS战术头盔',(300,60,700,480),'v2'),
 ('装备定位loc/v1_L_gear.png','Mini-14',(0,0,1000,640),'v1'),  # 主武器大格（左半）
 ('装备定位loc/v1_L_gear.png','.357左轮',(1000,0,1500,640),'v1'), # 副武器（右半）
 ('装备定位loc/v2_L_gear.png','突击手防弹背心',(970,0,1930,560),'v2'), # 右侧护甲格(空但标注说有)
 ('装备定位loc/v1_R_armor.png','突击手防弹背心',(0,0,2060,920),'v1'), # 敌方护甲
 ('装备定位loc/v2_R_armor.png','武士防弹背心',(0,0,2060,920),'v2'), # 敌方护甲
 ('数量图qty/v2_bag.png','GA野战背包',(40,30,470,560),'v2'),
 ('数量图qty/v2_bag.png','DICH训练头盔',(1450,30,1900,560),'v2'),
 ('数量图qty/v1_bag.png','战术快拆背包',(40,30,470,700),'v1'),
 ('数量图qty/v1_bag.png','沙漠之鹰',(500,30,950,700),'v1'),
]
S=[json.loads(l) for l in open(OUT+'/user_annotated_samples.jsonl',encoding='utf-8')]
existing={(s['name'],s['video']) for s in S}
thumbs=[]
for rel,nm,bbox,vid in EXTRA:
    path=BASE+'/'+rel
    if not os.path.exists(path): print('skip',rel); continue
    im=Image.open(path).convert('RGB')
    crop=im.crop(bbox)
    cid=name2id.get(nm)
    if cid is None: print('no class',nm); continue
    fn='%02d_extra_%s_%s.png'%(cid,rel.split('/')[-1].replace('.png',''),vid)
    crop.save(SDIR+'/'+fn)
    S.append({'image':fn,'name':nm,'class_id':cid,'source_image':rel,
              'row':0,'col':0,'video':vid,'reviewed':True,'origin':'目视框选装备图',
              'bbox_in_source':list(bbox)})
    c=crop.copy();c.thumbnail((120,120));
    t=Image.new('RGB',(120,120),(20,20,20));t.paste(c,((120-c.width)//2,(120-c.height)//2))
    thumbs.append((nm,t))
with open(OUT+'/user_annotated_samples.jsonl','w',encoding='utf-8') as f:
    for s in S: f.write(json.dumps(s,ensure_ascii=False)+'\n')
from collections import Counter
appr=[s for s in S if s['reviewed']]
print('补充后样本',len(S),'通过',len(appr),'覆盖',len(set(s['name'] for s in appr)),'类')
for n,c in Counter(s['name'] for s in appr).most_common(): print(' %2d %s'%(c,n))
if thumbs:
    sheet=Image.new('RGB',(120*5,150*((len(thumbs)+4)//5)),(0,0,0));d=ImageDraw.Draw(sheet)
    for i,(nm,t) in enumerate(thumbs):
        x=(i%5)*120;y=(i//5)*150
        sheet.paste(t,(x,y));d.text((x,y+120),nm[:10],fill=(255,255,0))
    sheet.save(OUT+'/extra_check.png')
