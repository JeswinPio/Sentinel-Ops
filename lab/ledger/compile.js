// Rebuild SentinelLedger.json after editing the contract:  npm install solc@0.8.28 && node lab/ledger/compile.js
const fs = require("fs");
const path = require("path");
const solc = require("solc");

const src = fs.readFileSync(path.join(__dirname, "SentinelLedger.sol"), "utf8");
const out = JSON.parse(solc.compile(JSON.stringify({
  language: "Solidity",
  sources: { "SentinelLedger.sol": { content: src } },
  settings: { optimizer: { enabled: true, runs: 200 }, outputSelection: { "*": { "*": ["abi", "evm.bytecode.object", "evm.methodIdentifiers"] } } },
})));
const errors = (out.errors || []).filter((e) => e.severity === "error");
if (errors.length) { console.error(errors.map((e) => e.formattedMessage).join("\n")); process.exit(1); }
const c = out.contracts["SentinelLedger.sol"].SentinelLedger;
fs.writeFileSync(path.join(__dirname, "SentinelLedger.json"), JSON.stringify({
  compiler: solc.version(), abi: c.abi, bytecode: c.evm.bytecode.object, selectors: c.evm.methodIdentifiers,
}, null, 2) + "\n");
console.log("wrote SentinelLedger.json with", Object.keys(c.evm.methodIdentifiers).length, "functions");
