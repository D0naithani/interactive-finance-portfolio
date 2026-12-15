'use strict';
const usdHome = new Intl.NumberFormat('en-US', {style:'currency',currency:'USD'});
function showOrder(key) {
  const [symbol, side, quantity, price] = samples[key];
  const rules = evaluate({symbol,side,quantity,cents:Math.round(price*100)});
  const passed = rules.filter(rule=>rule.pass).length;
  document.querySelector('#sample-order').textContent = `${side} / ${quantity.toLocaleString('en-US')}`;
  document.querySelector('#sample-price').textContent = usdHome.format(price);
  document.querySelector('#home-decision').textContent = passed === rules.length ? 'Eligible for simulated routing' : `Blocked · ${rules.length-passed} rule${rules.length-passed===1?'':'s'} failed`;
  document.querySelector('#rule-count').textContent = `${passed} / ${rules.length} passed`;
  document.querySelector('.decision-line').classList.toggle('blocked',passed!==rules.length);
  const body = document.querySelector('#home-checks');
  body.replaceChildren();
  for (const rule of rules) {
    const row = document.createElement('tr');
    for (const text of [rule.name,rule.detail,rule.pass?'Pass':'Block']) {
      const cell = document.createElement('td'); cell.textContent=text; row.append(cell);
    }
    row.lastChild.className=rule.pass?'pass':'block'; body.append(row);
  }
  document.querySelectorAll('[data-scenario]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.scenario===key)));
}
function showValue() {
  const wacc = Number(document.querySelector('#home-wacc').value);
  const result = valueBusiness({revenue:20,growth:.12,margin:.18,wacc:wacc/100,terminal:.03});
  document.querySelector('#home-ev').textContent=`$${result.enterpriseValue.toFixed(2)}m`;
  document.querySelector('#wacc-label').textContent=`${wacc.toFixed(1)}%`;
  const bars=document.querySelector('#fcf-bars'); bars.replaceChildren();
  const max=Math.max(...result.forecast.map(row=>row.cashFlow));
  for (const row of result.forecast) {
    const col=document.createElement('div');col.className='bar-column';
    const value=document.createElement('b');value.textContent=`$${row.cashFlow.toFixed(2)}`;
    const bar=document.createElement('div');bar.className='bar';bar.style.height=`${row.cashFlow/max*112}px`;
    const label=document.createElement('small');label.textContent=`Year ${row.year}`;
    col.append(value,bar,label);bars.append(col);
  }
}
document.querySelectorAll('[data-scenario]').forEach(button=>button.addEventListener('click',()=>showOrder(button.dataset.scenario)));
document.querySelector('#home-wacc').addEventListener('input',showValue);
document.querySelectorAll('[data-filter]').forEach(button=>button.addEventListener('click',()=>{
  const filter=button.dataset.filter;let count=0;
  document.querySelectorAll('.index-row').forEach(row=>{row.hidden=filter!=='all'&&row.dataset.kind!==filter;if(!row.hidden)count++;});
  document.querySelectorAll('[data-filter]').forEach(item=>item.setAttribute('aria-pressed',String(item===button)));
  document.querySelector('#project-count').textContent=`${count} project${count===1?'':'s'}`;
}));
showOrder('pass');showValue();
