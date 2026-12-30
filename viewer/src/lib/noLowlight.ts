/**
 * Stands in for `lowlight`, which brings every highlight.js grammar, 870 kB in all.
 * The diff library imports it even with `diffViewHighlight` off, as it is here.
 */
export const all = {};

export const createLowlight = () => ({ register: () => {} });
