"use strict";

function valueBusiness({revenue, growth, margin, wacc, terminal}) {
  if (![revenue, growth, margin, wacc, terminal].every(Number.isFinite) ||
      revenue <= 0 || growth <= -1 || margin < 0 || wacc <= 0 ||
      terminal <= -1 || wacc - terminal <= 1e-10) {
    throw new Error("Use valid assumptions and a WACC greater than terminal growth.");
  }
  const forecast = [];
  let currentRevenue = revenue;
  for (let year = 1; year <= 5; year++) {
    currentRevenue *= 1 + growth;
    const cashFlow = currentRevenue * margin;
    forecast.push({year, revenue:currentRevenue, cashFlow, pv:cashFlow / (1 + wacc) ** year});
  }
  const terminalValue = forecast[4].cashFlow * (1 + terminal) / (wacc - terminal);
  const terminalPv = terminalValue / (1 + wacc) ** 5;
  const forecastPv = forecast.reduce((total, row) => total + row.pv, 0);
  return {forecast, terminalPv, forecastPv, enterpriseValue:forecastPv + terminalPv};
}

if (typeof document !== "undefined" && document.querySelector("#assumptions")) {
  const assumptions = document.querySelector("#assumptions");
  const result = document.querySelector("#valuation");
  const cash = document.querySelector("#cash-flows");
  const sensitivity = document.querySelector("#sensitivity");
  const money = value => `$${value.toFixed(2)}m`;
  const percent = value => `${(value * 100).toFixed(1)}%`;

  function addRow(table, values, headers = false) {
    const row = document.createElement("tr");
    for (const value of values) {
      const cell = document.createElement(headers ? "th" : "td");
      if (headers) cell.scope = "col";
      cell.textContent = value;
      row.append(cell);
    }
    table.append(row);
  }

  function run() {
    const input = Object.fromEntries(["revenue", "growth", "margin", "wacc", "terminal"].map(
      key => [key, assumptions.elements[key].valueAsNumber / (key === "revenue" ? 1 : 100)]
    ));
    cash.replaceChildren();
    sensitivity.replaceChildren();
    try {
      const base = valueBusiness(input);
      result.textContent = `Enterprise value ${money(base.enterpriseValue)} · Terminal value PV ${money(base.terminalPv)}`;
      for (const year of base.forecast) addRow(cash, [year.year, money(year.revenue), money(year.cashFlow), money(year.pv)]);
      const growths = [-0.01, 0, 0.01].map(step => input.terminal + step);
      const head = sensitivity.createTHead();
      const body = sensitivity.createTBody();
      addRow(head, ["WACC / growth", ...growths.map(percent)], true);
      for (const step of [-0.02, -0.01, 0, 0.01, 0.02]) {
        const wacc = input.wacc + step;
        const cells = growths.map(terminal => wacc <= 0 || wacc - terminal <= 1e-10 ? "—" :
          money(valueBusiness({...input, wacc, terminal}).enterpriseValue));
        addRow(body, [percent(wacc), ...cells]);
      }
    } catch (error) {
      result.textContent = error.message;
    }
  }

  assumptions.addEventListener("submit", event => {
    event.preventDefault();
    if (assumptions.reportValidity()) run();
  });
  run();
}

