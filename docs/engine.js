// All analysis uses original-resolution pixels. The canvas view is only a crop.
export function regions(mask, width, height) {
  const n = width * height, stride = width + 1;
  const sums = new Uint32Array(stride * (height + 1));
  let count = 0, left = width, top = height, right = 0, bottom = 0;
  for (let y = 0; y < height; y++) {
    let row = 0;
    for (let x = 0; x < width; x++) {
      const v = mask[(y*width+x)*4];
      if (v !== 0 && v !== 255 || mask[(y*width+x)*4+1] !== v ||
          mask[(y*width+x)*4+2] !== v || mask[(y*width+x)*4+3] !== 255)
        throw Error('Use a black-and-white PNG mask with no grey or transparent pixels.');
      if (v) {
        row++; count++;
        left = Math.min(left,x); right = Math.max(right,x);
        top = Math.min(top,y); bottom = Math.max(bottom,y);
      }
      sums[(y+1)*stride+x+1] = row + sums[y*stride+x+1];
    }
  }
  if (!count) throw Error('The mask is empty. Mark one flake in white on a black background.');
  function occupied(x,y,r) {
    const a=Math.max(0,x-r), b=Math.min(width,x+r+1);
    const c=stride*Math.max(0,y-r), d=stride*Math.min(height,y+r+1);
    return sums[d+b]-sums[c+b]-sums[d+a]+sums[c+a];
  }
  const area = new Uint8Array(n);
  let band=0;
  for(let y=Math.max(0,top-10);y<=Math.min(height-1,bottom+10);y++){
    for(let x=Math.max(0,left-10);x<=Math.min(width-1,right+10);x++){
      const i=y*width+x;
      if(mask[4*i]) area[i] = occupied(x,y,1)<9 ? 3 : 1;
      else if(!occupied(x,y,2)&&occupied(x,y,10)) {area[i]=2; band++;}
    }
  }
  if(band<100) throw Error('Too little surrounding surface. Use an image with more background.');
  return {area, count, band, left, top, right, bottom};
}
function uniform(i) {
  let x=Math.imul(i^(i>>>16),0x7feb352d);
  x=Math.imul(x^(x>>>15),0x846ca68b);
  return (((x^(x>>>16))>>>0)+0.5)/4294967296;
}
function normal(i,seed) {
  const j=(i*2)^Math.imul(seed,2654435761);
  return Math.sqrt(-2*Math.log(uniform(j)))*Math.cos(2*Math.PI*uniform(j+1));
}
export function change(src,w,h,kind,level,seed) {
  if(kind==='original'||level===(kind==='brightness'?1:0)) return src;
  const dst=new Uint8ClampedArray(src);
  if(kind==='blur') {
    const r=Math.round(level*4);
    const weights=Array.from({length:2*r+1},(_,i)=>Math.exp(-0.5*((i-r)/level)**2));
    const total=weights.reduce((a,b)=>a+b);
    const k=weights.map(v=>v/total);
    const temp=new Float64Array(w*h*3);
    for(let y=0;y<h;y++) for(let x=0;x<w;x++) {
      const i=y*w+x;
      for(let d=-r;d<=r;d++){
        const j=(Math.max(0,Math.min(h-1,y+d))*w+x)*4;
        for(let c=0;c<3;c++)temp[i*3+c]+=src[j+c]*k[d+r];
      }
    }
    for(let y=0;y<h;y++) for(let x=0;x<w;x++) for(let c=0;c<3;c++) {
      let v=0;
      for(let d=-r;d<=r;d++)v+=temp[(y*w+Math.max(0,Math.min(w-1,x+d)))*3+c]*k[d+r];
      dst[(y*w+x)*4+c]=Math.round(v);
    }
  } else {
    for(let i=0;i<w*h;i++) for(let c=0;c<3;c++){
      const v=src[i*4+c];
      dst[i*4+c]=Math.round(kind==='brightness'?v*level:v+normal(i*3+c,seed)*level);
    }
  }
  return dst;
}
function median(counts,n) {
  let a=0,b=0,acc=0;
  for(let i=0;i<256;i++) {
    acc+=counts[i];
    if(acc<=(n-1)/2)a=i+1;
    if(acc<=n/2)b=i+1;
  }
  return (a+b)/2;
}
export function measure(data,{area,count,band},models) {
  const sums=[0,0,0], hist=sums.map(()=>new Uint32Array(256));
  for(let i=0;i<area.length;i++){
    if(!area[i])continue;
    for(let c=0;c<3;c++){
      const v=data[4*i+c];
      if(area[i]===2)hist[c][v]++;
      else sums[c]+=v;
    }
  }
  const colour=sums.map(x=>x/count), substrate=hist.map(h=>median(h,band));
  if(substrate.includes(0))throw Error('A background channel is zero. Contrast is undefined.');
  const contrast=substrate.map((v,c)=>(v-colour[c])/v);
  function predict(model,features) {
    const z=features.map((x,i)=>(x-model.mean[i])/model.scale[i]);
    const scores=model.weights.map((row,j)=>row.reduce((s,w,i)=>s+w*z[i],model.bias[j]));
    return model.classes[scores.indexOf(Math.max(...scores))];
  }
  return {colour,substrate,contrast,raw:predict(models.colour,colour),relative:predict(models.contrast,contrast)};
}
