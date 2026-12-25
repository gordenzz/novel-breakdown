"""Render trusted local analysis Markdown as a standalone reading page."""
import html
import re

import markdown


def build(here):
    parts = [(here / '导读.md').read_text('utf-8-sig').strip()]
    files = sorted((here/'单本').glob('*.md'))
    parts.extend(p.read_text('utf-8-sig').strip() for p in files)
    titles = [p.splitlines()[0].removeprefix('# ').strip() for p in parts]
    if len(set(titles)) != len(titles) or not all(p.startswith("# ") for p in parts):
        raise ValueError("单本与导读需要唯一的一级标题")
    ids = [f'book-{i:02}' for i in range(len(parts))]
    for file, key in zip(files, ids[1:]):
        dest = file.relative_to(here).as_posix().replace(' ', '%20')
        parts[0] = parts[0].replace(f']({dest})', f'](#{key})')
        parts[0] = parts[0].replace(f']({dest}#', '](#')
    nav = '\n'.join(f'- [{t}](#{k})' for t, k in zip(titles,ids))
    merged = ['# 网文拆书合集', nav]
    for part, key in zip(parts,ids):
        merged.append(f'<a id="{key}"></a>\n\n'+part)


    panels=[]
    buttons=[]
    for i,(title,part,key) in enumerate(zip(titles,parts,ids)):
        body = markdown.markdown(part,extensions=['tables','sane_lists'])
        body = re.sub(r'<p><a id="(more-\d+)"></a></p>\s*<h2>',r'<h2 id="\1">',body)
        body = re.sub(r'<table>(.*?)</table>',r'<div class="grid"><table>\1</table></div>',body,flags=re.S)
        body = body.replace('<a href="https:', '<a target="_blank" rel="noreferrer" href="https:')
        panels.append(f'<article id="{key}">{body}<p class="top"><a href="#top">回到目录 ↑</a></p></article>')
        buttons.append(f'<a href="#{key}"><small>{i:02}</small> {html.escape(title)}</a>')
        if f'id="more-{i:02}"' in part:
            buttons.append(f'<a href="#more-{i:02}" class="more">↳ 续读</a>')
    page = PAGE.replace("{{NAV}}", "".join(buttons)).replace("{{BODY}}", "".join(panels))
    (here / '网文拆书合集.md').write_text('\n\n'.join(merged)+'\n', encoding='utf-8')
    (here / '网文拆书合集.html').write_text(page, encoding='utf-8')
    print(f"已汇总 {len(files)} 本")


PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>网文拆书合集</title>
<style>
*{box-sizing:border-box}
html{scroll-padding:22px}
body{background:#f6f5f0;color:#202e2b;margin:0;font:16px/1.9 "Microsoft YaHei","PingFang SC",sans-serif}
main{max-width:1300px;margin:auto;display:grid;grid-template-columns:274px minmax(0,1fr);gap:38px;padding:34px}
aside{align-self:start;position:sticky;top:28px}
nav a{display:block;padding:11px 6px;border-bottom:1px solid #dadfd9;line-height:1.6}
nav a.more{font-size:14px;padding:3px 0 6px 26px;color:#884521}
aside{max-height:calc(100vh - 40px);overflow:auto}
@media(max-width:850px){aside{max-height:none}}
small{color:#a24b29;font:14px Georgia;margin-right:6px}
b{font-size:23px;color:#143f37}
input{width:100%;font:inherit;font-size:15px;padding:6px 10px;border-radius:5px;border:1px solid #b3bfb6;background:white;margin-top:23px}
output{font-size:14px;color:#5e7269}
article{padding:clamp(18px,3.5vw,54px);background:#fffefa;margin-bottom:32px;border-top:4px solid #215546;overflow-wrap:anywhere}
h1,h2,h3{line-height:1.5;color:#153e33}
h1{font: bold clamp(24px,3vw,33px)/1.4 Georgia,"Songti SC",serif;margin:0 0 18px}
h2{font-size:21px;border-top:1px solid #deded6;padding-top:21px;margin-top:32px}
h3{font-size:18px;color:#934123}
a{color:#086150;text-underline-offset:4px}
a:hover{color:#a94424}
nav a{text-decoration:none}
.grid{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:15px;line-height:1.7}
th,td{border-bottom:1px solid #deded6;text-align:left;padding:11px 10px;vertical-align:top;min-width:86px}
th{color:#f6faf7;background:#285546}
tr:nth-child(even){background:#f7f7ef}
blockquote{margin:14px 0;border-left:4px solid #c7824f;padding:2px 18px;background:#faf2e8;color:#63432a}
.top{font-size:13px;text-align:right}
mark{background:#ffe59c;color:inherit}
@media(max-width:850px){main{display:block;padding:14px}aside{position:static;margin:8px auto 15px}nav a{padding:6px 0}table{min-width:570px}}
@media print{aside,.top{display:none}main{display:block;padding:0}article{break-before:page;padding:0}article:first-child{break-before:auto}tr{break-inside:avoid}.grid{overflow:visible}table{min-width:0;font-size:10pt}th{color:#202e2b}}
</style>
<main id="top"><aside><b>网文拆书合集</b><nav>{{NAV}}</nav>
<input type="search" placeholder="搜章节、人物或写法" aria-label="全文查找"><output></output><div><button id="prev">上一个</button> <button id="next">下一个</button></div>
</aside><section>{{BODY}}</section></main>
<script>
const box=document.querySelector('input'),out=document.querySelector('output'),section=document.querySelector('section');
let hits=[],idx=-1;
function show(step){if(!hits.length)return;if(idx>=0)hits[idx].style.background='';idx=(idx+step+hits.length)%hits.length;const el=hits[idx];el.style.background='#ffa260';el.scrollIntoView({block:'center'});out.textContent=(idx+1)+' / '+hits.length}
box.oninput=()=>{section.querySelectorAll('mark').forEach(m=>m.replaceWith(m.textContent));section.normalize();hits=[];idx=-1;const q=box.value.trim();out.textContent='';if(!q)return;let walker=document.createTreeWalker(section,NodeFilter.SHOW_TEXT),nodes=[];while(walker.nextNode())nodes.push(walker.currentNode);
for(const n of nodes){const t=n.data.split(q);if(t.length<2)continue;const f=document.createDocumentFragment();t.forEach((s,i)=>{if(i){const m=document.createElement('mark');m.textContent=q;hits.push(m);f.append(m)}f.append(s)});n.replaceWith(f)}
out.textContent=hits.length+' 处匹配'};
document.querySelector('#next').onclick=()=>show(1);document.querySelector('#prev').onclick=()=>show(idx<0?0:-1);
box.onkeydown=e=>{if(e.key==='Enter')show(e.shiftKey&&idx>=0?-1:1)};
</script></html>"""
