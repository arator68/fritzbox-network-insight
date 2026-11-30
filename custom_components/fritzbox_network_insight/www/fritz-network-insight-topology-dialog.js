/* Compatibility entry point: both views use the same service-backed renderer. */
(async () => {
  await import("./fritz-network-insight-map-card.js");
  const Card = customElements.get("fritz-network-insight-map-card");
  if (!Card || customElements.get("fritz-network-insight-topology-dialog")) return;
  class TopologyDialog extends Card {
    setConfig(config) {
      super.setConfig(config);
      this._standaloneMap = true;
    }
  }
  customElements.define("fritz-network-insight-topology-dialog", TopologyDialog);
})();
