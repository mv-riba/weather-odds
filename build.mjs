import {mkdir,writeFile,cp} from 'node:fs/promises';
const CITIES=[['botosani',47.75,26.67],['london',51.51,-0.13],['riga',56.95,24.11],['berlin',52.52,13.41],['helsinki',60.17,24.94],['bucharest',44.43,26.1],['jyvaskyla',62.24,25.75]];
const VARS='temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum,sunshine_duration,daylight_duration';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function get(u){
  const r=await fetch(u,{signal:AbortSignal.timeout(60000)});
  if(!r.ok)throw new Error(r.status+' '+(await r.text()).slice(0,150));
  return r.json();
}
await mkdir('public/data',{recursive:true});
for(const [id,lat,lon] of CITIES){
  let data;
  try{data=await get(`https://weather-odds.vercel.app/data/${id}.json`);console.log(id,'reused')}catch{}
  for(let i=1;!data&&i<=3;i++){
    try{
      data=(await get(`https://archive-api.open-meteo.com/v1/archive?latitude=${lat}&longitude=${lon}&start_date=1996-01-01&end_date=2025-12-31&daily=${VARS}&timezone=auto`)).daily;
      console.log(id,'downloaded',data.time.length,'days');
    }catch(e){console.log(id,"attempt",i,"failed:",e.message);await sleep(80000)}
  }
  if(data)await writeFile(`public/data/${id}.json`,JSON.stringify(data));
  else console.log(id,'NOT SAVED');
}
await cp('data','public/cities',{recursive:true}).catch(()=>console.log('no city data yet'));
