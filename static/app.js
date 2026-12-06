const schemas = JSON.parse(document.querySelector('#schemas').textContent);
const token = document.querySelector('meta[name=csrf-token]').content;
let resource = 'facilities', editing = null;
const status = document.querySelector('#status');
async function api(path, method = 'GET', data) {
  const response = await fetch(path, {method, headers: {'Content-Type':'application/json', 'X-CSRF-Token':token}, body: data === undefined ? undefined : JSON.stringify(data)});
  const payload = await response.json();
  if (response.status === 401) { location.assign('/login'); throw new Error('Please sign in.'); }
  if (!response.ok) throw new Error(payload.error || 'Request failed.');
  return payload;
}
function reset() {
  editing = null;
  document.querySelector('#editor').reset();
  document.querySelector('#save').textContent = 'Add record';
  document.querySelector('#cancel').hidden = true;
}
async function load() {
  try {
    const data = await api(`/api/${resource}`);
    const fields = Object.keys(schemas[resource][1]);
    const head = document.createElement('tr');
    for (const name of ['id', ...fields, 'actions']) {
      const th = document.createElement('th'); th.textContent = name.replaceAll('_',' '); head.append(th);
    }
    document.querySelector('#head').replaceChildren(head);
    const rows = document.querySelector('#rows'); rows.replaceChildren();
    for (const record of data) {
      const row = document.createElement('tr');
      for (const field of ['id', ...fields]) { const td=document.createElement('td'); td.textContent=record[field]; row.append(td); }
      const actions=document.createElement('td');
      const edit=document.createElement('button'); edit.textContent='Edit'; edit.type='button';
      edit.onclick=()=>{editing=record.id; for(const field of fields) document.getElementById(field).value=record[field]; document.querySelector('#save').textContent='Save changes'; document.querySelector('#cancel').hidden=false;};
      const remove=document.createElement('button'); remove.textContent='Delete'; remove.type='button';
      remove.onclick=async()=>{if(!confirm('Delete this record?'))return; try{await api(`/api/${resource}/${record.id}`,'DELETE');reset();await load();status.textContent='Record deleted.';}catch(e){status.textContent=e.message;}};
      actions.append(edit,remove);row.append(actions);rows.append(row);
    }
    if (!data.length) status.textContent='No records yet.';
  } catch(e) {status.textContent=e.message;}
}
function select(next) {
  resource=next; reset();status.textContent='';
  document.querySelector('#title').textContent=resource[0].toUpperCase()+resource.slice(1);
  const fields=document.querySelector('#fields');fields.replaceChildren();
  for(const [name,kind] of Object.entries(schemas[resource][1])) {
    const label=document.createElement('label');label.textContent=name.replaceAll('_',' ');
    const input=document.createElement('input');input.id=name;input.required=true;input.type=kind==='text'?'text':'number';
    if(kind==='text')input.maxLength=100;else{input.min=kind==='age'?0:1;input.step=1;if(kind==='age')input.max=18;}
    label.append(input);fields.append(label);
  }
  load();
}
document.querySelectorAll('[data-resource]').forEach(button=>button.onclick=()=>select(button.dataset.resource));
document.querySelector('#cancel').onclick=reset;
document.querySelector('#editor').onsubmit=async event=>{event.preventDefault();const data={};for(const [name,kind] of Object.entries(schemas[resource][1])){const value=document.getElementById(name).value;data[name]=kind==='text'?value:Number(value);}try{await api(`/api/${resource}${editing===null?'':'/'+editing}`,editing===null?'POST':'PUT',data);reset();await load();status.textContent='Record saved.';}catch(e){status.textContent=e.message;}};
document.querySelector('#logout').onclick=async()=>{try{await api('/logout','POST',{});location.assign('/login');}catch(e){status.textContent=e.message;}};
select('facilities');
