"""Render only case names, assertions and statuses. Never embed HTTP logs."""
import csv
import os
from collections import Counter
from html import escape
from pathlib import Path

os.umask(0o077)
root = Path(os.environ.get("QA_RESULTS", "qa/.local"))
with (root / "cases.tsv").open() as source:
    cases = list(csv.DictReader(source, delimiter="\t"))
counts = Counter(case["result"] for case in cases)
features = sorted({case["feature"] for case in cases})
state = ["passed","failed","pending","unmapped"]
out = ["""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Loopsider · Gem QA</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f6fa;color:#19293b;font:15px/1.5 system-ui,sans-serif}
main{max-width:1150px;margin:0 auto;padding:40px 22px}h1{font-size:32px;margin:0;letter-spacing:-.8px}
header{margin-bottom:25px}p{max-width:780px}small{color:#4d6277}section,nav{display:flex;gap:12px;flex-wrap:wrap}
section div{background:white;flex:1;min-width:125px;border-top:4px solid;border-radius:6px;padding:15px;text-transform:capitalize}
b{display:block;font-size:29px}.failed{color:#ae242b}.passed{color:#006c54}.pending,.unmapped{color:#795608}
nav{position:sticky;top:0;background:#f4f6fa;padding:18px 0;align-items:center}
select,input{font:inherit;border:1px solid #b7c6d5;border-radius:5px;padding:9px;background:white;color:inherit}
input{flex:1;min-width:135px}article{background:white;margin-bottom:7px;padding:16px;border-radius:6px;overflow-wrap:anywhere}
article strong{float:right;text-transform:capitalize}summary{cursor:pointer}details{margin-top:6px;color:#4e6274}
code{font-size:13px}button{font:inherit}a{color:#104f9a}
</style><main><header><small>LOOPSIDER / LOCAL INTEGRATION</small>
<h1>Newsmast gem test cases</h1>
<p>Each result matches a named case from the gem registry. Unmapped cases have no equivalent evidence in these local reports. The schema comparison does not replace the real fork result.</p>
<a href="cases.tsv">Download the case register</a></header><section>"""]
for key in state:
    out.append(f'<div class="{key}"><b>{counts[key]}</b>{key}</div>')
out.append('</section><nav><select aria-label="Feature" id="feature"><option value="">All features</option>')
out.extend(f'<option>{escape(x)}</option>' for x in features)
out.append('</select><select aria-label="Result" id="result"><option value="">All results</option>')
out.extend(f'<option>{x}</option>' for x in state)
out.append('</select><input type="search" placeholder="Search cases" aria-label="Search cases" id="query"><span id="total" aria-live="polite"></span></nav>')
for case in sorted(cases,key=lambda c:(c['result']!='failed',c['feature'],c['case'])):
    c={k:escape(v) for k,v in case.items()}
    out.append(f"""<article data-feature="{c['feature']}" data-result="{c['result']}">
<strong class="{c['result']}">{c['result']}</strong><small>{c['case']} · {c['feature']} · {c['priority']}</small>
<div>{c['test']}</div><details><summary>{c['suite']}</summary>{c['expectation']}<br><code>{c['file']}</code></details></article>""")
out.append("""</main><script>
const byId=id=>document.getElementById(id);
function filter(){
 const term=byId('query').value.trim().toLowerCase();
 let count=0;
 for(const row of document.querySelectorAll('article')){
  row.hidden=['feature','result'].some(k=>byId(k).value&&byId(k).value!==row.dataset[k])||!row.textContent.toLowerCase().includes(term);
  if(!row.hidden)count++;
 }
 byId('total').textContent=count+' cases';
}
document.querySelector('nav').addEventListener('input',filter);filter();
</script></html>""")
(root/'features.html').write_text('\n'.join(out))
