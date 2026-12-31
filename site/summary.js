// The short summary of a town. report.js prints it with the lists of the town, and paper.js one street, with the same counts.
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
 function parts(t,area,rows){const F=figures(rows),{T,num}=t,km=v=>num(v/1000,1);
  const line=(k,f)=>`<li><b>${T('sum.'+k+(f.share==null?'.few':''),{n:f.share,km:km(f.bad),read:km(f.read)})}</b><br><span class="s">${T(k=='walks'?'sum.basis_sides':'sum.basis',{read:km(f.read),all:km(f.all),unknown:km(f.unknown)})}${k=='school'?' '+T('sum.basis_school'):''}</span></li>`;
  return{figures:`<ul class="on">${['narrow','none','walks','school'].map(k=>line(k,F[k])).join('')}</ul>`,read:`<p>${T('sum.share')}${area=='elounda'?' '+T('sum.centre'):''}</p><p>${T('sum.clear')}</p>`}}
 function town(t,area,rows){const{T,num}=t,p=parts(t,area,rows),top=t.top(rows).slice(0,5);
  return `<h3>${T('sum.town.'+area)}</h3>${p.figures}${p.read}
  <p class="t" style="--c:var(--ink)">${T('fix.title')}</p><ol class="on">${top.map(x=>`<li><b>${t.spell(x.n)}</b>, ${T('sum.points',{n:num(x.s,1)})}. <span class="s">${T('rank.judged',{n:Math.round(x.l),all:Math.round(x.all)})}</span></li>`).join('')}</ol><p class="s">${T('sum.first')}</p>`}

 // the point halfway along a line; a degree of longitude is shorter than one of latitude
 function middle(xy){const c=Math.cos(xy[0][1]*Math.PI/180),d=xy.slice(1).map((b,i)=>Math.hypot((b[0]-xy[i][0])*c,b[1]-xy[i][1]));let rest=d.reduce((a,b)=>a+b,0)/2,i=0;
  while(i<d.length-1&&rest>d[i])rest-=d[i++];
  const f=d[i]?rest/d[i]:0;return[0,1].map(k=>xy[i][k]+f*(xy[i+1][k]-xy[i][k]))}

 // The town or village of a point [lon, lat], of a municipality whose towns lie far apart (map.apart in data/towns/<town>.json): the nearest. build_school.py does the same.
 const nearest=(all,[x,y])=>{const c=Math.cos(y*Math.PI/180),far=v=>Math.hypot((v.at[1]-x)*c,v.at[0]-y);return all.reduce((a,b)=>far(b)<far(a)?b:a)};

 // Afterwards the page prints as usual again. Not on "afterprint": some phones send that before they have drawn the paper.
 for(const e of ['pointerdown','keydown'])addEventListener(e,()=>document.documentElement.classList.remove('paper'),true);
 return{figures,town,parts,middle,nearest,rows:{len,sides,street,none,narrow,of}}})();
