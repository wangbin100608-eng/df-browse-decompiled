"""基于用户标注样本重建类别定义（19类，以物资清单_含位置.xlsx 为准）。
- 类名与 item-database 关联，拿到 item_id
- 输出到 classes_user.json
"""
import json, openpyxl, os
ROOT='/root/工作区/df-browse-decompiled'
XLS='/root/工作区/物资分析_完整资料/02_表格文件/物资清单_含位置.xlsx'
DB=ROOT+'/DeltaInventory/app/src/main/assets/item-database.json'
ws=openpyxl.load_workbook(XLS,data_only=True).worksheets[0]
names=[]
for r in ws.iter_rows(min_row=2,values_only=True):
    if r[3] and r[3] not in names: names.append(r[3])
items=json.load(open(DB,encoding='utf-8'))['items']
def norm(s): return s.replace(' ','').replace('（','(').replace('）',')').lower()
dbmap={}
for i in items:
    dbmap[norm(i['name'])]=i
    dbmap[norm(i['shortName'])]=i
# 类别标准名 -> 识别用短名 + 数据库匹配
ALIAS={
 '.338 AP 子弹':('.338AP','.338AP'),
 '.357 左轮':('.357左轮','.357左轮'),
 '5.56x45 CINDER 子弹':('5.56x45mm CINDER','5.56x45mm CINDER'),
 '5.56x45 M995 子弹':('5.56x45mm M995','5.56x45mm M995'),
 'CAT 止血带':('CAT止血带','CAT止血带'),
 'DICH 训练头盔（三角洲）':('DICH训练头盔','DICH训练头盔'),
 'GA 野战背包（全球力量）':('GA野战背包','GA野战背包'),
 'M1 肌肉注射剂（绿）':('M1肌肉注射剂','M1肌肉注射剂'),
 'MHS 战术头盔（哈夫克）':('MHS战术头盔','MHS战术头盔'),
 'Mini-14 步枪（5.56x45，蓝）':('Mini-14','Mini-14'),
 '医用物品':('医用物品','医用物品'),
 '强效注射剂':('强效注射器','强效注射器'),
 '战斗兴奋剂（红）':('战斗兴奋剂','战斗兴奋剂'),
 '战术快拆背包（哈夫克）':('战术快拆背包','战术快拆背包'),
 '武士防弹背心（阿萨拉）':('武士防弹背心','武士防弹背心'),
 '沙漠之鹰（.50 AE）':('沙漠之鹰','沙漠之鹰'),
 '瓶装抗菌药':('瓶装抗菌药','瓶装抗菌药'),
 '突击手防弹背心（哈夫克）':('突击手防弹背心','突击手防弹背心'),
 '身份牌':('身份牌','身份牌'),
}
classes=[]
for n in names:
    det,dbq=ALIAS.get(n,(n,n))
    it=dbmap.get(norm(dbq)) or dbmap.get(norm(det))
    classes.append({'class_id':len(classes),'source_name':n,'name':det,
                    'item_id':it['itemId'] if it else '',
                    'category':it['category'] if it else 'unknown'})
out='/root/盘点/model_output/classes_user.json'
json.dump(classes,open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('重建类别',len(classes),'类 ->',out)
for c in classes: print(' %2d %-18s item_id=%s cat=%s'%(c['class_id'],c['name'],c['item_id'] or 'NONE',c['category']))
