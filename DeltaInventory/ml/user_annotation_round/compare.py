"""比较模型输出 vs 用户标注 ground truth，逐条对错分析。"""
import json, re
from collections import defaultdict

GT=[  # 用户标注 30 条（去重后按视频+名称+归属）
 ('v1','我方','5.56x45 CINDER 子弹'),('v1','我方','5.56x45 M995 子弹'),('v1','我方','.338 AP 子弹'),
 ('v1','我方','强效注射剂'),('v1','我方','战斗兴奋剂（红）'),('v1','我方','M1 肌肉注射剂（绿）'),
 ('v1','我方','Mini-14 步枪'),('v1','我方','.357 左轮'),('v1','我方','沙漠之鹰'),
 ('v1','我方','战术快拆背包'),('v1','我方','突击手防弹背心'),('v1','我方','医用物品'),
 ('v1','敌方','突击手防弹背心'),('v1','敌方','瓶装抗菌药'),('v1','敌方','身份牌'),
 ('v2','我方','5.56x45 CINDER 子弹'),('v2','我方','5.56x45 M995 子弹'),('v2','我方','.338 AP 子弹'),
 ('v2','我方','强效注射剂'),('v2','我方','战斗兴奋剂（红）'),('v2','我方','M1 肌肉注射剂（绿）'),
 ('v2','我方','Mini-14 步枪'),('v2','我方','MHS 战术头盔'),('v2','我方','DICH 训练头盔'),
 ('v2','我方','GA 野战背包'),('v2','我方','CAT 止血带'),
 ('v2','敌方','武士防弹背心'),('v2','敌方','强效注射剂'),('v2','敌方','CAT 止血带'),('v2','敌方','身份牌'),
]
# 归一化：统一名称别名
def canon(s):
    s=s.replace(' ','').replace('（','').replace('）','').replace('(','') .replace(')','')
    m={'5.56x45CINDER子弹':'5.56x45mmCINDER','5.56x45mmCINDER':'5.56x45mmCINDER','5.56x45M995子弹':'5.56x45mmM995','5.56x45mmM995':'5.56x45mmM995','.338AP子弹':'.338AP',
       '强效注射剂':'强效注射器','Mini-14步枪（5.56x45，蓝）':'Mini-14','Mini-14步枪':'Mini-14',
       '.357左轮':'.357左轮','沙漠之鹰（.50AE）':'沙漠之鹰','战术快拆背包（哈夫克）':'战术快拆背包',
       '突击手防弹背心（哈夫克）':'突击手防弹背心','战斗兴奋剂（红）':'战斗兴奋剂',
       'M1肌肉注射剂（绿）':'M1肌肉注射剂','MHS战术头盔（哈夫克）':'MHS战术头盔',
       'DICH训练头盔（三角洲）':'DICH训练头盔','GA野战背包（全球力量）':'GA野战背包',
       '武士防弹背心（阿萨拉）':'武士防弹背心'}
    return m.get(s,s)
gt_canon={(v,canon(n)) for v,_,n in GT}
out=json.load(open('/root/盘点/model_output/yolo_raw_output.json',encoding='utf-8'))
# 模型只区分我方/敌方区域不区分，模型输出按类聚合（不区分归属）
model_classes=defaultdict(dict)
for tag,r in out.items():
    for n,v in r['aggregated'].items():
        model_classes[canon(n)][tag]=v['conf']

print('=== 比较：模型输出 vs 用户标注 ===')
detail=[]
for v,own,n in GT:
    c=canon(n)
    conf=model_classes.get(c,{}).get(v)
    hit=conf is not None
    detail.append({'video':v,'owner':own,'gt_name':n,'canon':c,
                   'detected':hit,'conf':round(conf,2) if conf else None})
    print('  %s %-4s %-22s -> %s%s'%(v,own,n[:20],'✅' if hit else '❌',
          (' conf=%.2f'%conf) if conf else ''))
# 模型误报（检出但不在GT）
gt_all={c for _,c in gt_canon}
fp=[(c,tags) for c,tags in model_classes.items() if c not in gt_all]
print('\n=== 模型误报（GT中无此类）===')
for c,tags in fp: print('  ',c,tags)
tp=sum(1 for d in detail if d['detected'])
print('\n=== 汇总 ===')
print('GT 30 条，检出',tp,'，漏检',30-tp)
print('检出率 %.1f%%'%(tp/30*100))
json.dump(detail,open('/root/盘点/model_output/comparison.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
