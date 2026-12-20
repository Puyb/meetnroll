// jsdom ne fournit pas matchMedia, utilise par certains composants PrimeVue (Select, Dialog).
if (!window.matchMedia) {
  window.matchMedia = (requete: string) =>
    ({
      matches: false,
      media: requete,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    }) as MediaQueryList
}

// Ni ResizeObserver (Textarea auto-resize de PrimeVue).
if (!('ResizeObserver' in window)) {
  ;(window as unknown as { ResizeObserver: unknown }).ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
}

// jsdom n'implemente pas scrollTo sur les elements (fil de messagerie).
if (!Element.prototype.scrollTo) {
  Element.prototype.scrollTo = () => {}
}
