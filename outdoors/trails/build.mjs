import {readFileSync, writeFileSync} from 'node:fs';
const read = (name,encoding='utf8')=>readFileSync(new URL(name,import.meta.url),encoding);
const data = {
  settings:read('settings.json'), sources:read('sources.json'),
  sample:read('sample.geojson'), relief:read('relief.webp','base64'),
  core:read('core.js'), app:read('app.js')
};
const page=read('view.html').replace(/@@(\w+)@@/g,(_,key)=>data[key].replace(/<\/script/gi, '<\\/script'));
writeFileSync(new URL('index.html',import.meta.url),page);
