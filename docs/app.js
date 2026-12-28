import {regions,change,measure} from './engine.js';
const $=id=>document.getElementById(id);
const modes={
  brightness:{title:'Brightness multiplier',levels:[0.6,0.8,1,1.2,1.4],start:2,unit:v=>Math.round(100*v)+'%'},
  noise:{title:'Noise · standard deviation',levels:[0,2,5,10],start:0,unit:v=>v+' / 255'},
  blur:{title:'Gaussian blur · width',levels:[0,0.5,1,2],start:0,unit:v=>v+' px'}
};
let item,models,cases,stats,mode='brightness',full=false,rev=0;
function draw(){
  if(!item)return;
  const {w,h,edited,reg}=item;
  const {left,right,top,bottom,area}=reg;
  const photo=$('photo'), ctx=photo.getContext('2d');
  const ratio=photo.clientWidth/photo.clientHeight;
  const ideal=Math.max(right-left+1,(bottom-top+1)*ratio);
  const cw=full?w:Math.min(w,Math.ceil(Math.max(210,ideal*1.37)));
  const ch=full?h:Math.min(h,Math.ceil(Math.max((bottom-top+1)*1.1,cw/ratio)));
  const x0=Math.min(w-cw,Math.max(0,Math.floor((left+right-cw)/2)));
  const y0=Math.min(h-ch,Math.max(0,Math.floor((top+bottom-ch)/2)));
  photo.width=cw;photo.height=ch;
  const buffer=ctx.createImageData(cw,ch), out=buffer.data;
  const show=$('overlay').checked;
  for(let y=0;y<ch;y++)for(let x=0;x<cw;x++){
    const i=(y+y0)*w+x0+x,j=4*(y*cw+x);
    const tint=show && (area[i]===3?[130,254,218]:area[i]===2?[255,190,100]:null);
    const alpha=area[i]===2?0.52:1;
    for(let c=0;c<3;c++)out[j+c]=tint?tint[c]*alpha+edited[4*i+c]*(1-alpha):edited[4*i+c];
    out[j+3]=255;
  }
  ctx.putImageData(buffer,0,0);
  $('scale').textContent=cw+' × '+ch+' px';
  $('zoom').textContent=full?'Fit flake':'Full image';
  $('zoom').setAttribute('aria-pressed',String(full));
}
function plot(row){
  for(const [id,suffix] of [['accuracy',''],['flips','_flip']]){
    $(id).innerHTML=['colour','contrast'].map((m,i)=>{
      const pct=(100*row[m+suffix]).toFixed(1);
      return '<div class="bar"><span>'+(i?'Local contrast':'Raw colour')+'</span><meter aria-label="'+m+'" class="'+(i?'rel':'raw')+'" min="0" max="100" value="'+pct+'"></meter><b>'+pct+'%</b></div>';
    }).join('');
  }
  $('explain').textContent=(row.condition==='original'?'Original images':modes[mode].title+' at '+modes[mode].unit(row.level))+' · '+row.n+' labelled regions from '+row.runs+' preparation runs. The charts follow the controls above and always describe GrapheneM.';
}
function render(){
  if(!item)return;
  const option=modes[mode],index=Number($('level').value),v=option.levels[index];
  const original=index===option.start;
  $('value').textContent=option.unit(v);
  $('level').setAttribute('aria-valuetext',option.unit(v));
  const {src,w,h,reg,ref,base}=item;
  item.edited=change(src,w,h,mode,v,ref.seed);
  draw();
  plot(stats.find(r=>original?r.condition==='original':r.condition===mode&&r.level===v));
  let m;
  try{m=measure(item.edited,reg,models);}
  catch(e){$('note').textContent=e.message;$('features').textContent='';$('raw').textContent=$('relative').textContent='–';return;}
  for(const key of ['raw','relative']){
    $(key+'0').textContent=base[key]+'L';
    $(key).textContent=m[key]+'L';
    $(key).classList.toggle('changed',m[key]!==base[key]);
  }
  const changed=['Raw colour','Local contrast'].filter((_,i)=>[m.raw!==base.raw,m.relative!==base.relative][i]);
  $('note').textContent=original?({brightness:'Try reducing brightness to 60% and compare the estimates.',noise:'Move the slider to add noise to the original image.',blur:'Move the slider to soften edges with Gaussian blur.'})[mode]:
    changed.length===2?'Both estimates changed.':changed.length?changed[0]+' changed its estimate.':'Neither estimate changed.';
  if(!ref.label)$('note').textContent+=' No reference label is available. Stability alone cannot confirm accuracy.';
  $('ref').textContent=ref.label?'Reference · '+ref.label+'L':'Unlabelled';
  $('count').textContent=reg.count.toLocaleString('en-GB')+' flake pixels · '+reg.band.toLocaleString('en-GB')+' background pixels'+(mode==='noise'?' · Seed '+ref.seed:'');
  $('features').innerHTML='<table><thead><tr><th>Current image</th><th>Red</th><th>Green</th><th>Blue</th></tr></thead><tbody>'+
    ['colour','substrate','contrast'].map((key,i)=>'<tr><th>'+['Flake mean','Band median','Contrast'][i]+'</th>'+m[key].map(n=>'<td>'+n.toFixed(i===2?4:2)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
}
function selectMode(name){
  mode=name;
  const {title,start,levels,unit}=modes[mode];
  document.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===name)));
  $('levelLabel').textContent=title;
  $('level').max=levels.length-1;$('level').value=start;
  $('ticks').innerHTML=levels.map(v=>'<span>'+unit(v)+'</span>').join('');
  render();
}
function reset(){
  full=false;$('overlay').checked=true;selectMode('brightness');
}
async function pixels(file){
  const b=await createImageBitmap(file,{colorSpaceConversion:'none',imageOrientation:'none'});
  const w=b.width,h=b.height;
  if(w*h>5000000){b.close();throw Error('Please use an image below 5 million pixels.');}
  const c=document.createElement('canvas');c.width=w;c.height=h;
  const ctx=c.getContext('2d');ctx.drawImage(b,0,0);b.close();
  return ctx.getImageData(0,0,w,h);
}
async function load(ref,image,mask){
  const id=++rev;
  $('loading').hidden=false;
  try{
    const [a,b]=await Promise.all([pixels(image),pixels(mask)]);
    if(id!==rev)return;
    const {width:w,height:h,data:src}=a;
    if(w!==b.width||h!==b.height)throw Error('Image and mask dimensions differ. Use two matching files.');
    const reg=regions(b.data,w,h),base=measure(src,reg,models);
    item={ref,w,h,src,reg,base};
    $('error').textContent='';
    $('downloads').innerHTML=ref.stem?'<a href="assets/'+ref.stem+'.png" download>Image PNG ↓</a> &nbsp; <a href="assets/'+ref.stem+'-mask.png" download>Mask PNG ↓</a>':'';
    reset();
  }finally{if(id===rev)$('loading').hidden=true;}
}
async function file(path){
  const r=await fetch('assets/'+path);
  if(!r.ok)throw Error('Could not load '+path);
  return r.blob();
}
async function choose(){
  const ref=cases.find(c=>c.stem===$('sample').value);
  if(!ref)return;
  $('sample').disabled=$('open').disabled=true;
  $('loading').hidden=false;
  try{
    const files=await Promise.all([file(ref.stem+'.png'),file(ref.stem+'-mask.png')]);
    await load(ref,...files);
    $('imported')?.remove();
  }catch(e){
    $('error').textContent=e.message;
    $('sample').value=item?.ref.stem||'local';
  }finally{$('sample').disabled=$('open').disabled=false;$('loading').hidden=true;}
}
$('open').onclick=()=>{$('problem').textContent='';$('importer').showModal();};
$('close').onclick=()=>$('importer').close();
$('files').onsubmit=async e=>{
  e.preventDefault();$('analyse').disabled=true;
  try{
    const im=$('imageFile').files[0],mask=$('maskFile').files[0];
    if(!['image/png','image/jpeg'].includes(im.type)||mask.type!=='image/png')throw Error('Choose a PNG or JPEG image and a PNG mask.');
    await load({seed:1},im,mask);
    if(!$('imported')){
      const o=new Option('Local image','local');o.id='imported';$('sample').add(o);
    }
    $('sample').value='local';$('importer').close();$('files').reset();
  }catch(err){$('problem').textContent=err.message;}
  finally{$('analyse').disabled=false;}
};
$('overlay').onchange=draw;$('zoom').onclick=()=>{full=!full;draw();};
$('sample').onchange=choose;$('reset').onclick=reset;
$('level').oninput=render;
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>selectMode(b.dataset.mode));
window.addEventListener('resize',()=>{if(item)draw();});
$('open').disabled=true;
try{
  [models,cases,stats]=await Promise.all(['models','cases','summary'].map(async n=>(await fetch('assets/'+n+'.json')).json()));
  $('sample').replaceChildren(...cases.map(r=>new Option('GrapheneM  /  Test '+r.id,r.stem)));
  const requested=cases.find(c=>c.stem===location.hash.substring(1));
  if(requested)$('sample').value=requested.stem;
  await choose();
}catch(e){$('loading').textContent='Unable to load examples.';$('error').textContent=e.message;}
