import { normalise, recordText, electionYear, filterRecords, orderRaces } from './model.mjs';
const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
let index, group, records = [], place = '', visible = 30, request = 0;
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function button(parent, text, click, pressed) {
  const b = el('button', text);
  b.type = 'button';
  if (pressed !== undefined) b.setAttribute('aria-pressed',String(pressed));
  b.onclick = click;
  parent.append(b);
}
function chart(record) {
  const box = el('div');
  const peak = Math.max(...record.candidates.map(c => c.votes ?? 0));
  const winners = record.candidates.filter(c=>c.elected);
  const others = record.candidates.filter(c=>!c.elected);
  if (winners.length && others.length && record.candidates.every(c=>Number.isInteger(c.votes))) {
    const gap = Math.min(...winners.map(c=>c.votes))-Math.max(...others.map(c=>c.votes));
    if (gap>=0) box.append(el('strong',winners.length===1 ?
      winners[0].name+' won by '+gap.toLocaleString('en-CA')+' votes.' :
      'The last seat was decided by '+gap.toLocaleString('en-CA')+' votes.'));
  }
  box.append(el('p','Votes per candidate · longest bar is the highest count in this race.'));
  const list = el('ul', '', 'tally');
  for (const c of record.candidates) {
    const line = el('li','',c.elected?'won':'');
    const total = c.acclaimed ? 'Acclaimed' : c.votes?.toLocaleString('en-CA') ?? 'Unavailable';
    line.append(el('span',c.name),el('b',total));
    if (c.elected || c.party) line.append(el('small',[c.elected?'✓ Elected':'',c.party].filter(Boolean).join(' · ')));
    if (peak && c.votes != null && !c.acclaimed) {
      const bar = el('div','','bar');
      bar.style.width = (100*c.votes/peak)+'%';
      line.append(bar);
    }
    list.append(line);
  }
  box.append(list);
  return box;
}
function render() {
  if (!group) return;
  const year = $('year').value, query = $('query').value;
  const matched = filterRecords(records,query,year,place);
  $('results').replaceChildren();
  for (const record of matched.slice(0,visible)) {
    const card = el('article','','record');
    card.append(el('h3',record.t),el('p',record.s));
    if (record.candidates) card.append(chart(record));
    const dl = el('dl');
    for (const [key,value] of record.d || []) {
      if (record.candidates && ['Candidates','Elected'].includes(key)) continue;
      dl.append(el('dt',key),el('dd',value));
    }
    card.append(dl);
    try {
      const url = new URL(record.l);
      if (url.protocol === 'https:') {
        const a = el('a',record.l===index.source?'National archive':'Official municipal results');
        a.href = url.href;
        card.append(a);
      }
    } catch { /* Omit invalid source links. */ }
    $('results').append(card);
  }
  const n=matched.length;
  $('status').textContent = n.toLocaleString('en-CA')+' matching record'+(n===1?'':'s')+' in '+(place||group.name)+
    (n?' · One card per race. Showing '+Math.min(n,visible)+'.':' · Try another saved year or clear the filters. A missing result does not tell us whether an election took place.');
  $('more').hidden = n<=visible;
  const share = new URLSearchParams({area:group.code});
  if (year) share.set('year',year);
  if (place) share.set('place',place);
  if (query) share.set('q',query);
  $('share').href='?'+share;
  $('share').hidden=false;
}
function clear() {
  request++;
  group=null;
  $('results').replaceChildren();
  $('jurisdiction').replaceChildren();
  $('year').replaceChildren(new Option('All saved years',''));
  $('share').hidden=$('more').hidden=true;
  $('hint').textContent='Years vary by place. Missing years have no saved results here.';
}
async function load(g,filters={}) {
  clear();
  const ticket=request;
  $('suggest').replaceChildren();
  $('group').value=g.name;
  const yearToken=(filters.q||'').match(/(?:^|\s)(\d{4})(?=\s|$)/);
  if(yearToken && !filters.year)filters={...filters,year:yearToken[1],q:filters.q.replace(yearToken[0],' ').trim()};
  $('query').value=filters.q||'';
  $('status').textContent='Loading '+g.name+'…';
  try {
    const response=await fetch(new URL('./data/'+g.file,import.meta.url));
    if (!response.ok) throw Error('Unavailable');
    const data=await response.json();
    if(ticket!==request)return;
    records=data.map(r=>({...r,_search:recordText(r)})).sort(orderRaces);
    const years=[...new Set(records.map(electionYear).filter(Boolean))];
    for(const y of years) $('year').add(new Option(y,y));
    if(filters.year && !years.includes(filters.year)) $('year').add(new Option(filters.year+' · no records',filters.year));
    $('year').value=filters.year||'';
    group=g;
    place=g.places?.includes(filters.place)?filters.place:'';
    if(g.places?.length>1) {
      const choices=['',...g.places];
      for(const p of choices) button($('jurisdiction'),p||'Both municipalities',()=>{
        place=p;
        [...$('jurisdiction').children].forEach((b,i)=>b.setAttribute('aria-pressed',String(choices[i]===p)));
        visible=30;
        render();
      },p===place);
    }
    const local=[...new Set(records.filter(r=>r.l!==index.source).map(electionYear))];
    $('hint').textContent='Latest saved year here: '+years[0]+'. '+(local.length?
      g.places.join(' and ')+' hold separate elections. Municipal returns add selected races in '+local.sort().join(' and ')+'.':
      'The national archive has gaps and some municipalities have newer results on their own websites.')+
      ' We check the national edition monthly. Local additions are reviewed separately.';
    visible=30;
    render();
  } catch {
    if(ticket===request){clear();$('status').textContent='Could not load '+g.name+'. Choose the place again to retry.';}
  }
}
$('group').addEventListener('input',()=>{
  if(!index)return;
  clear();
  $('suggest').replaceChildren();
  const term=normalise($('group').value.trim());
  const exact=index.groups.find(g=>[g.name,g.code].some(v=>normalise(v)===term));
  if(exact){load(exact);return;}
  const named=index.groups.filter(g=>normalise(g.name.slice(0,-4))===term);
  if (named.length===1)button($('suggest'),'Open '+named[0].name,()=>load(named[0]));
  const choices=term?index.groups.filter(g=>normalise(g.name).includes(term)||g.places?.some(p=>normalise(p).includes(term))):[];
  $('status').textContent=choices.length?'Choose a matching place above.':'Type a municipality and choose a suggestion.';
  for(const g of choices.slice(0,8))if(named.length!==1 || g!==named[0])button($('suggest'),g.name,()=>load(g));
  if(choices.length===1 && choices[0].places?.length>1) {
    for(const p of choices[0].places)button($('suggest'),p,()=>load(choices[0],{place:p}));
  }
});
$('group').onkeydown=e=>{
  if(e.key==='Enter' && !group) {
    const choices=$('suggest').querySelectorAll('button');
    if(choices.length===1 || choices[0]?.textContent.startsWith('Open '))choices[0].click();
  }
};
$('year').onchange=()=>{
  $('query').value=$('query').value.replace(/\b\d{4}\b/g,'').trim();
  visible=30;
  render();
};
$('query').oninput=()=>{
  if(/\b\d{4}\b/.test($('query').value))$('year').value='';
  visible=30;
  render();
};
$('more').onclick=()=>{visible+=30;render();};
$('reset').onclick=()=>{ $('year').value=$('query').value='';visible=30;render(); };
try {
  const get=async file=>(await fetch(new URL(file,import.meta.url))).json();
  const [config,catalogue]=await Promise.all([get('./config.json'),get('./data/index.json')]);
  index=catalogue;
  $('source-note').textContent=config.source_note;
  $('credit').textContent=config.credit;
  $('edition').textContent=index.count.toLocaleString('en-CA')+' races across both sources. '+index.edition+
    (index.retrieved?' · National edition checked '+index.retrieved:'')+'. Local additions cover '+index.local_places.join(' and ')+' in selected years ('+index.local_years.join(', ')+').';
  $('source').href=index.source;
  document.querySelector('label[for="group"]').textContent=config.label;
  document.querySelector('label[for="query"]').textContent=config.search;
  for(const g of index.groups)$('group-options').append(new Option(g.name,g.name));
  for(const [title,url] of config.related){const a=el('a',title);a.href=url;$('related').append(a);}
  const initial=index.groups.find(g=>g.code===(params.get('area')||config.default_group));
  if(initial)await load(initial,['q','year','area','place'].some(k=>params.has(k))?Object.fromEntries(params):
    {q:config.default_query,year:config.default_year});
  else $('status').textContent='This place is unavailable. Choose another municipality.';
} catch {
  $('status').textContent='The data catalogue could not be loaded. Reload the page to try again.';
}
