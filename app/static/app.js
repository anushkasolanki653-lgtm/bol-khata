let customers = [];
const money = n => new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0}).format(Number(n)||0);
async function api(path, options={}) {
  const response = await fetch(path,{headers:{'Content-Type':'application/json'},...options});
  const data = await response.json().catch(()=>({detail:'Unexpected server response'}));
  if(!response.ok) throw new Error(data.detail || 'Something went wrong');
  return data;
}
function initials(name){return name.split(/\s+/).slice(0,2).map(x=>x[0]).join('').toUpperCase()}
function showToast(message){const el=document.getElementById('toast');el.textContent=message;el.classList.add('show');setTimeout(()=>el.classList.remove('show'),2600)}
function openModal(id){document.getElementById(id).classList.add('show')}
function closeModal(id){document.getElementById(id).classList.remove('show')}
function openCustomer(){openModal('customerModal');document.getElementById('customerName').focus()}
function openTransaction(customerId){populateCustomerSelect();openModal('transactionModal');if(customerId)document.getElementById('txCustomer').value=customerId}
async function loadDashboard(){
  try{
    const data=await api('/api/dashboard');customers=data.customers;
    document.getElementById('outstanding').textContent=money(data.outstanding);
    document.getElementById('credit').textContent=money(data.summary.credit);
    document.getElementById('payments').textContent=money(data.summary.payments);
    document.getElementById('customerCount').textContent=customers.length;
    renderCustomers();populateCustomerSelect();await loadTransactions();
  }catch(e){showToast(e.message)}
}
function renderCustomers(){
  const query=document.getElementById('search').value.toLowerCase();
  const filtered=customers.filter(c=>c.name.toLowerCase().includes(query)||(c.phone||'').includes(query));
  const target=document.getElementById('customerList');
  if(!filtered.length){target.innerHTML='<div class="empty">No customers found. Add your first customer.</div>';return}
  target.innerHTML=filtered.map(c=>`<div class="customer-row"><div class="avatar">${initials(escapeHtml(c.name))}</div><div class="customer-info"><strong>${escapeHtml(c.name)}</strong><small>${escapeHtml(c.phone||'No phone added')}</small></div><div class="balance">${money(c.balance)}<small>OUTSTANDING</small></div><button class="secondary" onclick="openTransaction(${c.id})">＋</button></div>`).join('');
}
function escapeHtml(value){return String(value).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]))}
function populateCustomerSelect(){const select=document.getElementById('txCustomer');const previous=select.value;select.innerHTML=customers.map(c=>`<option value="${c.id}">${escapeHtml(c.name)}</option>`).join('');if(previous)select.value=previous}
async function loadTransactions(){
  const rows=await api('/api/transactions');const body=document.getElementById('transactionList');
  if(!rows.length){body.innerHTML='<tr><td colspan="5" class="empty">No transactions yet.</td></tr>';return}
  body.innerHTML=rows.slice(0,8).map(t=>{const date=new Date(t.created_at).toLocaleDateString('en-IN',{day:'numeric',month:'short'});const credit=t.kind==='credit';return `<tr><td><strong>${escapeHtml(t.customer_name)}</strong></td><td>${escapeHtml(t.note|| (credit?'Udhaar given':'Payment received'))}</td><td>${date}</td><td><span class="type ${t.kind}">${credit?'UDHAAR':'PAYMENT'}</span></td><td class="right ${credit?'amount-credit':'amount-payment'}">${credit?'+':'−'}${money(t.amount)}</td></tr>`}).join('');
}
async function saveCustomer(event){
  event.preventDefault();const name=document.getElementById('customerName').value.trim();const phone=document.getElementById('customerPhone').value.trim();
  try{await api('/api/customers',{method:'POST',body:JSON.stringify({name,phone})});event.target.reset();closeModal('customerModal');await loadDashboard();showToast('Customer added to your khata');}
  catch(e){showToast(e.message)}
}
async function saveTransaction(event){
  event.preventDefault();const payload={customer_id:Number(document.getElementById('txCustomer').value),kind:document.getElementById('txKind').value,amount:Number(document.getElementById('txAmount').value),note:document.getElementById('txNote').value.trim()};
  if(!payload.customer_id){showToast('Please add a customer first');return}
  try{await api('/api/transactions',{method:'POST',body:JSON.stringify(payload)});event.target.reset();closeModal('transactionModal');await loadDashboard();showToast('Transaction saved successfully');}
  catch(e){showToast(e.message)}
}
function startVoice(){
  const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SpeechRecognition){showToast('Voice input is unavailable here. Please use Add transaction.');return}
  const button=document.getElementById('voiceButton');const hint=document.getElementById('voiceHint');const transcript=document.getElementById('voiceTranscript');
  const recognition=new SpeechRecognition();recognition.lang='hi-IN';recognition.interimResults=false;recognition.maxAlternatives=1;
  button.disabled=true;button.textContent='🎙 Listening…';hint.textContent='Speak clearly in Hindi or English';
  recognition.onresult=event=>{const text=event.results[0][0].transcript;transcript.textContent='Heard: “'+text+'”';prepareVoiceEntry(text)};
  recognition.onerror=()=>{showToast('Could not hear that. Try again or enter manually.');hint.textContent='Try: “Ramesh 500 udhaar”'};
  recognition.onend=()=>{button.disabled=false;button.textContent='🎙 Speak a transaction'};
  recognition.start();
}
function prepareVoiceEntry(text){
  const lower=text.toLowerCase();
  const amountMatch=lower.match(/\d+(?:\.\d+)?/);
  const amountWords={'one hundred':100,'two hundred':200,'three hundred':300,'four hundred':400,'five hundred':500,'six hundred':600,'seven hundred':700,'eight hundred':800,'nine hundred':900,'one thousand':1000,'पांच सौ':500,'पाँच सौ':500,'एक हजार':1000,'दो सौ':200,'तीन सौ':300};
  let amount=amountMatch?Number(amountMatch[0]):null;
  if(!amount){for(const [phrase,value] of Object.entries(amountWords)){if(lower.includes(phrase)){amount=value;break}}}
  const match=customers.find(c=>lower.includes(c.name.toLowerCase())||c.name.toLowerCase().split(' ').some(part=>part.length>2&&lower.includes(part)));
  const kind=/jama|payment|paid|वापस|चुका|दिया वापस/.test(lower)?'payment':'credit';
  if(!match||!amount){showToast(!match?'Customer not recognised. Select them manually.':'Amount not recognised. Enter it manually.');openTransaction(match?.id);if(amount)document.getElementById('txAmount').value=amount;return}
  openTransaction(match.id);document.getElementById('txAmount').value=amount;document.getElementById('txKind').value=kind;document.getElementById('txNote').value='Voice entry: '+text;showToast('Please review the voice entry and confirm it');
}
document.querySelectorAll('.modal-backdrop').forEach(el=>el.addEventListener('click',e=>{if(e.target===el)el.classList.remove('show')}));
loadDashboard();
