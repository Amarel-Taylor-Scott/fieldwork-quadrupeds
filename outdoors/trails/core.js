/* A pure geometry kernel. Browser imports also use the platform XML parser. */
function geometry(config) {
  const G = config.geodesy, rad = Math.PI / G.semicircle;
  const clamp = (x,a,b) => Math.max(a,Math.min(x,b));
  const wrap = v => v - G.circle * Math.floor((v + G.semicircle)/G.circle);
  const clean = x => String(x ?? '').normalize('NFKC').replace(/[\p{Cc}\p{Cf}]/gu,'').trim();
  const lerp = (a,b,t) => a + (b-a)*t;
  function distance(a,b) {
    const h = Math.sin((a.lat-b.lat)*rad/2)**2 +
      Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin(wrap(a.lon-b.lon)*rad/2)**2;
    return 2 * G.meanRadius * Math.asin(Math.min(1,Math.sqrt(h)));
  }
  function line(coords,name,source) {
    if (!Array.isArray(coords) || coords.length < 2) throw Error('Each line needs at least two positions.');
    const points = [];
    let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity,lo=Infinity,hi=-Infinity;
    for (const tuple of coords) {
      if (!Array.isArray(tuple)) throw Error('Invalid coordinate pair.');
      const [lon,lat,z] = tuple;
      if (![lon,lat].every(Number.isFinite) || Math.abs(lon)>G.semicircle || Math.abs(lat)>G.maxLatitude)
        throw Error('Use longitude and latitude in degrees, within the Web Mercator map.');
      if (z!=null && !Number.isFinite(z)) throw Error('Elevation must be in meters.');
      const prev = points.at(-1);
      const x = prev ? prev.x + G.mercatorRadius*rad*wrap(lon-prev.lon) : G.mercatorRadius*rad*lon;
      const y = G.mercatorRadius * Math.asinh(Math.tan(rad*lat));
      const d = prev ? distance(prev,{lat,lon}) : 0;
      if (prev && !d) continue;
      const s = prev ? prev.s+d : 0;
      points.push({x,y,s,lat,lon,z});
      minX=Math.min(minX,x); maxX=Math.max(maxX,x);
      minY=Math.min(minY,y); maxY=Math.max(maxY,y);
      if (z!=null) {lo=Math.min(lo,z);hi=Math.max(hi,z);}
    }
    if (points.length<2) throw Error('A line needs at least two distinct positions.');
    return {points,name:clean(name),source,total:points.at(-1).s,
      hasZ:points.every(p=>p.z!=null),lo,hi,minX,minY,maxX,maxY};
  }
  function parseGeoJSON(doc,filename,archive=false) {
    if (doc?.crs && !/(?:4326|CRS84)$/i.test(doc.crs?.properties?.name))
      throw Error('Reproject the file to WGS84 longitude and latitude first.');
    const output=[];
    function collect(g,p={}) {
      if (!g) return;
      if (g.type==='FeatureCollection') return g.features.forEach(f=>collect(f));
      if (g.type==='Feature') return collect(g.geometry,g.properties||{});
      if (g.type==='GeometryCollection') return g.geometries.forEach(f=>collect(f,p));
      if (!['LineString','MultiLineString'].includes(g.type)) return;
      const parts=g.type==='LineString'?[g.coordinates]:g.coordinates;
      for (const [index,coordinates] of parts.entries()) {
        const name = clean(p.name || p.NAME || p.TRLNAME) || clean(filename);
        const label = parts.length>1 ? name+' · '+(index+1) : name;
        const data = archive ? coordinates.map(([x,y],i)=>[x,y,p.terrain_m[i]]) : coordinates;
        output.push(line(data,label,archive ? p.source_id : null));
      }
    }
    collect(doc);
    if (!output.length) throw Error('No GeoJSON lines found. Choose a LineString or MultiLineString.');
    return output;
  }
  function parseFile(text,filename) {
    text=text.trim();
    if (!text.startsWith('<')) {
      let doc;
      try { doc=JSON.parse(text); } catch {throw Error('Choose a valid GeoJSON or GPX file.');}
      return parseGeoJSON(doc,filename);
    }
    if (/<!DOCTYPE|<!ENTITY/i.test(text)) throw Error('GPX files with document definitions are unsupported.');
    const xml = new DOMParser().parseFromString(text,'application/xml');
    if (xml.documentElement.localName!=='gpx' || xml.getElementsByTagName('parsererror').length)
      throw Error('Choose a valid GPX file.');
    const children = (el,key) => Array.from(el.children).filter(n=>n.localName===key);
    const field = (el,key) => children(el,key)[0]?.textContent?.trim();
    const value = s => s?.trim() ? Number(s) : NaN;
    const output=[];
    for (const parent of xml.documentElement.children) {
      const track = parent.localName==='trk';
      if (!track && parent.localName!=='rte') continue;
      const parts=track ? children(parent,'trkseg'):[parent];
      for (const [index,segment] of parts.entries()) {
        const coords = children(segment,track?'trkpt':'rtept').map(el=>{
          const z=field(el,'ele');
          return [value(el.getAttribute('lon')),value(el.getAttribute('lat')),z ? value(z) : undefined];
        });
        const name=field(parent,'name') || filename;
        output.push(line(coords,parts.length>1 ? name+' · '+(index+1) : name));
      }
    }
    if (!output.length) throw Error('GPX needs a track or a route.');
    return output;
  }
  function sample(track,fraction) {
    const {total,points:P,hasZ}=track;
    const s = total*clamp(fraction,0,1);
    let i=0, j=P.length-1;
    while (j-i>1) {
      const m=Math.floor((i+j)/2);
      if (P[m].s<s) i=m; else j=m;
    }
    const a=P[i], b=P[j], t=(s-a.s)/(b.s-a.s);
    return {x:lerp(a.x,b.x,t),y:lerp(a.y,b.y,t),s,lat:lerp(a.lat,b.lat,t),
      lon:wrap(a.lon+t*wrap(b.lon-a.lon)),z:hasZ?lerp(a.z,b.z,t):null,index:i};
  }
  function fit(track,w,h) {
    const pad=Math.min(config.frame.maxPadding,Math.min(w,h)*config.frame.padding);
    return Math.min((w-2*pad)/(track.maxX-track.minX),(h-2*pad)/(track.maxY-track.minY));
  }
  function offset(p,a,b) {
    const x=b.x-a.x, y=b.y-a.y, square=x*x+y*y;
    const t = square ? clamp(((p.x-a.x)*x+(p.y-a.y)*y)/square,0,1) : 0;
    return Math.hypot(p.x-(a.x+x*t),p.y-(a.y+y*t));
  }
  function simplify(P,tolerance) {
    const pairs=[[0,P.length-1]], indices=[0];
    while (pairs.length) {
      const [i,j]=pairs.pop();
      let best=tolerance, k=i;
      for(let n=i+1;n<j;n++){
        const d=offset(P[n],P[i],P[j]);
        if (d>best) { k=n; best=d; }
      }
      if (k===i) indices.push(j);
      else pairs.push([k,j],[i,k]);
    }
    return indices;
  }
  function evaluate(track,scale,indices) {
    const {points:P,total}=track;
    let error=0,length=0;
    for(let n=1;n<indices.length;n++){
      const i=indices[n-1], j=indices[n];
      length+=distance(P[i],P[j]);
      for(let k=i+1;k<j;k++) error=Math.max(error,offset(P[k],P[i],P[j]));
    }
    const errorPx=error*scale,loss=Math.max(0,1-length/total);
    return {count:indices.length,errorPx,loss,
      verified:errorPx<=config.bounds.maxErrorPx && loss<=config.bounds.maxLengthLoss};
  }
  // Refine the geometry until both independent bounds hold. No fixed pass count.
  function optimize(track,scale) {
    const trials=[];
    let px=config.bounds.maxErrorPx;
    for (;;) {
      const indices=px>0?simplify(track.points,px/scale):track.points.map((_,i)=>i);
      const result=evaluate(track,scale,indices);
      trials.push({px,...result});
      if(result.verified) return {indices,trials};
      if(!px) throw Error('Invalid simplification bounds.');
      px/=2;
    }
  }
  return {parseGeoJSON,parseFile,sample,fit,optimize,evaluate,line,distance,clamp,rad};
}
if (typeof module !== 'undefined') module.exports=geometry;
