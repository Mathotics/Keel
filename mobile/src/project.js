const NEEDS_CONNECTION = "Project settings need a connection.";
const CURRENCIES = [
  "AED",
  "AFN",
  "ALL",
  "AMD",
  "ANG",
  "AOA",
  "ARS",
  "AUD",
  "AWG",
  "AZN",
  "BAM",
  "BBD",
  "BDT",
  "BGN",
  "BHD",
  "BIF",
  "BMD",
  "BND",
  "BOB",
  "BOV",
  "BRL",
  "BSD",
  "BTN",
  "BWP",
  "BYN",
  "BZD",
  "CAD",
  "CDF",
  "CHE",
  "CHF",
  "CHW",
  "CLF",
  "CLP",
  "CNY",
  "COP",
  "COU",
  "CRC",
  "CUP",
  "CVE",
  "CZK",
  "DJF",
  "DKK",
  "DOP",
  "DZD",
  "EGP",
  "ERN",
  "ETB",
  "EUR",
  "FJD",
  "FKP",
  "GBP",
  "GEL",
  "GHS",
  "GIP",
  "GMD",
  "GNF",
  "GTQ",
  "GYD",
  "HKD",
  "HNL",
  "HTG",
  "HUF",
  "IDR",
  "ILS",
  "INR",
  "IQD",
  "IRR",
  "ISK",
  "JMD",
  "JOD",
  "JPY",
  "KES",
  "KGS",
  "KHR",
  "KMF",
  "KPW",
  "KRW",
  "KWD",
  "KYD",
  "KZT",
  "LAK",
  "LBP",
  "LKR",
  "LRD",
  "LSL",
  "LYD",
  "MAD",
  "MDL",
  "MGA",
  "MKD",
  "MMK",
  "MNT",
  "MOP",
  "MRU",
  "MUR",
  "MVR",
  "MWK",
  "MXN",
  "MXV",
  "MYR",
  "MZN",
  "NAD",
  "NGN",
  "NIO",
  "NOK",
  "NPR",
  "NZD",
  "OMR",
  "PAB",
  "PEN",
  "PGK",
  "PHP",
  "PKR",
  "PLN",
  "PYG",
  "QAR",
  "RON",
  "RSD",
  "RUB",
  "RWF",
  "SAR",
  "SBD",
  "SCR",
  "SDG",
  "SEK",
  "SGD",
  "SHP",
  "SLE",
  "SOS",
  "SRD",
  "SSP",
  "STN",
  "SVC",
  "SYP",
  "SZL",
  "THB",
  "TJS",
  "TMT",
  "TND",
  "TOP",
  "TRY",
  "TTD",
  "TWD",
  "TZS",
  "UAH",
  "UGX",
  "USD",
  "USN",
  "UYI",
  "UYU",
  "UYW",
  "UZS",
  "VED",
  "VES",
  "VND",
  "VUV",
  "WST",
  "XAF",
  "XAG",
  "XAU",
  "XBA",
  "XBB",
  "XBC",
  "XBD",
  "XCD",
  "XDR",
  "XOF",
  "XPD",
  "XPF",
  "XPT",
  "XSU",
  "XTS",
  "XUA",
  "XXX",
  "YER",
  "ZAR",
  "ZMW",
  "ZWG",
];
const CADENCES = [
  ["off", "Off"],
  ["weekly", "Weekly"],
  ["two_weeks", "Every 2 weeks"],
  ["monthly", "Monthly"],
  ["every_n_days", "Every N days"],
];

function prepareProjectReadme(readme) {
  return { body: { readme: String(readme || "").trim() } };
}

function prepareProjectUpdate({ name, description, cadence, days, ahead, currency }) {
  const cleaned = String(name || "").trim();
  if (!cleaned) {
    return { error: "A project needs a name." };
  }
  if (cleaned.length > 200) {
    return { error: "A project name can be at most 200 characters." };
  }
  if (!CADENCES.some(([id]) => id === cadence)) {
    return { error: "That is not a sprint cadence." };
  }
  const body = {
    name: cleaned,
    description: String(description || "").trim(),
    sprint_cadence: cadence,
    sprint_ahead: wholeAhead(ahead),
  };
  if (body.sprint_ahead === null) {
    return { error: "Sprints in advance must be a whole number from 0 to 12." };
  }
  if (cadence === "every_n_days") {
    const count = wholeDays(days);
    if (count === null) {
      return { error: "Every N days needs a number of days of at least 1." };
    }
    body.sprint_cadence_days = count;
  }
  if (currency !== undefined && currency !== null && String(currency).trim() !== "") {
    const code = String(currency).trim().toUpperCase();
    if (!CURRENCIES.includes(code)) {
      return { error: "Currency must be an ISO code such as USD." };
    }
    body.currency = code;
  }
  return { body };
}

function wholeAhead(value) {
  return wholeInRange(value, 0, 12);
}

function wholeDays(value) {
  return wholeInRange(value, 1, Number.MAX_SAFE_INTEGER);
}

function wholeInRange(value, minimum, maximum) {
  const text = String(value ?? "").trim();
  if (!/^\d+$/.test(text)) {
    return null;
  }
  const number = Number(text);
  if (!Number.isInteger(number) || number < minimum || number > maximum) {
    return null;
  }
  return number;
}

module.exports = {
  CADENCES,
  CURRENCIES,
  NEEDS_CONNECTION,
  prepareProjectReadme,
  prepareProjectUpdate,
};
