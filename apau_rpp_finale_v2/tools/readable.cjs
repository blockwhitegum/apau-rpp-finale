// Generate custodian-only HTML companions. Leave per-role distribution trees untouched.
const fs=require('node:fs'),path=require('node:path'),{marked}=require('marked');
const root=path.resolve(__dirname,'..'),docs=path.join(root,'docs');
const read=p=>fs.readFileSync(p,'utf8').replace(/^\ufeff/,'');
const fromRoot=name=>path.resolve(root,name);
const rel=(a,b)=>path.relative(path.dirname(a),b).split(path.sep).join('/');
const style=read(fromRoot('shared/style.css'));
const items=new Map();
function page(file,dest){items.set(fromRoot(file),fromRoot(dest))}
page('README.md','guide.html');
page('dist/README.md','docs/分发说明.html');
page('dist/hold/README.md','docs/撤题留档.html');
for(const n of fs.readdirSync(docs).filter(n=>n.endsWith('.md')))page('docs/'+n,'docs/'+n.slice(0,-3)+'.html');
for(let i=1;i<=7;i++)page('tasks/r0'+i+'/input/prompt.md','docs/prompts/r0'+i+'.html');
function esc(s){return s.replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;')}
for (const [file,dest] of items){
 const raw=file===fromRoot('docs/签核操作.md') ? read(file).replace(/^#(?=##? )/gm,'') : read(file);
 const title=raw.split('\n')[0].slice(2).trim();
 const prompt=dest.includes(path.sep+'prompts'+path.sep);
 let content=marked.parse(raw,{gfm:true,async:false}).replace(/(href|src)="([^"]+)"/g,(s,k,u)=>{
   const parts=decodeURI(u).split('#'),v=parts.shift();
   if(!v||v.includes(':'))return s;
   const path0=path.resolve(path.dirname(file),v);
   const loc=rel(dest,items.get(path0)||path0)+(v.endsWith('/')?'/':'')+(parts.length?'#'+parts.join('#'):'');
   return k+'="'+esc(loc)+'"';
 });
 const headings=[];content=content.replace(/<h2>(.*?)<\/h2>/g,(m,text)=>{
   headings.push(text);return '<h2 id="p'+headings.length+'">'+text+'</h2>'
 }).replaceAll('<table>','<div class="scroll"><table>').replaceAll('</table>','</table></div>');
 const back=rel(dest,fromRoot('index.html'));
 const menu=prompt?'<a class="jump" href="'+rel(dest,path.join(path.dirname(file),'index.html'))+'">打开答题工作台 ↗</a>':'<a class="jump" href="'+rel(dest,fromRoot('review/priority.html'))+'">争议复听 ↗</a>';
 const html='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><title>'+esc(title)+' · APAU</title><style>'+style+
 'article{color:#203f41;background:#fffefb;border:1px solid #cddbd6;border-radius:18px;padding:clamp(16px,4.5vw,60px);max-width:100%;overflow-wrap:anywhere;line-height:1.88}main{max-width:1130px}h1{text-wrap:balance;font-size:clamp(26px,3.4vw,48px);letter-spacing:-.02em;line-height:1.26;margin:0 0 26px}h2{font-size:23px;margin:38px 0 15px;padding-top:21px;border-top:1px solid #d6dcd5;scroll-margin-top:12px}h3{font-size:18px;margin:23px 0 8px}li{margin:8px 0}p{margin:13px 0}ul,ol{padding-left:1.45em}strong{color:#144e46}a{font-weight:550;text-underline-offset:.22em}article a:hover{background:#e8f4df}article code{font: .91em var(--mono);padding:.12em .26em;background:#eaf1ed;border-radius:4px}article pre{border-radius:10px;background:#173b3c;padding:15px 19px;overflow-x:auto;line-height:1.7}article pre code{display:block;background:none;color:#fffefa;font-size:14px}.scroll{overflow-x:auto;margin:23px 0}table{width:100%;border-collapse:collapse;font-size:14px;line-height:1.75}td,th{border-bottom:1px solid #dce4da;min-width:90px;vertical-align:top;padding:11px 12px}th{background:#e5efe8;text-align:left;white-space:nowrap;color:#144a44}tr:nth-child(even){background:#f4f7f1}nav{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 16px}nav a,.jump{display:inline-block;border:1px solid #c7d6d2;border-radius:8px;color:#146354;background:#fffefa;padding:6px 12px;text-decoration:none;font-size:13px}header a{color:#fff}main .tools{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:15px}img{max-width:100%}.warning{font-size:13px;color:#934310}@media(max-width:600px){header .eyebrow{font-size:10px}header .brand{display:none}h2{font-size:20px}td,th{min-width:113px}.jump{font-size:12px}article{font-size:15px}nav a{padding:5px 7px;font-size:12px}}@media print{nav,header,footer,.tools{display:none}article{padding:0;border:none}body{background:white}.scroll{overflow:visible}td,th{min-width:0;white-space:normal}pre{white-space:pre-wrap}h2,h3{break-after:avoid}tr{break-inside:avoid}}</style></head><body>'+
 '<header><div class="container"><span class="brand"><i></i><i></i><i></i><i></i><i></i></span><span class="eyebrow">APAU　/　RPP　02</span><span class="spacer"></span><a href="'+back+'">回到收官系列</a></div></header><main><div class="tools">'+menu+(dest!==fromRoot('guide.html')?'<a class="jump" href="'+rel(dest,fromRoot('guide.html'))+'">阅读总览</a>':'')+'<a class="jump" href="'+rel(dest,file)+'">原始 Markdown</a><span class="spacer"></span><span class="warning">保管人阅读　·　'+(prompt?'请单独分发答题包':'内含评阅线索')+'</span></div><nav>'+
 headings.map((s,i)=>'<a href="#p'+(i+1)+'">'+s+'</a>').join('')+'</nav><article>'+content+'</article><footer><a href="'+back+'">回到首页</a><span>仅限内部获准使用　·　禁止训练与公开传播</span></footer></main></body></html>\n';
 fs.mkdirSync(path.dirname(dest),{recursive:true});fs.writeFileSync(dest,html,'utf8');
}
console.log(items.size,'custodian-only pages');
