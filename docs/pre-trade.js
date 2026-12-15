"use strict";
const instruments = {
  ALDR: {reference: 10000, restricted: false},
  BRKN: {reference: 4000, restricted: true}
};
const limits = {quantity: 1000, notional: 10_000_000, collarBps: 500, exposure: 15_000_000};
const positions = {ALDR: 300, BRKN: 50};
const samples = {
  pass: ["ALDR", "Buy", 600, 101],
  size: ["ALDR", "Buy", 2000, 100],
  price: ["ALDR", "Buy", 400, 112],
  restricted: ["BRKN", "Buy", 100, 40]
};
const dollars = new Intl.NumberFormat("en-US", {style:"currency", currency:"USD"});
const whole = new Intl.NumberFormat("en-US");
const usd = cents => dollars.format(cents / 100);

function evaluate(order) {
  const {symbol, side, quantity, cents} = order;
  const instrument = instruments[symbol];
  if (!Object.hasOwn(instruments, symbol) || !["Buy", "Sell"].includes(side) ||
      !Number.isInteger(quantity) || quantity < 1 || quantity > 100000000 ||
      !Number.isInteger(cents) || cents < 1 || cents > 100000000) {
    throw new Error("Enter a valid instrument, side, quantity and USD limit price.");
  }
  const reference = instrument.reference;
  const distance = Math.abs(cents - reference);
  const notional = quantity * cents;
  const exposure = (positions[symbol] + (side === "Buy" ? quantity : -quantity)) * reference;
  const pct = (distance / reference * 100).toFixed(2);
  return [
    {name:"Instrument eligibility", detail:instrument.restricted ? "Instrument is restricted" : "Instrument is eligible", pass:!instrument.restricted},
    {name:"Order quantity", detail:`${whole.format(quantity)} / ${whole.format(limits.quantity)} shares`, pass:quantity <= limits.quantity},
    {name:"Order notional", detail:`${usd(notional)} / ${usd(limits.notional)}`, pass:notional <= limits.notional},
    {name:"Price collar", detail:`${pct}% from ${usd(reference)} / 5% limit`, pass:distance * 10000 <= reference * limits.collarBps},
    {name:"Projected gross exposure", detail:`${usd(Math.abs(exposure))} / ${usd(limits.exposure)} at reference price`, pass:Math.abs(exposure) <= limits.exposure}
  ];
}

if (typeof document !== "undefined" && document.querySelector("#ticket")) {
  const form = document.querySelector("#ticket");
  const decision = document.querySelector("#decision");
  const checks = document.querySelector("#checks");
  const history = document.querySelector("#history");
  let count = 0;

  function row(table, values, prepend = false) {
    const tr = document.createElement("tr");
    for (const value of values) {
      const cell = tr.insertCell();
      if (typeof value === "string") cell.textContent = value;
      else {
        const label = document.createElement("span");
        label.className = value.pass ? "status" : "status bad";
        label.textContent = value.label;
        cell.append(label);
      }
    }
    if (prepend) table.prepend(tr);
    else table.append(tr);
  }

  function run() {
    const fields = form.elements;
    const order = {symbol:fields.symbol.value, side:fields.side.value, quantity:fields.quantity.valueAsNumber,
      cents:Math.round(fields.price.valueAsNumber * 100)};
    const rules = evaluate(order);
    const failed = rules.filter(rule => !rule.pass).length;
    checks.replaceChildren();
    for (const rule of rules) row(checks, [rule.name, rule.detail, {pass:rule.pass, label:rule.pass ? "Pass" : "Block"}]);
    decision.textContent = failed ? `Blocked · ${failed} rule${failed === 1 ? "" : "s"} failed` : "Eligible for simulated routing";
    row(history, [String(++count), `${order.side} ${whole.format(order.quantity)} ${order.symbol} @ ${usd(order.cents)}`,
      {pass:!failed, label:failed ? "Blocked" : "Eligible"}], true);
    if (history.rows.length > 10) history.deleteRow(-1);
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    if (form.reportValidity()) run();
  });
  document.querySelector("#scenarios").addEventListener("click", event => {
    const sample = samples[event.target.dataset.case];
    if (!sample) return;
    const [symbol, side, quantity, price] = sample;
    Object.assign(form.elements.symbol, {value:symbol});
    form.elements.side.value = side;
    form.elements.quantity.value = quantity;
    form.elements.price.value = price.toFixed(2);
    run();
  });
  run();
}

