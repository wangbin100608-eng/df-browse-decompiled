"""确定性样本提取：从用户标注的定位图按格子切样本（不依赖子智能体）。
布局：safe=2行3列, pocket=1行5列, rpocket=1行6列, bag按标注推算, top=装备区
标注来源：物资清单_含位置.xlsx 的"位置详细描述"
"""
import json, os, re
from PIL import Image
import openpyxl

BASE='/root/工作区/物资分析_完整资料'
QTY=BASE+'/03_定位图片/数量图qty'
CROPS=BASE+'/03_定位图片/分区图crops'
OUT='/root/盘点/model_output'
SDIR=OUT+'/user_samples'; os.makedirs(SDIR,exist_ok=True)
classes=json.load(open(OUT+'/classes_user.json',encoding='utf-8'))
name2id={c['name']:c['class_id'] for c in classes}
# 用户标注名 -> 标准名
ALIAS={'.338 AP 子弹':'.338AP','.357 左轮':'.357左轮','5.56x45 CINDER 子弹':'5.56x45mm CINDER',
 '5.56x45 M995 子弹':'5.56x45mm M995','CAT 止血带':'CAT止血带','DICH 训练头盔（三角洲）':'DICH训练头盔',
 'GA 野战背包（全球力量）':'GA野战背包','M1 肌肉注射剂（绿）':'M1肌肉注射剂','MHS 战术头盔（哈夫克）':'MHS战术头盔',
 'Mini-14 步枪（5.56x45，蓝）':'Mini-14','医用物品':'医用物品','强效注射剂':'强效注射器',
 '战斗兴奋剂（红）':'战斗兴奋剂','战术快拆背包（哈夫克）':'战术快拆背包','武士防弹背心（阿萨拉）':'武士防弹背心',
 '沙漠之鹰（.50 AE）':'沙漠之鹰','瓶装抗菌药':'瓶装抗菌药','突击手防弹背心（哈夫克）':'突击手防弹背心','身份牌':'身份牌'}

# 格子布局（行,列,总行,总列）— 根据图像尺寸与用户位置描述
LAYOUT={
 'v1_safe':(2,3),'v2_safe':(2,3),
 'v1_pocket':(1,5),'v2_pocket':(1,5),
 'v1_rpocket':(1,6),'v2_rpocket':(1,6),
 'v1_bag':(1,3),'v2_bag':(1,4),
}
def find_img(fn):
    for d in [QTY,CROPS]:
        p=d+'/'+fn
        if os.path.exists(p): return p
        # 尝试带帧前缀
        for f in os.listdir(d):
            if f.endswith(fn) or fn.replace('.png','') in f: return d+'/'+f
    return None

ws=openpyxl.load_workbook(BASE+'/02_表格文件/物资清单_含位置.xlsx',data_only=True).worksheets[0]
samples=[]
for row in ws.iter_rows(min_row=2,values_only=True):
    if not row[3]: continue
    vid='v1' if '111428' in str(row[1]) else 'v2'
    rawname=row[3]; std=ALIAS.get(rawname,rawname)
    srcimgs=str(row[6] or ''); pos=str(row[7] or '')
    # 解析来源图片名（取第一个 qty 图）
    m=re.findall(r'(v[12]_[a-z]+\.png)',srcimgs)
    if not m: continue
    imgfn=m[0]; path=find_img(imgfn)
    if not path: continue
    im=Image.open(path).convert('RGB'); W,H=im.size
    layout=LAYOUT.get(imgfn.replace('.png',''))
    if not layout: continue
    nr,nc=layout
    # 解析所有"第X行第Y格"
    cells=re.findall(r'第([123])行第([123456])格',pos)
    if not cells: continue
    for (r,c) in cells:
        r=int(r)-1;c=int(c)-1
        if r>=nr or c>=nc: continue
        # 格子像素范围（留边距去掉文字/角标区）
        cw=W/nc; ch=H/nr
        x0=int(c*cw+cw*0.1); y0=int(r*ch+ch*0.15)
        x1=int((c+1)*cw-cw*0.05); y1=int((r+1)*ch-ch*0.1)
        if x1<=x0 or y1<=y0: continue
        crop=im.crop((x0,y0,x1,y1))
        cid=name2id.get(std)
        if cid is None: continue
        fn='%02d_%s_%s_r%dc%d.png'%(cid,imgfn.replace('.png',''),vid,r+1,c+1)
        crop.save(SDIR+'/'+fn)
        samples.append({'image':fn,'name':std,'class_id':cid,'source_image':imgfn,
                        'row':r+1,'col':c+1,'video':vid,'reviewed':False,
                        'gt_name':rawname,'pos_desc':pos[:100]})
with open(OUT+'/user_annotated_samples.jsonl','w',encoding='utf-8') as f:
    for s in samples: f.write(json.dumps(s,ensure_ascii=False)+'\n')
from collections import Counter
print('提取样本',len(samples),'覆盖',len(set(s['name'] for s in samples)),'类')
for n,c in Counter(s['name'] for s in samples).most_common(): print(' %2d %s'%(c,n))
# 校验拼图
if samples:
    from PIL import ImageDraw
    thumbs=[]
    for i,s in enumerate(samples):
        im=Image.open(SDIR+'/'+s['image']); im.thumbnail((120,120))
        c=Image.new('RGB',(120,120),(20,20,20));c.paste(im,((120-im.width)//2,(120-im.height)//2))
        d=ImageDraw.Draw(c);d.rectangle([0,0,26,18],fill=(255,0,0));d.text((3,2),str(i),fill=(255,255,255))
        thumbs.append(c)
    cols=8;rows=(len(thumbs)+cols-1)//cols
    sheet=Image.new('RGB',(120*cols,120*rows),(0,0,0))
    for i,c in enumerate(thumbs):sheet.paste(c,((i%cols)*120,(i//cols)*120))
    sheet.save(OUT+'/sample_check.png');print('校验图',sheet.size)
PY