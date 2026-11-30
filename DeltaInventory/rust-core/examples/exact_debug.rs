use di_core::{exact_search, PackItem};
fn main(){
 let items=vec![
  PackItem{id:"a".into(),width:1,height:1,value_cents:100,quantity:1,rotatable:true},
  PackItem{id:"b".into(),width:2,height:1,value_cents:300,quantity:1,rotatable:true},
  PackItem{id:"c".into(),width:1,height:2,value_cents:250,quantity:1,rotatable:true},
  PackItem{id:"d".into(),width:3,height:2,value_cents:900,quantity:1,rotatable:true},
 ];
 let r=exact_search(3,2,&items);
 println!("algo={} value={} placed={:?}",r.algorithm,r.total_value_cents,r.placed.iter().map(|p|&p.id).collect::<Vec<_>>());
}
