import {regions, change, measure} from './engine.js';

const $ = id => document.getElementById(id);
const modes = {
  brightness: {title: 'Brightness', levels: [0.6, 0.8, 1, 1.2, 1.4], start: 2, unit: v => Math.round(100*v)+'%', preview: 1.4},
  noise: {title: 'Noise standard deviation', levels: [0, 2, 5, 10], start: 0, unit: v => v+' / 255', preview: 10},
  blur: {title: 'Gaussian blur width', levels: [0, 0.5, 1, 2], start: 0, unit: v => v+' px', preview: 2}
};
const buttons = [...document.querySelectorAll('[data-mode]')];
let centreDivider = true;
let item, models, cases, stats, mode='brightness', full=false, comparing=false, revision=0;

// Only the view is cropped. Both models receive the full image and the same mask.
function crop(ratio) {
  const {w,h,reg:{left,right,top,bottom}} = item;
  const ideal = Math.max(right-left+1, (bottom-top+1)*ratio);
  const width = full ? w : Math.min(w,Math.ceil(Math.max(210,ideal*1.37)));
  const height = full ? h : Math.min(h,Math.ceil(Math.max((bottom-top+1)*1.1,width/ratio)));
  return {
    width, height,
    x: Math.min(w-width,Math.max(0,Math.floor((left+right-width)/2))),
    y: Math.min(h-height,Math.max(0,Math.floor((top+bottom-height)/2)))
  };
}
function paint(canvas, pixels, box) {
  const {width,height,x,y}=box, {w,reg:{area}}=item;
  if(canvas.width!==width) canvas.width=width;
  if(canvas.height!==height) canvas.height=height;
  const ctx=canvas.getContext('2d');
  const buffer=ctx.createImageData(width,height), out=buffer.data;
  const show=$('overlay').checked;
  for(let row=0;row<height;row++){
    const start=(y+row)*w+x;
    out.set(pixels.subarray(start*4,(start+width)*4),row*width*4);
    if(!show) continue;
    for(let col=0;col<width;col++){
      const type=area[start+col], j=(row*width+col)*4;
      if(type===3) {
        out[j]=130; out[j+1]=254; out[j+2]=218;
      } else if(type===2){
        out[j]=out[j]*.48+255*.52;
        out[j+1]=out[j+1]*.48+190*.52;
        out[j+2]=out[j+2]*.48+100*.52;
      }
    }
  }
  ctx.putImageData(buffer,0,0);
}
function updateDivider(){
  const pct=Number($('wipe').value);
  $('comparison').style.setProperty('--split',pct+'%');
  $('before').style.clipPath='inset(0 '+(100-pct)+'% 0 0)';
  $('wipe').setAttribute('aria-valuetext',pct+'% original, '+(100-pct)+'% current');
  const captions=$('comparison').querySelectorAll('.sides span');
  captions[0].hidden=pct<25;
  captions[1].hidden=pct>75;
}
function draw(){
  if(!item) return;
  const photo=$('photo'), box=crop(photo.clientWidth/photo.clientHeight);
  paint(photo,item.edited,box);
  $('before').hidden=$('comparison').hidden=!comparing;
  $('compare').setAttribute('aria-pressed',String(comparing));
  if(comparing){
    if (centreDivider) {
      const {left, right} = item.reg;
      const scale = Math.min(photo.clientWidth/box.width, photo.clientHeight/box.height);
      const offset = ((left+right+1)/2-box.x-box.width/2)*scale;
      $('wipe').value=Math.round(Math.max(15,Math.min(85,50+100*offset/photo.clientWidth)));
      centreDivider=false;
    }
    paint($('before'),item.src,box);
    updateDivider();
  }
  $('scale').textContent=box.width+' × '+box.height+' px';
  const pxScale=Math.min(photo.clientWidth/box.width,photo.clientHeight/box.height);
  const bar=[1000,500,250,100,50,25,10,5,1].find(n=>n*pxScale<=photo.clientWidth*.23);
  $('ruler').hidden=!bar || bar*pxScale<43 || comparing;
  if(bar){
    $('ruler').style.width=bar*pxScale+'px';
    $('ruler').textContent=bar+' px';
  }
  $('zoom').querySelector('span').textContent=full?'Fit flake':'Full image';
  $('zoom').querySelector('use').setAttribute('href',full?'#collapse':'#expand');
  $('zoom').setAttribute('aria-pressed',String(full));
  photo.setAttribute('aria-label', ($('sample').selectedOptions[0]?.textContent||'Flake')+
    ', '+(full?'whole image':'flake detail')+', '+($('overlay').checked?'outline and band shown':'no overlay')+
    (comparing?', original on left and adjusted on right':''));
}

// Generate small, local previews from the selected image, including private imports.
function previewModes(){
  const {w,h,src,reg,ref}=item;
  const edge=Math.max(reg.right-reg.left+1,reg.bottom-reg.top+1);
  const side=Math.min(w,h,Math.ceil(edge*1.36));
  const x=Math.min(w-side,Math.max(0,Math.floor((reg.left+reg.right-side)/2)));
  const y=Math.min(h-side,Math.max(0,Math.floor((reg.top+reg.bottom-side)/2)));
  const thumb=document.createElement('canvas');
  thumb.width=thumb.height=100;
  const ctx=thumb.getContext('2d');
  const source=document.createElement('canvas');
  source.width=w;source.height=h;
  source.getContext('2d').putImageData(new ImageData(src,w,h),0,0);
  ctx.drawImage(source,x,y,side,side,0,0,100,100);
  const data=ctx.getImageData(0,0,100,100).data;
  $('samplePreview').getContext('2d').drawImage(thumb,0,9,100,82,0,0,78,64);
  for(const button of buttons){
    const key=button.dataset.mode;
    const sample=change(data,100,100,key,modes[key].preview,ref.seed);
    button.querySelector('canvas').getContext('2d').putImageData(new ImageData(sample,100,100),0,0);
  }
}
function plot(row){
  for(const [id,suffix] of [['accuracy',''],['flips','_flip']]){
    const target=$(id);
    if(!target.childElementCount){
      for(const [label,style] of [['Raw colour','raw'],['Local contrast','relative']]){
        const bar=document.createElement('div');
        bar.className='bar';
        bar.innerHTML='<span>'+label+'</span><meter class="'+style+'" aria-label="'+label+'" min="0" max="100"></meter><b></b>';
        target.append(bar);
      }
    }
    ['colour','contrast'].forEach((key,i)=>{
      const bar=target.children[i], percentage=(100*row[key+suffix]).toFixed(1);
      bar.querySelector('meter').value=Number(percentage);
      bar.querySelector('b').textContent=percentage+'%';
    });
  }
  const setting=row.condition==='original'?'Original images':modes[mode].title+' at '+modes[mode].unit(row.level);
  $('explain').textContent='GrapheneM · '+row.n+' labelled regions from '+row.runs+' runs · '+setting;
}
function tick(){
  const option=modes[mode],index=Number($('level').value),level=option.levels[index];
  $('value').textContent=option.unit(level);
  $('level').setAttribute('aria-valuetext',option.unit(level));
  $('track').firstElementChild.style.width=(index/(option.levels.length-1))*100+'%';
  [...$('ticks').children].forEach((btn,i)=>btn.setAttribute('aria-pressed',String(i===index)));
  return {level,original:index===option.start};
}
function measurements(m){
  const tbody=['colour','substrate','contrast'].map((key,i)=>{
    const label=['Flake mean','Band median','Contrast'][i];
    return '<tr><th scope="row">'+label+'</th>'+m[key].map(n=>'<td data-number>'+n.toFixed(i===2?4:2)+'</td>').join('')+'</tr>';
  }).join('');
  $('features').innerHTML='<table><thead><tr><th scope="col">Current image</th><th scope="col">Red</th><th scope="col">Green</th><th scope="col">Blue</th></tr></thead><tbody>'+tbody+'</tbody></table>';
}
function explain(m,original){
  const {base,ref}=item;
  const changed=['Raw colour','Local contrast'].filter((_,i)=>[m.raw!==base.raw,m.relative!==base.relative][i]);
  const hint={
    brightness:'Try 60% brightness. Do both estimates stay the same?',
    noise:'Increase the noise to test whether the estimates change.',
    blur:'Increase the blur to soften the edges of this flake.'
  };
  let note=changed.length===2?'Both estimates changed.':changed.length?changed[0]+' changed its estimate.':'Neither estimate changed.';
  if(original) note=comparing?'Both sides show the original. Move the slider to adjust the right side.':hint[mode];
  if(!ref.label) note+=' Accuracy needs a reference label.';
  else if(!original){
    const matches=Number(m.raw===ref.label)+Number(m.relative===ref.label);
    note+=' '+['Neither matches the reference.',(m.raw===ref.label?'Raw colour':'Local contrast')+' matches the reference.','Both match the reference.'][matches];
  }
  $('note').textContent=note;
}
function render(){
  if(!item)return;
  const {level,original}=tick();
  const {src,w,h,reg,ref,base}=item;
  item.edited=original?src:change(src,w,h,mode,level,ref.seed);
  draw();
  plot(stats.find(r=>original?r.condition==='original':r.condition===mode&&r.level===level));
  $('count').textContent=reg.count.toLocaleString('en-GB')+' flake pixels · '+reg.band.toLocaleString('en-GB')+' background pixels'+(mode==='noise'?' · Seed '+ref.seed:'');
  let m;
  try{m=original?base:measure(item.edited,reg,models);}
  catch(e){
    $('note').textContent=$('features').textContent=e.message;
    for(const key of ['raw','relative']){
      $(key).textContent='–';$(key).classList.remove('changed');
    }
    return;
  }
  for(const key of ['raw','relative']){
    if($(key+'0').textContent!==base[key]+'L') $(key+'0').textContent=base[key]+'L';
    if($(key).textContent!==m[key]+'L') $(key).textContent=m[key]+'L';
    $(key).classList.toggle('changed',m[key]!==base[key]);
  }
  explain(m,original);
  measurements(m);
}
function selectMode(name){
  mode=name;
  const {title,start,levels,unit}=modes[mode];
  buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===name)));
  $('levelLabel').textContent=title;
  $('level').setAttribute('aria-label',title);
  $('level').max=levels.length-1;
  $('level').value=start;
  $('ticks').replaceChildren(...levels.map((value,i)=>{
    const button=document.createElement('button');
    button.textContent=mode==='noise'?value:unit(value);
    button.setAttribute('aria-label',title+' '+unit(value));
    button.onclick=()=>{$('level').value=i;render();};
    return button;
  }));
  render();
}
function reset(){
  full=false; comparing=false; centreDivider=true; $('wipe').value=50;
  $('overlay').checked=true;
  selectMode('brightness');
}

async function pixels(file){
  const b=await createImageBitmap(file,{colorSpaceConversion:'none',imageOrientation:'none'});
  const w=b.width,h=b.height;
  if(w*h>5000000){b.close();throw Error('Please use an image of at most 5 million pixels.');}
  const c=document.createElement('canvas');c.width=w;c.height=h;
  const ctx=c.getContext('2d');ctx.drawImage(b,0,0);b.close();
  return ctx.getImageData(0,0,w,h);
}
function ready(on){
  for(const id of ['sample','previous','next','open']) $(id).disabled=!on;
  const busy=!on || !item;
  for(const id of ['compare','zoom','overlay','reset','level']) $(id).disabled=busy;
  [...buttons,...$('ticks').children].forEach(btn=>btn.disabled=busy);
  $('loading').hidden=on;
}
async function load(ref,image,mask,id){
  const [a,b]=await Promise.all([pixels(image),pixels(mask)]);
  if(id!==revision) return;
  const {width:w,height:h,data:src}=a;
  if(w!==b.width||h!==b.height)throw Error('Image and mask dimensions differ. Use two matching files.');
  const reg=regions(b.data,w,h),base=measure(src,reg,models);
  item={ref,w,h,src,reg,base};
  $('imported')?.remove();
  if(!ref.stem){
    const option=new Option('Local image','local');option.id='imported';$('sample').add(option);
  }
  $('sample').value=ref.stem||'local';
  $('ref').textContent=ref.label?'Reference · '+ref.label+(ref.label===1?' layer':' layers'):'Unlabelled';
  $('error').textContent='';
  $('downloads').replaceChildren();
  if(ref.stem){
    for(const [label,suffix] of [['Image PNG',''],['Mask PNG','-mask']]){
      const a=document.createElement('a');
      a.href='assets/'+ref.stem+suffix+'.png';a.download='';a.textContent=label;
      $('downloads').append(a);
    }
  }
  previewModes();
  reset();
}
async function file(path){
  const r=await fetch('assets/'+path);
  if(!r.ok) throw Error('Could not load '+path);
  return r;
}
async function choose(stem){
  const ref=cases.find(c=>c.stem===stem);
  if(!ref)return;
  const focused=document.activeElement;
  const id=++revision;
  ready(false);
  try{
    const files=await Promise.all(['.png','-mask.png'].map(async ext=>(await file(ref.stem+ext)).blob()));
    await load(ref,...files,id);
  }catch(e){
    if(id!==revision)return;
    $('error').textContent=e.message+' Try another example or reload the page.';
    $('sample').value=item?.ref.stem||(item?'local':stem);
  }finally{
    if(id===revision){
      ready(true);
      if(focused?.closest('.tools') && document.activeElement===document.body)focused.focus({preventScroll:true});
    }
  }
}
function step(delta){
  const index=cases.findIndex(c=>c.stem===item?.ref.stem);
  const next=index<0?(delta>0?0:cases.length-1):(index+delta+cases.length)%cases.length;
  choose(cases[next].stem);
}
$('previous').onclick=()=>step(-1);
$('next').onclick=()=>step(1);
$('sample').onchange=()=>choose($('sample').value);
$('zoom').onclick=()=>{full=!full;centreDivider=true;draw();};
$('overlay').onchange=draw;
$('compare').onclick=()=>{
  comparing=!comparing;
  draw();
  if(Number($('level').value)===modes[mode].start) explain(item.base,true);
};
$('wipe').oninput=updateDivider;
$('reset').onclick=reset;
$('level').oninput=render;
buttons.forEach(b=>b.onclick=()=>selectMode(b.dataset.mode));
new ResizeObserver(()=>draw()).observe($('photo').parentElement);

$('open').onclick=()=>{$('problem').textContent='';$('importer').showModal();};
$('close').onclick=()=>$('importer').close();
$('importer').onclose=()=>{
  if($('analyse').disabled){revision++;$('analyse').disabled=false;}
  $('open').focus({preventScroll:true});
};
$('files').onsubmit=async e=>{
  e.preventDefault();
  if($('analyse').disabled)return;
  const id=++revision;
  $('analyse').disabled=true;
  $('problem').textContent='';
  try{
    const im=$('imageFile').files[0],mask=$('maskFile').files[0];
    if(!['image/png','image/jpeg'].includes(im.type)||mask.type!=='image/png')throw Error('Choose a PNG or JPEG image and a PNG mask.');
    await load({seed:1},im,mask,id);
    if(id===revision){ready(true);$('importer').close();$('files').reset();}
  }catch(err){
    if(id===revision)$('problem').textContent=err.message;
  }finally{if(id===revision)$('analyse').disabled=false;}
};
function navigated(){
  const results=location.hash==='#results';
  for(const anchor of document.querySelectorAll('nav a')){
    if((anchor.hash==='#results')===results)anchor.setAttribute('aria-current','location');
    else anchor.removeAttribute('aria-current');
  }
  if(location.hash.startsWith('#test-') && cases)choose(location.hash.slice(1));
}
window.addEventListener('hashchange',navigated);
ready(false);
navigated();
try{
  [models,cases,stats]=await Promise.all(['models','cases','summary'].map(async n=>(await file(n+'.json')).json()));
  $('sample').replaceChildren(...cases.map(r=>new Option('GrapheneM · Test '+r.id,r.stem)));
  const requested=cases.find(c=>c.stem===location.hash.substring(1));
  await choose((requested||cases[0]).stem);
}catch(e){$('loading').textContent='Unable to load examples.';$('error').textContent=e.message+' Reload to try again.';}
