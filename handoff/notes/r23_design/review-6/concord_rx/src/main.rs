// 照 concord 1a5fa60 crates/config/src/filter.rs 的 compile_pattern（ignore_case=false）：
// 先用 regex（size_limit 10 MiB），失败再用 fancy_regex；匹配出错按 false。
use std::io::Read;
enum M { Plain(regex::Regex), Fancy(fancy_regex::Regex) }
fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut s = String::new();
    std::fs::File::open(&args[1]).unwrap().read_to_string(&mut s).unwrap();
    let v: serde_json::Value = serde_json::from_str(&s).unwrap();
    let pats: Vec<String> = v["patterns"].as_array().unwrap().iter().map(|x| x.as_str().unwrap().to_string()).collect();
    let names: Vec<String> = v["names"].as_array().unwrap().iter().map(|x| x.as_str().unwrap().to_string()).collect();
    let mut out = Vec::new();
    for p in &pats {
        let t0 = std::time::Instant::now();
        let plain = regex::RegexBuilder::new(p).size_limit(10 << 20).build();
        let (m, kind, err) = match plain {
            Ok(re) => (Some(M::Plain(re)), "plain", String::new()),
            Err(e1) => match fancy_regex::Regex::new(p) {
                Ok(re) => (Some(M::Fancy(re)), "fancy", String::new()),
                Err(e2) => (None, "error", format!("plain: {} / fancy: {}", e1.to_string().lines().last().unwrap_or(""), e2)),
            },
        };
        let compile_ms = t0.elapsed().as_secs_f64() * 1000.0;
        let mut hits = Vec::new();
        let mut errs = 0u32;
        let t1 = std::time::Instant::now();
        if let Some(m) = &m {
            for (i, n) in names.iter().enumerate() {
                let r = match m { M::Plain(re) => re.is_match(n), M::Fancy(re) => match re.is_match(n) { Ok(b) => b, Err(_) => { errs += 1; false } } };
                if r { hits.push(i); }
            }
        }
        let match_ms = t1.elapsed().as_secs_f64() * 1000.0;
        out.push(serde_json::json!({"kind": kind, "err": err, "hits": hits, "match_errors": errs, "compile_ms": compile_ms, "match_ms": match_ms}));
    }
    println!("{}", serde_json::to_string(&out).unwrap());
}
