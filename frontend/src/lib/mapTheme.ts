/**
 * Centralized "Dark Cartographic Command-Center" Theme for HimVan Watch (Uttarakhand).
 * Tweak colors, opacities, and hierarchy weights here without editing map layers.
 */

export const MAP_THEME = {
  // Base & atmosphere
  bg: '#070b11',
  landBase: '#0b1119',
  outsideVeilColor: '#05080d',
  outsideVeilOpacity: 0.48, // Soft vignette: outside dimmed/desaturated while keeping neighbor labels readable
  skyColor: '#070b12',
  horizonColor: '#0f1b28',
  fogColor: '#060a10',

  // Soft sculptural terrain relief (never noisy)
  hillshade: {
    exaggeration: 0.38,
    shadow: '#03060a',
    highlight: '#526b84',
    accent: '#1e3246',
  },
  terrainExaggerationDefault: 1.25,
  defaultCamera: {
    center: [79.05, 30.08] as [number, number],
    zoom: 7.75,
    pitch: 37,
    bearing: -8,
  },

  // Uttarakhand state boundary (thin glowing emerald edge, NO solid fill)
  boundary: {
    outerGlowColor: '#10b981',
    outerGlowWidth: 6,
    outerGlowBlur: 3,
    outerGlowOpacity: 0.2,
    innerGlowColor: '#34d399',
    innerGlowWidth: 2.2,
    innerGlowOpacity: 0.3,
    strokeColor: '#34d399',
    strokeWidth: 1.15,
    strokeOpacity: 0.92,
  },

  // Subtle translucent forest canopy tints by density + quiet boundaries
  forest: {
    dense: '#0c3b29',
    medium: '#0f3325',
    moderate: '#112920',
    opacityDense: 0.24,
    opacityMedium: 0.16,
    opacityModerate: 0.1,
    protectedFill: '#0b2d22',
    protectedFillOpacity: 0.08,
    protectedStroke: '#2dd4a0',
    protectedStrokeWidth: 1.05,
    protectedStrokeOpacity: 0.48,
    protectedLabelColor: '#86efac',
    divisionStroke: '#1e3a34',
    divisionWidth: 0.85,
    divisionOpacity: 0.3,
  },

  // Smooth river hierarchy (order 3 major stems -> order 1 tributaries)
  water: {
    glowColor: '#0284c7',
    glowOpacity: 0.22,
    stemMajorRgb: [56, 189, 248] as [number, number, number],   // #38bdf8
    stemPrimaryRgb: [37, 150, 235] as [number, number, number],
    stemTribRgb: [29, 98, 178] as [number, number, number],
    coreMajor: '#7dd3fc',
    corePrimary: '#38bdf8',
    coreTrib: '#1d6fb8',
    flowPulseColor: '#e0f2fe',
    highlightColor: '#bae6fd',
    labelColor: '#93c5fd',
    labelHalo: '#060c14',
  },

  // Muted transport & human settlements
  roads: {
    color: '#334155',
    width: 0.95,
    opacity: 0.34,
  },
  settlements: {
    dotTown: '#e2e8f0',
    dotVillage: '#94a3b8',
    dotStroke: '#090e16',
    townHaloColor: 'rgba(148, 163, 184, 0.22)',
    labelTown: '#e2e8f0',
    labelVillage: '#cbd5e1',
    labelHalo: '#060a10',
  },

  // Hero Fires & Warnings (only bright/danger colors on the map)
  fire: {
    amber: '#f59e0b',
    orange: '#ff5a1f',
    red: '#ef4444',
    amberRgb: [245, 158, 11] as [number, number, number],
    orangeRgb: [255, 90, 31] as [number, number, number],
    redRgb: [239, 68, 68] as [number, number, number],
    coreCenter: '#fef3c7',
    riskRingFill: 'rgba(239, 68, 68, 0.08)',
    riskRingStroke: 'rgba(248, 113, 113, 0.42)',
    spreadConeFill: '#ff5a1f',
    spreadConeOpacity: 0.24,
    proximityLine: '#f87171',
    windArrow: '#7dd3fc',
  },

  // Secondary disturbances & regen (toned so active fires lead visually)
  disturbance: {
    felling: '#d97706',
    landslide: '#0284c7',
    regenRecovered: '#10b981',
    regenRecovering: '#059669',
    regenStagnant: '#d97706',
  },

  // Typography stack matching MapLibre CARTO fonts
  fonts: {
    sans: ['Open Sans Regular', 'Noto Sans Regular'],
    bold: ['Open Sans Semibold', 'Open Sans Bold', 'Noto Sans Bold'],
  },
} as const;
