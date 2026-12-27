// The short summary of a town, and what is printed: that summary, or one street.
// Every share is of the streets that could be read, so the unknown length always goes with it.
const Summary=(()=>{
 const NARROW=['none','<1.0','1.0-1.5'],SURE=1000; // no share is given for less than 1 km read
 const len=a=>a.reduce((s,p)=>s+p.length_m,0),sides=p=>[p.survey_sidewalk_left_class_m,p.survey_sidewalk_right_class_m];
 const street=p=>!p.survey_pedestrian_street&&!['pedestrian','steps'].includes(p.road_class); // the others need no sidewalk
 const both=p=>sides(p).every(Boolean),narrow=p=>both(p)&&sides(p).every(w=>NARROW.includes(w)),none=p=>both(p)&&sides(p).every(w=>w=='none');
 // metres in all, read, unknown, and with the problem; share is a percentage of what was read
 const part=(all,read,bad)=>({all,read,unknown:all-read,bad,share:read>=SURE?Math.round(100*bad/read):null});
 const of=(rows,bad)=>part(len(rows),len(rows.filter(both)),len(rows.filter(bad)));
 function figures(rows){const r=rows.filter(street),near=r.filter(p=>p.near_school),each=f=>r.reduce((s,p)=>s+p.length_m*sides(p).filter(f).length,0);
  return{narrow:of(r,narrow),none:of(r,none),
   walks:part(each(()=>true)-each(w=>w=='none'),each(w=>w&&w!='none'),each(w=>w&&w!='none'&&NARROW.includes(w))),
   school:of(near,narrow)}}

 // t: what the page already has (T, num, esc, el, nice, cross, road, place, placed, outline, top)
 function town(t,area,rows){const F=figures(rows),{T,num}=t,km=v=>num(v/1000,1);
  const line=(k,f)=>`<li><b>${T('sum.'+k+(f.share==null?'.few':''),{n:f.share,km:km(f.bad),read:km(f.read)})}</b><br><span class="s">${T(k=='walks'?'sum.basis_sides':'sum.basis',{read:km(f.read),all:km(f.all),unknown:km(f.unknown)})}${k=='school'?' '+T('sum.basis_school'):''}</span></li>`;
  const top=t.top(rows).slice(0,5);
  return `<h3>${T('sum.town.'+area)}</h3><ul class="on">${['narrow','none','walks','school'].map(k=>line(k,F[k])).join('')}</ul>
  <p>${T('sum.share')}${area=='elounda'?' '+T('sum.centre'):''}</p><p>${T('sum.clear')}</p>
  <p class="t" style="--c:var(--ink)">${T('fix.title')}</p><ol class="on">${top.map(x=>`<li><b>${t.spell(x.n)}</b>, ${T('sum.points',{n:num(x.s,1)})}. <span class="s">${T('rank.judged',{n:Math.round(x.l),all:Math.round(x.all)})}</span></li>`).join('')}</ol><p class="s">${T('sum.first')}</p>`}

 // the point halfway along a line; a degree of longitude is shorter than one of latitude
 function middle(xy){const c=Math.cos(xy[0][1]*Math.PI/180),d=xy.slice(1).map((b,i)=>Math.hypot((b[0]-xy[i][0])*c,b[1]-xy[i][1]));let rest=d.reduce((a,b)=>a+b,0)/2,i=0;
  while(i<d.length-1&&rest>d[i])rest-=d[i++];
  const f=d[i]?rest/d[i]:0;return[0,1].map(k=>xy[i][k]+f*(xy[i+1][k]-xy[i][k]))}

 function oneStreet(t,p,rows){const {T,num,esc,nice}=t,v=p.street_name?rows.filter(q=>q.street_name===p.street_name&&q.settlement===p.settlement):[p];
  const r=v.filter(street),f=of(r,narrow),m=n=>num(Math.round(n)),near=new Map;
  for(const q of v)for(const k of ['school','health'])if(q['near_'+k])near.set(q['near_'+k],k);
  const row=(q,i)=>{const [x,y]=middle(q.xy),s=!street(q)?T('class.'+(q.road_class=='steps'?'steps':'pedestrian')):['left','right'].map((d,j)=>`${T('walk.'+q[d+'_side_is'])}: ${nice(sides(q)[j])}`).join('<br>');
   return `<tr><td>${i+1}</td><td>${y.toFixed(5)}, ${x.toFixed(5)}</td><td>${T('m',{w:m(q.length_m)})}</td><td>${s}</td><td>${nice(q.survey_road_class_m)}</td><td>${t.outline(q)?T('m',{w:num(q.outline_road_width_m,1)}):T('paper.unknown')}</td></tr>`};
  const found=new Map; // each study's drawing once, with the numbers of the stretches it is about
  v.forEach((q,i)=>{for(const k of ['existing','planned']){const h=t.cross(q,k);if(h)found.set(h,[...found.get(h)||[],i+1])}});
  const studies=[...found].map(([h,n])=>`${h}<p class="s">${T('paper.study',{list:n.join(', ')})}</p>`).join('');
  return `<h3>${t.road(p)}, ${T('area.'+p.settlement)}</h3><p>${T(v.length>1?'paper.length':'paper.length_one',{n:m(len(v)),parts:v.length})}</p>
  <ul class="on">${f.all?`<li><b>${T(f.read?'paper.narrow':'paper.unread',{n:m(f.bad),none:m(len(r.filter(none))),read:m(f.read)})}</b><br><span class="s">${T('paper.basis',{read:m(f.read),all:m(f.all),unknown:m(f.unknown)})}</span></li>`:''}
  ${f.all<len(v)?`<li>${T('paper.pedestrian',{n:m(len(v)-f.all)})}</li>`:''}${[...near].map(([n,k])=>`<li>${T('paper.near',{what:T('place.'+k),name:esc(t.place(n))})}</li>`).join('')}</ul>
  <p>${T('sum.clear')}</p>
  <table><thead><tr>${['number','where','length_column','walks','road','outline'].map(k=>`<th>${T('paper.'+k)}</th>`).join('')}</tr></thead><tbody>${v.map(row).join('')}</tbody></table><p class="s">${T('paper.table')}</p>${studies}`}

 const day=lang=>new Date().toLocaleDateString(lang=='el'?'el-GR':'en-GB',{day:'numeric',month:'long',year:'numeric'});
 function print(t,body,sources=t.T('paper.sources')){document.getElementById('paper').innerHTML=body+`<p class="s">${sources}</p><p class="s">${t.T('paper.from',{day:day(document.documentElement.lang),site:`<a href="${t.esc(location.origin)}/">${t.T('title')}</a>`})}</p>`;
  document.documentElement.classList.add('paper');window.print()}
 // Afterwards the page prints as usual again. Not on "afterprint": some phones send that before they have drawn the paper.
 for(const e of ['pointerdown','keydown'])addEventListener(e,()=>document.documentElement.classList.remove('paper'),true);
 return{figures,town,street:oneStreet,print,middle}})();
