// What is printed of one street, with every stretch. The page fetches this, with its texts, when a visitor presses a print button.
const Paper=(()=>{
 const{len,sides,street,none,narrow,of}=Summary.rows,{middle}=Summary;

 function oneStreet(t,p,rows){const {T,num,esc,nice}=t,v=p.street_name||p.block?rows.filter(q=>(p.block?q.block?.spot===p.block.spot:q.street_name===p.street_name)&&q.settlement===p.settlement):[p];
  const r=v.filter(street),f=of(r,narrow),m=n=>num(Math.round(n)),near=new Map;
  for(const q of v)for(const k of ['school','health'])if(q['near_'+k])near.set(q['near_'+k],k);
  const row=(q,i)=>{const [x,y]=middle(q.xy),s=!street(q)?T('class.'+(q.road_class=='steps'?'steps':'pedestrian')):['left','right'].map((d,j)=>`${T('walk.'+q[d+'_side_is'])}: ${nice(sides(q)[j])}`).join('<br>');
   return `<tr><td>${i+1}</td><td>${y.toFixed(5)}, ${x.toFixed(5)}</td><td>${T('m',{w:m(q.length_m)})}</td><td>${s}</td><td>${nice(q.survey_road_class_m)}</td><td>${t.outline(q)?T('m',{w:num(q.outline_road_width_m,1)}):T('paper.unknown')}</td></tr>`};
  const found=new Map; // each study's drawing once, with the numbers of the stretches it is about
  v.forEach((q,i)=>{for(const k of ['existing','planned']){const h=t.cross(q,k);if(h)found.set(h,[...found.get(h)||[],i+1])}});
  const studies=[...found].map(([h,n])=>`${h}<p class="s">${T('paper.study',{list:n.join(', ')})}</p>`).join('');
  return `<h3>${t.road(p)}, ${Share.place(p,t.lang||document.documentElement.lang,T)}</h3><p>${T(v.length>1?'paper.length':'paper.length_one',{n:m(len(v)),parts:v.length})}</p>
  <ul class="on">${f.all?`<li><b>${T(f.read?'paper.narrow':'paper.unread',{n:m(f.bad),none:m(len(r.filter(none))),read:m(f.read)})}</b><br><span class="s">${T('paper.basis',{read:m(f.read),all:m(f.all),unknown:m(f.unknown)})}</span></li>`:''}
  ${f.all<len(v)?`<li>${T('paper.pedestrian',{n:m(len(v)-f.all)})}</li>`:''}${[...near].map(([n,k])=>`<li>${T('paper.near',{what:T('place.'+k),name:esc(t.place(n))})}</li>`).join('')}</ul>
  <p>${T('sum.clear')}</p>
  <table><thead><tr>${['number','where','length_column','walks','road','outline'].map(k=>`<th>${T('paper.'+k)}</th>`).join('')}</tr></thead><tbody>${v.map(row).join('')}</tbody></table><p class="s">${T('paper.table')}</p>${studies}`}

 const day=lang=>new Date().toLocaleDateString(lang=='el'?'el-GR':'en-GB',{day:'numeric',month:'long',year:'numeric'});
 function print(t,body){document.getElementById('paper').innerHTML=body+`<p class="s">${t.T('paper.sources')}</p><p class="s">${t.T('paper.from',{day:day(document.documentElement.lang),site:`<a href="${t.esc(location.origin)}/">${t.T('title')}</a>`})}</p>`;
  document.documentElement.classList.add('paper');window.print()}
 return{street:oneStreet,print}})();
