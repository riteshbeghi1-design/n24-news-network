const $=s=>document.querySelector(s);
$('#today').textContent=new Date().toLocaleDateString('en-US',{weekday:'long',year:'numeric',month:'long',day:'numeric'});
const esc=s=>String(s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const categories=['Bangladesh','World','Politics','Business','Sports','Technology','Entertainment'];
function card(n){
 const date=n.published_at?new Date(n.published_at):null;
 const dateText=date&&!Number.isNaN(date.getTime())?date.toLocaleString('en-US',{dateStyle:'medium',timeStyle:'short'}):'';
 return '<article class="card"><div class="thumb">N24</div><div class="card-body"><div class="category">'+esc(n.category||'News')+'</div><div class="meta">'+(n.ai_assisted?'AI-assisted summary · ':'Publisher RSS summary · ')+'Not independently verified</div><a href="'+esc(n.source_url||'#')+'" target="_blank" rel="noopener noreferrer"><h3>'+esc(n.title)+'</h3></a><p>'+esc(n.summary||'Open the original report for details.')+'</p><div class="meta">'+esc(n.source||'Original source')+(dateText?' · '+esc(dateText):'')+'</div></div></article>';
}
fetch('data/news.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw new Error('Feed request failed');return r.json()}).then(items=>{
 if(!Array.isArray(items))throw new Error('Invalid feed format');
 $('#story-count').textContent=items.length+' stories';
 $('#stories').innerHTML=items.length?items.slice(0,12).map(card).join(''):'<div class="empty">No headlines are available yet. The automatic feed will populate this page when its scheduled job runs.</div>';
 categories.forEach(c=>{const el=document.getElementById(c);if(!el)return;const list=items.filter(x=>(x.category||'').toLowerCase()===c.toLowerCase()).slice(0,4);el.innerHTML=list.length?list.map(card).join(''):'<div class="empty">No headlines in this section yet.</div>'});
}).catch(()=>{$('#story-count').textContent='Feed unavailable';$('#stories').innerHTML='<div class="empty">The news feed is temporarily unavailable. Please check again later.</div>'});
