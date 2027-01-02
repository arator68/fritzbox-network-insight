// Evaluate only dictionaries and locale helpers, without mounting any UI.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const root = process.argv[2];
const languages = ["de", "en", "nl", "it", "fr", "pl", "es"];
const read = file => fs.readFileSync(path.join(root, file), "utf8");
const checkLocales = select => {
  for (const language of languages) {
    assert.equal(select({language}), language);
    assert.equal(select({locale: {language: language + "-XX"}}), language);
    assert.equal(select({language: language.toUpperCase() + "_XX"}), language);
  }
  assert.equal(select({language: "zz"}), "en");
  assert.equal(select({}), "en");
};
const placeholderKeys = value => Array.from(value.matchAll(/\{(\w+)\}/g), m => m[1]).sort();
const checkDict = dictionary => {
  const keys = Object.keys(dictionary.en).sort();
  for (const language of languages) {
    assert.ok(dictionary[language], language);
    assert.deepEqual(Object.keys(dictionary[language]).sort(), keys, language);
    for (const key of keys) {
      const value = dictionary[language][key];
      assert.equal(typeof value, "string", language + ":" + key);
      assert.ok(value.trim(), language + ":" + key);
      assert.deepEqual(placeholderKeys(value), placeholderKeys(dictionary.en[key]));
    }
  }
};
const checkCard = (file, boundary, locale, dicts) => {
  const source = read(file);
  const end = source.indexOf(boundary);
  assert.ok(end > 0, file);
  const prefix = source.slice(0, end);
  const context = {};
  vm.runInNewContext(prefix + "\nglobalThis.result={select:" + locale +
    ",dicts:[" + dicts.join(",") + "]};\n})();", context);
  checkLocales(context.result.select);
  context.result.dicts.forEach(checkDict);
};
checkCard("fritz-network-insight-switch-card.js", "  const live =",
  "lang", ["TEXT", "RESOURCE_TEXT", "SECTION_TEXT", "PORT_DEVICE_TEXT"]);
checkCard("fritz-network-insight-health-card.js", "  function formatTimestamp",
  "language", ["TEXT", "EDITOR_TEXT", "PORT_TEXT", "FRESH_TEXT", "LINK_TEXT",
    "TOPO_TEXT", "RMON_HEALTH_TEXT", "HISTORY_TEXT"]);
checkCard("fritz-network-insight-router-card.js", "  const esc =",
  "language", ["TEXT"]);

// Use the actual imported dictionaries when exercising the network center helper.
const source = read("fritz-network-insight-map-card.js");
const end = source.indexOf("// Static device pictograms.");
assert.ok(end > 0);
const prefix = source.slice(0, end).replace(
  /import (\w+) from "\.\/translations\/(\w+)\.js[^"]*";/g,
  (_, name, language) => "const " + name + "=" +
    read("translations/" + language + ".js").split("export default")[1]
);
const context = {};
vm.runInNewContext(prefix + "\nglobalThis.result={select:networkCenterLanguage,text:networkCenterText,dicts:NETWORK_CENTER_TRANSLATIONS};", context);
checkLocales(context.result.select);
checkDict(context.result.dicts);
for (const language of languages) {
  assert.equal(context.result.text({language}, "dns_server"), context.result.dicts[language]["nc.dns_server"]);
}
assert.equal(context.result.text({language:"zz"}, "dns_server"), context.result.dicts.en["nc.dns_server"]);
console.log("Card translation dictionaries and locale selection passed.");
