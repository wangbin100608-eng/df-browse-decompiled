//! 二维矩形装箱优化：MaxRects / Bottom-Left / 小规模精确搜索基准

use serde::{Deserialize, Serialize};
use std::collections::HashMap;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct Rect {
    pub x: u32,
    pub y: u32,
    pub w: u32,
    pub h: u32,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PackItem {
    pub id: String,
    pub width: u32,
    pub height: u32,
    pub value_cents: i64,
    pub quantity: u32,
    /// 是否允许旋转 90°
    pub rotatable: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PlacedItem {
    pub id: String,
    pub x: u32,
    pub y: u32,
    pub w: u32,
    pub h: u32,
    pub rotated: bool,
    pub value_cents: i64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PackResult {
    pub algorithm: String,
    pub grid_width: u32,
    pub grid_height: u32,
    pub placed: Vec<PlacedItem>,
    pub unplaced: Vec<(String, u32)>,
    pub total_value_cents: i64,
    pub occupied_cells: u32,
    pub free_cells: u32,
    pub elapsed_ms: u128,
}

// ---------- MaxRects ----------

#[derive(Clone)]
struct FreeRect { x: u32, y: u32, w: u32, h: u32 }

fn split_free_rect(free: &mut Vec<FreeRect>, used: &Rect) {
    let mut next = Vec::with_capacity(free.len() * 4);
    for f in free.iter() {
        // 相交则切分
        let ix = f.x.max(used.x);
        let iy = f.y.max(used.y);
        let ax = (f.x + f.w).min(used.x + used.w);
        let ay = (f.y + f.h).min(used.y + used.h);
        let intersect = ax > ix && ay > iy;
        if !intersect {
            next.push(f.clone());
            continue;
        }
        // 上
        if used.y > f.y {
            next.push(FreeRect { x: f.x, y: f.y, w: f.w, h: used.y - f.y });
        }
        // 下
        if used.y + used.h < f.y + f.h {
            next.push(FreeRect { x: f.x, y: used.y + used.h, w: f.w, h: f.y + f.h - (used.y + used.h) });
        }
        // 左
        if used.x > f.x {
            next.push(FreeRect { x: f.x, y: f.y, w: used.x - f.x, h: f.h });
        }
        // 右
        if used.x + used.w < f.x + f.w {
            next.push(FreeRect { x: used.x + used.w, y: f.y, w: f.x + f.w - (used.x + used.w), h: f.h });
        }
    }
    // 去除被完全包含的自由矩形
    let mut dedup: Vec<FreeRect> = Vec::new();
    for f in next {
        if !dedup.iter().any(|g| g.x <= f.x && g.y <= f.y && g.x + g.w >= f.x + f.w && g.y + g.h >= f.y + f.h) {
            dedup.push(f);
        }
    }
    *free = dedup;
}

pub fn maxrects(grid_w: u32, grid_h: u32, items: &[PackItem]) -> PackResult {
    let start = std::time::Instant::now();
    let mut free = vec![FreeRect { x: 0, y: 0, w: grid_w, h: grid_h }];
    let mut placed = Vec::new();
    let mut unplaced: HashMap<String, u32> = HashMap::new();

    // 价值密度降序，其次面积降序
    let mut order: Vec<&PackItem> = items.iter().collect();
    order.sort_by(|a, b| {
        let da = a.value_cents.max(1) as f64 / ((a.width * a.height).max(1) as f64);
        let db = b.value_cents.max(1) as f64 / ((b.width * b.height).max(1) as f64);
        db.partial_cmp(&da).unwrap_or(std::cmp::Ordering::Equal)
            .then_with(|| (b.width * b.height).cmp(&(a.width * a.height)))
    });

    for item in order {
        for _ in 0..item.quantity {
            let mut best: Option<(usize, u32, u32, bool)> = None;
            for (idx, f) in free.iter().enumerate() {
                let orientations: &[(u32, u32, bool)] = if item.rotatable && item.width != item.height {
                    &[(item.width, item.height, false), (item.height, item.width, true)]
                } else {
                    &[(item.width, item.height, false)]
                };
                for &(w, h, rot) in orientations {
                    if f.w >= w && f.h >= h {
                        let short_fit = (f.w - w).min(f.h - h);
                        if best.map_or(true, |(_, bs, _, _)| short_fit < bs) {
                            best = Some((idx, short_fit, f.y, rot));
                        }
                    }
                }
            }
            if let Some((idx, _, _, rot)) = best {
                let f = free[idx].clone();
                let (w, h) = if rot { (item.height, item.width) } else { (item.width, item.height) };
                let r = Rect { x: f.x, y: f.y, w, h };
                placed.push(PlacedItem {
                    id: item.id.clone(), x: r.x, y: r.y, w, h, rotated: rot,
                    value_cents: item.value_cents,
                });
                split_free_rect(&mut free, &r);
            } else {
                *unplaced.entry(item.id.clone()).or_insert(0) += 1;
            }
        }
    }
    make_result("maxrects", grid_w, grid_h, placed, unplaced, start)
}

// ---------- Bottom-Left ----------

pub fn bottom_left(grid_w: u32, grid_h: u32, items: &[PackItem]) -> PackResult {
    let start = std::time::Instant::now();
    let mut occupied = vec![vec![false; grid_w as usize]; grid_h as usize];
    let mut placed = Vec::new();
    let mut unplaced: HashMap<String, u32> = HashMap::new();

    let mut order: Vec<&PackItem> = items.iter().collect();
    order.sort_by(|a, b| (b.value_cents).cmp(&a.value_cents)
        .then_with(|| (b.height * b.width).cmp(&(a.height * a.width))));

    for item in order {
        for _ in 0..item.quantity {
            let mut best: Option<(u32, u32, u32, u32, bool)> = None; // y,x,w,h,rot
            let orientations: &[(u32, u32, bool)] = if item.rotatable && item.width != item.height {
                &[(item.width, item.height, false), (item.height, item.width, true)]
            } else { &[(item.width, item.height, false)] };
            for &(w, h, rot) in orientations {
                if w > grid_w || h > grid_h { continue; }
                for y in 0..=(grid_h - h) {
                    for x in 0..=(grid_w - w) {
                        let fits = (0..h).all(|dy| (0..w).all(|dx| !occupied[(y + dy) as usize][(x + dx) as usize]));
                        if fits {
                            if best.map_or(true, |(by, bx, _, _, _)| y < by || (y == by && x < bx)) {
                                best = Some((y, x, w, h, rot));
                            }
                        }
                    }
                }
            }
            if let Some((y, x, w, h, rot)) = best {
                for dy in 0..h { for dx in 0..w { occupied[(y + dy) as usize][(x + dx) as usize] = true; } }
                placed.push(PlacedItem {
                    id: item.id.clone(), x, y, w, h, rotated: rot, value_cents: item.value_cents,
                });
            } else {
                *unplaced.entry(item.id.clone()).or_insert(0) += 1;
            }
        }
    }
    make_result("bottom_left", grid_w, grid_h, placed, unplaced, start)
}

fn make_result(algo: &str, gw: u32, gh: u32, placed: Vec<PlacedItem>,
               unplaced: HashMap<String, u32>, start: std::time::Instant) -> PackResult {
    let total: i64 = placed.iter().map(|p| p.value_cents).sum();
    let occupied: u32 = placed.iter().map(|p| p.w * p.h).sum();
    PackResult {
        algorithm: algo.into(), grid_width: gw, grid_height: gh,
        placed, unplaced: unplaced.into_iter().collect(),
        total_value_cents: total, occupied_cells: occupied,
        free_cells: gw * gh - occupied,
        elapsed_ms: start.elapsed().as_millis(),
    }
}

// ---------- 小规模精确搜索（测试基准，<=8 件） ----------

/// 精确搜索：枚举每个物品的位置与旋转，最大化价值。仅用于测试基准。
pub fn exact_search(grid_w: u32, grid_h: u32, items: &[PackItem]) -> PackResult {
    let start = std::time::Instant::now();
    let flat: Vec<(String, u32, u32, i64, bool)> = items.iter()
        .flat_map(|it| (0..it.quantity).map(move |_| (it.id.clone(), it.width, it.height, it.value_cents, it.rotatable)))
        .collect();
    if flat.len() > 8 {
        // 超出测试基准范围，退回 MaxRects 并标注
        let mut r = maxrects(grid_w, grid_h, items);
        r.algorithm = "exact_search_fallback(maxrects)".into();
        return r;
    }
    let mut best_value = 0i64;
    let mut best: Vec<PlacedItem> = Vec::new();
    let mut occupied = vec![vec![false; grid_w as usize]; grid_h as usize];

    fn dfs(idx: usize, flat: &Vec<(String, u32, u32, i64, bool)>, gw: u32, gh: u32,
           occ: &mut Vec<Vec<bool>>, cur: &mut Vec<PlacedItem>, best: &mut Vec<PlacedItem>, best_val: &mut i64) {
        if idx == flat.len() {
            let v: i64 = cur.iter().map(|p| p.value_cents).sum();
            if v > *best_val { *best_val = v; *best = cur.clone(); }
            return;
        }
        let (id, w, h, val, rot) = &flat[idx];
        // 不放
        dfs(idx + 1, flat, gw, gh, occ, cur, best, best_val);
        // 放（含旋转）
        let orientations: &[(u32, u32, bool)] = if *rot && w != h { &[(*w, *h, false), (*h, *w, true)] } else { &[(*w, *h, false)] };
        for &(rw, rh, r) in orientations {
            if rw > gw || rh > gh { continue; }
            for y in 0..=(gh - rh) {
                for x in 0..=(gw - rw) {
                    let fits = (0..rh).all(|dy| (0..rw).all(|dx| !occ[(y+dy) as usize][(x+dx) as usize]));
                    if fits {
                        for dy in 0..rh { for dx in 0..rw { occ[(y+dy) as usize][(x+dx) as usize] = true; } }
                        cur.push(PlacedItem { id: id.clone(), x, y, w: rw, h: rh, rotated: r, value_cents: *val });
                        dfs(idx + 1, flat, gw, gh, occ, cur, best, best_val);
                        cur.pop();
                        for dy in 0..rh { for dx in 0..rw { occ[(y+dy) as usize][(x+dx) as usize] = false; } }
                    }
                }
            }
        }
    }
    dfs(0, &flat, grid_w, grid_h, &mut occupied, &mut Vec::new(), &mut best, &mut best_value);
    let placed_count = best.len();
    make_result("exact_search", grid_w, grid_h, best, HashMap::new(), start).into_iter_result(placed_count, flat.len())
}

trait IterResultExt {
    fn into_iter_result(self, placed_count: usize, total_count: usize) -> PackResult;
}
impl IterResultExt for PackResult {
    fn into_iter_result(mut self, placed: usize, total: usize) -> PackResult {
        if placed < total {
            // 精确搜索默认把所有未放入的记入 unplaced；这里用占位标记
            self.unplaced.push(("__unplaced__".into(), (total - placed) as u32));
        }
        self
    }
}

/// 校验摆放结果：返回冲突列表（重叠/越界）
pub fn validate_layout(result: &PackResult) -> Vec<String> {
    let mut errors = Vec::new();
    let mut cells = vec![vec![false; result.grid_width as usize]; result.grid_height as usize];
    for p in &result.placed {
        if p.x + p.w > result.grid_width || p.y + p.h > result.grid_height {
            errors.push(format!("{} out of bounds", p.id));
            continue;
        }
        for dy in 0..p.h {
            for dx in 0..p.w {
                let cell = &mut cells[(p.y + dy) as usize][(p.x + dx) as usize];
                if *cell { errors.push(format!("{} overlap", p.id)); }
                *cell = true;
            }
        }
    }
    errors
}

/// 生成多个方案并选最佳
pub fn optimize_all(grid_w: u32, grid_h: u32, items: &[PackItem]) -> PackResult {
    let mut results = vec![
        maxrects(grid_w, grid_h, items),
        bottom_left(grid_w, grid_h, items),
    ];
    results.into_iter().max_by_key(|r| (r.total_value_cents, r.occupied_cells)).unwrap()
}

// ---------- 多空间收益最大化（背包/胸挂/口袋/安全箱 + 武器槽） ----------

/// 一个网格容器的规格
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SpaceSpec {
    pub name: String,
    pub cols: u32,
    pub rows: u32,
    /// 该容器允许放入的物品类别（空=不限）；如 "gun" 只允许枪，"ammo,props" 等
    pub allowed_categories: Vec<String>,
}

/// 武器槽：主武器×2 + 手枪×1（每槽1件，不占网格）
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WeaponSlots {
    pub primary: usize,   // 主武器槽数量
    pub pistol: usize,    // 手枪槽数量
}

/// 单空间摆放结果
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SpaceResult {
    pub name: String,
    pub cols: u32,
    pub rows: u32,
    pub result: PackResult,
}

/// 7空间总结果
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MultiSpaceResult {
    pub spaces: Vec<SpaceResult>,
    /// 武器槽放入的物品（id -> slot）
    pub weapon_slots: Vec<(String, String)>, // (slot_name, item_id)
    pub total_value_cents: i64,
    /// 理论上界（所有待放物品价值总和，忽略空间约束）
    pub upper_bound_cents: i64,
    /// 与上界差距（upper_bound - total）
    pub gap_cents: i64,
    pub unplaced: Vec<(String, u32)>,
    pub elapsed_ms: u128,
}

/// 物品带类别（多空间分配需要）
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SpaceItem {
    pub id: String,
    pub name: String,
    pub width: u32,
    pub height: u32,
    pub value_cents: i64,
    pub quantity: u32,
    pub category: String,
    pub sub_class: String,
    pub rotatable: bool,
}

fn category_allowed(item: &SpaceItem, spec: &SpaceSpec) -> bool {
    if spec.allowed_categories.is_empty() { return true; }
    spec.allowed_categories.iter().any(|c| c == &item.category || c == &item.sub_class)
}

/// 多空间优化：武器槽贪心选最高价值（精确：独立槽位只是选top-K），
/// 各网格容器按"价值密度优先分配给最能装的容器"启发式；单容器内 <=12 件 exact_search，>12 用 maxrects。
pub fn optimize_spaces(
    specs: &[SpaceSpec], slots: &WeaponSlots, items: &[SpaceItem],
) -> MultiSpaceResult {
    let start = std::time::Instant::now();
    let upper: i64 = items.iter().map(|i| i.value_cents * i.quantity as i64).sum();

    // 1) 武器槽：按类别选出最高价值的 primary/pistol（枪类：category=="gun"，sub_class 含"狙击/射手/突击/冲锋"为主武器，"手枪"为手枪）
    let mut weapon_slots: Vec<(String, String)> = Vec::new();
    let mut used: HashMap<String, u32> = HashMap::new(); // id -> 已用数量
    let mut take = |pred: &dyn Fn(&SpaceItem) -> bool, n: usize, slot: &str, out: &mut Vec<(String,String)>, used: &mut HashMap<String,u32>| {
        let mut cand: Vec<&SpaceItem> = items.iter().filter(|i| pred(i) && used.get(&i.id).copied().unwrap_or(0) < i.quantity).collect();
        cand.sort_by(|a,b| b.value_cents.cmp(&a.value_cents));
        for it in cand.into_iter().take(n) {
            out.push((slot.into(), it.id.clone()));
            *used.entry(it.id.clone()).or_insert(0) += 1;
        }
    };
    // 手枪：sub_class 含"手枪" 或 已知手枪 item id（沙漠之鹰/.357/M1911/1911 等）
    let pistol_ids = ["18070000003","18070000004","18070000033"]; // .357左轮/沙漠之鹰/M1911
    let pistol_pred = |i: &SpaceItem| i.sub_class.contains("手枪") || i.category=="gun" && pistol_ids.contains(&i.id.as_str());
    let primary_pred = |i: &SpaceItem| i.category == "gun" && !pistol_pred(i);
    take(&primary_pred, slots.primary, "primary", &mut weapon_slots, &mut used);
    take(&pistol_pred, slots.pistol, "pistol", &mut weapon_slots, &mut used);

    // 2) 网格容器：按价值密度降序，逐件尝试放入"能放且剩余价值密度最高"的容器
    let mut per_space: Vec<Vec<PackItem>> = specs.iter().map(|_| Vec::new()).collect();
    let mut order: Vec<&SpaceItem> = items.iter().collect();
    order.sort_by(|a,b| {
        let da = a.value_cents.max(1) as f64 / ((a.width*a.height).max(1) as f64);
        let db = b.value_cents.max(1) as f64 / ((b.width*b.height).max(1) as f64);
        db.partial_cmp(&da).unwrap_or(std::cmp::Ordering::Equal)
    });
    let mut unplaced: HashMap<String,u32> = HashMap::new();
    for it in order {
        let already = used.get(&it.id).copied().unwrap_or(0);
        for _ in already..it.quantity {
            // 面积分档：大件(>=4格)优先大容器，小件(1x1)优先小容器——让各容器都有效填充
            let area = it.width * it.height;
            let mut best_si: Option<usize> = None;
            let mut best_score: i64 = i64::MIN;
            for (si, spec) in specs.iter().enumerate() {
                if !category_allowed(it, spec) { continue; }
                if it.width <= spec.cols && it.height <= spec.rows {
                    let cap = spec.cols * spec.rows;
                    let used: u32 = per_space[si].iter().map(|p| p.quantity * p.width * p.height).sum();
                    let free = cap.saturating_sub(used);
                    if free < area { continue; }
                    // 大件偏好大容器(cap大)，小件偏好"刚好放得下"的容器(free-area小)
                    let score = if area >= 4 { cap as i64 } else { -(free as i64 - area as i64) };
                    if score > best_score { best_score = score; best_si = Some(si); }
                }
            }
            if let Some(si) = best_si {
                per_space[si].push(PackItem {
                    id: it.id.clone(), width: it.width, height: it.height,
                    value_cents: it.value_cents, quantity: 1, rotatable: it.rotatable,
                });
            } else {
                *unplaced.entry(it.id.clone()).or_insert(0) += 1;
            }
        }
    }

    // 3) 每个容器内优化：<=12件精确搜索，否则 maxrects
    let mut space_results = Vec::new();
    for (spec, list) in specs.iter().zip(per_space.iter()) {
        let inst_count: u32 = list.iter().map(|p| p.quantity).sum();
        let r = if inst_count <= 12 { exact_search(spec.cols, spec.rows, list) } else { maxrects(spec.cols, spec.rows, list) };
        space_results.push(SpaceResult { name: spec.name.clone(), cols: spec.cols, rows: spec.rows, result: r });
    }

    // 4) 汇总
    let space_value: i64 = space_results.iter().map(|s| s.result.total_value_cents).sum();
    let weapon_value: i64 = weapon_slots.iter().filter_map(|(_,id)| items.iter().find(|i| &i.id==id).map(|i| i.value_cents)).sum();
    let total = space_value + weapon_value;
    // 各容器未放入汇总
    for s in &space_results {
        for (id,q) in &s.result.unplaced { *unplaced.entry(id.clone()).or_insert(0) += q; }
    }
    MultiSpaceResult {
        spaces: space_results, weapon_slots, total_value_cents: total,
        upper_bound_cents: upper, gap_cents: upper - total,
        unplaced: unplaced.into_iter().collect(), elapsed_ms: start.elapsed().as_millis(),
    }
}
