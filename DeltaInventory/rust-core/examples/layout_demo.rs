use di_core::{optimize_spaces, SpaceItem, SpaceSpec, WeaponSlots};
use std::fs;
fn main(){
  let v=std::env::args().nth(1).unwrap_or("v1".into());
  let raw=fs::read_to_string(format!("/root/工作区/df-browse-decompiled/DeltaInventory/app/src/main/assets/layout_items_{}.json",v)).unwrap();
  let j:serde_json::Value=serde_json::from_str(&raw).unwrap();
  let items:Vec<SpaceItem>=j["items"].as_array().unwrap().iter().map(|x|SpaceItem{
    id:x["id"].as_str().unwrap().into(),name:x["name"].as_str().unwrap().into(),
    width:x["w"].as_u64().unwrap() as u32,height:x["h"].as_u64().unwrap() as u32,
    value_cents:x["value"].as_i64().unwrap(),quantity:x["quantity"].as_u64().unwrap() as u32,
    category:x["cat"].as_str().unwrap().into(),sub_class:x["sub"].as_str().unwrap_or("").into(),
    rotatable:true}).collect();
  let specs=vec![
    SpaceSpec{name:"背包".into(),cols:5,rows:if v=="v2"{4}else{3},allowed_categories:vec!["props".into(),"protect".into(),"ammo".into()]},
    SpaceSpec{name:"胸挂".into(),cols:3,rows:2,allowed_categories:vec!["props".into(),"protect".into(),"ammo".into()]},
    SpaceSpec{name:"口袋".into(),cols:5,rows:1,allowed_categories:vec!["props".into(),"ammo".into()]},
    SpaceSpec{name:"安全箱".into(),cols:3,rows:2,allowed_categories:vec!["props".into(),"protect".into(),"ammo".into()]},
  ];
  let r=optimize_spaces(&specs,&WeaponSlots{primary:2,pistol:1},&items);
  println!("=== {} 7空间优化 ===",v);
  println!("武器槽: {:?}",r.weapon_slots);
  for s in &r.spaces{println!("{} {}x{} {}: {}件 价值{} 空{}格",s.name,s.cols,s.rows,s.result.algorithm,s.result.placed.len(),s.result.total_value_cents/100,s.result.free_cells);
    for p in &s.result.placed{println!("  ({},{}) {} {}x{} {}",p.x,p.y,p.id,p.w,p.h,p.value_cents/100);}}
  println!("总价值 {} 上界 {} 差距 {} 未放入 {:?} 耗时{}ms",r.total_value_cents/100,r.upper_bound_cents/100,r.gap_cents/100,r.unplaced,r.elapsed_ms);
}
