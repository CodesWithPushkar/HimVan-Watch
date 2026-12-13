import uttarakhandBoundary from './uttarakhand-boundary.json';

/**
 * Uttarakhand Geospatial Reference Data:
 * - State boundary polygon & outside dimming mask
 * - Major rivers & tributaries (Ganga, Yamuna, Bhagirathi, Alaknanda, Mandakini, Pindar, Kosi, Ramganga, Kali/Sharda, Saryu, Gori)
 * - Forest cover belts & Protected Areas (Corbett, Rajaji, Nanda Devi, Binsar, Govind, Kedarnath, Askot, Valley of Flowers)
 * - Towns & forest-fringe villages with population-at-risk & Haversine proximity calculation
 * - Major highways & mountain corridors
 */

// DataMeet India community boundary via geoBoundaries; licensed CC BY 2.5 IN.
export const UTTARAKHAND_STATE_RING: [number, number][] = [
  [77.57133, 30.40925], [77.57532, 30.39771], [77.58918, 30.40638], [77.65626, 30.40123], [77.65956, 30.38946], [77.67368, 30.39061], [77.67716, 30.37629], [77.69068, 30.37584],
  [77.71926, 30.33088], [77.76137, 30.31766], [77.84586, 30.27085], [77.87908, 30.26144], [77.89636, 30.26612], [77.94629, 30.23334], [77.91907, 30.21152], [77.91141, 30.18161],
  [77.8559, 30.11068], [77.82457, 30.08607], [77.80022, 30.09706], [77.77067, 30.04866], [77.78468, 30.02916], [77.78095, 30.02026], [77.76278, 30.0121], [77.73368, 29.95746],
  [77.74741, 29.95296], [77.73076, 29.93262], [77.74625, 29.91016], [77.71458, 29.88173], [77.71667, 29.86315], [77.7405, 29.85304], [77.7402, 29.83543], [77.7575, 29.81879],
  [77.7511, 29.8116], [77.77325, 29.79192], [77.772, 29.76982], [77.77943, 29.76482], [77.76835, 29.74635], [77.7811, 29.73695], [77.77205, 29.71295], [77.80885, 29.70304],
  [77.79794, 29.68939], [77.80945, 29.68087], [77.83245, 29.66963], [77.86165, 29.69003], [77.87371, 29.6879], [77.88116, 29.70276], [77.90991, 29.69521], [77.9247, 29.7143],
  [77.94474, 29.71303], [77.9489, 29.70159], [77.93848, 29.6968], [77.94596, 29.68244], [77.9683, 29.66773], [77.96544, 29.64946], [77.98209, 29.6426], [77.97562, 29.61372],
  [77.94897, 29.61644], [77.93122, 29.60025], [77.96755, 29.57975], [77.99502, 29.59592], [78.0216, 29.58085], [78.01651, 29.599], [78.04881, 29.61469], [78.05722, 29.63064],
  [78.08282, 29.62404], [78.07943, 29.63544], [78.12936, 29.65367], [78.1779, 29.69775], [78.19442, 29.69223], [78.20287, 29.7377], [78.25875, 29.73882], [78.33167, 29.79603],
  [78.48955, 29.73792], [78.51568, 29.7184], [78.52111, 29.65234], [78.55652, 29.60838], [78.61834, 29.55922], [78.70949, 29.50162], [78.75781, 29.4959], [78.79618, 29.46561],
  [78.92103, 29.43426], [78.94267, 29.43858], [78.91123, 29.39212], [78.88763, 29.37335], [78.87773, 29.37567], [78.87924, 29.36572], [78.85278, 29.36039], [78.84935, 29.34475],
  [78.83152, 29.35279], [78.82669, 29.37064], [78.80036, 29.3347], [78.80482, 29.31931], [78.79536, 29.31235], [78.79339, 29.32781], [78.77837, 29.32642], [78.77064, 29.33808],
  [78.75324, 29.33082], [78.75004, 29.31729], [78.73346, 29.32201], [78.73236, 29.30365], [78.71897, 29.30704], [78.76618, 29.2794], [78.77383, 29.26199], [78.80737, 29.23668],
  [78.82008, 29.23214], [78.83816, 29.24255], [78.84954, 29.23271], [78.85834, 29.24184], [78.85859, 29.23299], [78.87448, 29.23025], [78.88328, 29.21131], [78.87522, 29.20517],
  [78.89062, 29.20118], [78.88675, 29.19508], [78.90875, 29.17856], [78.90167, 29.16956], [78.91876, 29.13553], [78.90633, 29.12501], [78.92702, 29.11813], [78.93464, 29.12964],
  [78.95645, 29.11989], [78.98317, 29.14237], [79.00865, 29.11261], [79.02689, 29.11243], [79.04028, 29.12705], [79.015, 29.13205], [79.01745, 29.1535], [79.03925, 29.14549],
  [79.03092, 29.16535], [79.03908, 29.16903], [79.11212, 29.12806], [79.13345, 29.12956], [79.1522, 29.10973], [79.14427, 29.06591], [79.17454, 29.04735], [79.16128, 29.02382],
  [79.17212, 29.01163], [79.21083, 29.02652], [79.30657, 28.96628], [79.31339, 28.97642], [79.36382, 28.96678], [79.36341, 28.98248], [79.37206, 28.98767], [79.38506, 28.95094],
  [79.40819, 28.95149], [79.41854, 28.94041], [79.41543, 28.9279], [79.42768, 28.91942], [79.42523, 28.86629], [79.44001, 28.86152], [79.45111, 28.87125], [79.53175, 28.87053],
  [79.55513, 28.89974], [79.58329, 28.88057], [79.57649, 28.85048], [79.6124, 28.85432], [79.62457, 28.8673], [79.65798, 28.86813], [79.70654, 28.84261], [79.72538, 28.86114],
  [79.74293, 28.85926], [79.75057, 28.87189], [79.78529, 28.87246], [79.79924, 28.88759], [79.82992, 28.88609], [79.82838, 28.87685], [79.847, 28.87376], [79.85138, 28.86039],
  [79.84159, 28.84881], [79.82941, 28.85392], [79.83627, 28.83821], [79.82512, 28.83813], [79.8373, 28.8337], [79.82717, 28.81166], [79.82085, 28.80538], [79.8164, 28.81619],
  [79.80761, 28.80062], [79.84975, 28.80174], [79.84632, 28.82467], [79.86483, 28.83794], [79.91292, 28.81926], [79.91464, 28.80542], [79.8734, 28.81217], [79.87162, 28.79723],
  [79.91781, 28.78195], [79.91841, 28.79166], [79.94064, 28.78744], [79.92399, 28.77262], [79.94408, 28.7641], [79.94416, 28.73267], [79.95237, 28.72432], [80.03012, 28.74896],
  [80.04437, 28.77185], [80.06613, 28.78004], [80.05867, 28.91661], [80.10031, 28.98591], [80.11752, 28.98131], [80.12667, 29.00612], [80.13521, 29.00735], [80.12481, 29.01301],
  [80.13596, 29.05935], [80.12894, 29.0627], [80.14516, 29.10468], [80.18375, 29.13737], [80.23372, 29.11619], [80.25423, 29.13868], [80.27169, 29.1387], [80.25858, 29.18637],
  [80.24091, 29.20227], [80.25259, 29.22198], [80.26193, 29.20589], [80.29268, 29.19654], [80.29024, 29.23146], [80.30093, 29.24223], [80.30537, 29.28776], [80.31859, 29.30335],
  [80.27163, 29.36285], [80.27564, 29.39205], [80.24212, 29.41123], [80.24249, 29.44255], [80.27424, 29.44956], [80.2758, 29.4585], [80.30177, 29.45175], [80.28685, 29.47672],
  [80.29904, 29.49041], [80.3131, 29.48442], [80.31438, 29.49954], [80.34977, 29.51886], [80.35786, 29.53314], [80.34176, 29.5405], [80.34257, 29.55287], [80.36317, 29.55628],
  [80.36394, 29.5641], [80.37893, 29.56081], [80.37857, 29.57121], [80.40819, 29.59707], [80.40573, 29.61283], [80.42017, 29.6391], [80.41441, 29.65408], [80.38465, 29.67411],
  [80.37614, 29.72008], [80.36578, 29.72623], [80.36663, 29.74935], [80.39702, 29.75877], [80.40675, 29.79484], [80.43501, 29.80617], [80.49409, 29.79583], [80.50714, 29.8231],
  [80.55289, 29.85071], [80.57223, 29.89446], [80.57401, 29.92344], [80.60127, 29.95789], [80.63152, 29.96521], [80.64827, 29.95582], [80.67406, 29.95711], [80.72019, 30.00089],
  [80.74623, 30.00527], [80.76072, 30.04937], [80.77932, 30.05654], [80.8051, 30.08956], [80.83932, 30.0987], [80.84466, 30.11623], [80.87785, 30.13001], [80.86252, 30.1693],
  [80.90636, 30.21972], [80.92824, 30.17534], [80.97075, 30.19005], [81.02887, 30.19501], [81.04552, 30.21091], [81.02588, 30.22685], [81.03146, 30.24714], [81.00402, 30.26361],
  [80.98231, 30.27114], [80.93581, 30.26324], [80.90768, 30.30303], [80.87315, 30.30116], [80.8626, 30.31428], [80.80309, 30.32326], [80.78628, 30.35388], [80.7344, 30.40078],
  [80.7083, 30.41746], [80.68843, 30.41502], [80.62387, 30.46287], [80.61362, 30.45929], [80.60663, 30.47149], [80.56516, 30.46381], [80.54114, 30.44882], [80.49916, 30.48794],
  [80.44598, 30.49689], [80.41605, 30.51734], [80.4183, 30.52359], [80.38562, 30.51723], [80.36456, 30.52753], [80.34548, 30.52033], [80.31913, 30.54544], [80.31539, 30.56454],
  [80.25451, 30.56457], [80.21138, 30.58451], [80.21941, 30.64277], [80.19257, 30.66603], [80.19781, 30.68616], [80.23297, 30.69049], [80.2331, 30.7088], [80.24878, 30.72041],
  [80.23864, 30.76232], [80.21254, 30.75268], [80.17279, 30.80902], [80.15822, 30.80694], [80.15425, 30.78957], [80.11239, 30.77968], [80.08786, 30.79572], [80.054, 30.83881],
  [80.03192, 30.84083], [80.00817, 30.86624], [79.96152, 30.88854], [79.93097, 30.88054], [79.9084, 30.91469], [79.88878, 30.91765], [79.88215, 30.95512], [79.86604, 30.97178],
  [79.81659, 30.97168], [79.77564, 30.98654], [79.75231, 31.0058], [79.73493, 30.97951], [79.70073, 30.97073], [79.66555, 30.98289], [79.66316, 30.96445], [79.60091, 30.93881],
  [79.55263, 30.95797], [79.51604, 30.99746], [79.50687, 31.03239], [79.47144, 31.03476], [79.42747, 31.02292], [79.41238, 31.07234], [79.41276, 31.10802], [79.39367, 31.11736],
  [79.37667, 31.11347], [79.32124, 31.13857], [79.30473, 31.16958], [79.30086, 31.21905], [79.2827, 31.23889], [79.2606, 31.23979], [79.22633, 31.26059], [79.24921, 31.28467],
  [79.25007, 31.29365], [79.22025, 31.3165], [79.2365, 31.335], [79.21341, 31.35399], [79.17061, 31.36313], [79.17725, 31.38549], [79.14234, 31.43209], [79.07517, 31.45902],
  [79.06077, 31.42956], [79.01889, 31.42672], [79.01803, 31.39099], [79.01011, 31.38217], [79.01869, 31.34901], [79.00047, 31.34184], [78.97936, 31.36394], [78.96973, 31.35698],
  [78.94482, 31.36625], [78.91714, 31.31493], [78.89749, 31.30264], [78.89951, 31.28973], [78.88257, 31.28413], [78.88815, 31.26828], [78.91915, 31.2488], [78.93091, 31.21777],
  [78.94989, 31.21696], [78.94578, 31.20777], [78.9587, 31.18725], [78.98763, 31.1742], [78.98961, 31.14474], [79.01238, 31.11145], [78.95299, 31.09805], [78.9196, 31.11137],
  [78.91338, 31.10127], [78.89192, 31.09756], [78.83249, 31.14266], [78.81509, 31.17122], [78.82038, 31.18946], [78.81267, 31.19764], [78.77292, 31.18542], [78.67498, 31.19665],
  [78.66225, 31.18506], [78.65087, 31.21456], [78.60525, 31.22908], [78.57293, 31.21963], [78.55702, 31.20038], [78.48856, 31.19733], [78.46084, 31.23988], [78.43766, 31.25335],
  [78.41281, 31.23977], [78.4014, 31.27364], [78.3902, 31.26993], [78.38942, 31.27956], [78.37587, 31.28508], [78.31711, 31.28135], [78.31226, 31.25981], [78.28622, 31.2649],
  [78.24858, 31.22858], [78.22455, 31.23309], [78.21742, 31.22055], [78.20094, 31.21699], [78.19306, 31.22593], [78.16223, 31.22521], [78.10112, 31.1841], [78.04524, 31.178],
  [78.02922, 31.15001], [78.00105, 31.16213], [77.98456, 31.15801], [77.97029, 31.17227], [77.92654, 31.15018], [77.90023, 31.15108], [77.88854, 31.11898], [77.86371, 31.10887],
  [77.8527, 31.07512], [77.83719, 31.07196], [77.82352, 31.05534], [77.80955, 31.05847], [77.83031, 31.02978], [77.79874, 31.03308], [77.80077, 31.01439], [77.82426, 31.00969],
  [77.83143, 30.99397], [77.81451, 30.96228], [77.83854, 30.95479], [77.81367, 30.95481], [77.77117, 30.97685], [77.74973, 30.96076], [77.76355, 30.9213], [77.81078, 30.92619],
  [77.81439, 30.90612], [77.7993, 30.88769], [77.80565, 30.8567], [77.77582, 30.8623], [77.77509, 30.87796], [77.75797, 30.8802], [77.7566, 30.86259], [77.74316, 30.85007],
  [77.76164, 30.82486], [77.7478, 30.81996], [77.72175, 30.77676], [77.70382, 30.76535], [77.70209, 30.74575], [77.73432, 30.7349], [77.75591, 30.70686], [77.74793, 30.67978],
  [77.79269, 30.65857], [77.78213, 30.64688], [77.79537, 30.6135], [77.77213, 30.61732], [77.77071, 30.59703], [77.74478, 30.6033], [77.74168, 30.59385], [77.77295, 30.55851],
  [77.79636, 30.5535], [77.81719, 30.56152], [77.82681, 30.53014], [77.81854, 30.50812], [77.78385, 30.50153], [77.67969, 30.44549], [77.64935, 30.44534], [77.64691, 30.4335],
  [77.61, 30.43312], [77.57133, 30.40925],
];

export const UTTARAKHAND_BOUNDARY_FC = uttarakhandBoundary as GeoJSON.FeatureCollection;

export const UTTARAKHAND_OUTSIDE_MASK_FC: GeoJSON.FeatureCollection = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      properties: {},
      geometry: {
        type: 'Polygon',
        coordinates: [
          [[60.0, 10.0], [100.0, 10.0], [100.0, 45.0], [60.0, 45.0], [60.0, 10.0]],
          [...UTTARAKHAND_STATE_RING].reverse(),
        ],
      },
    },
  ],
};

// Major Himalayan Rivers of Uttarakhand (stream_order: 3=major stem, 2=primary river, 1=tributary)
export const UTTARAKHAND_RIVERS_FC: GeoJSON.FeatureCollection = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      properties: { name: 'Ganga', stream_order: 3, lengthKm: 255 },
      geometry: {
        type: 'LineString',
        coordinates: [[78.60, 30.14], [78.51, 30.11], [78.42, 30.12], [78.32, 30.11], [78.26, 30.08], [78.21, 30.01], [78.17, 29.95], [78.12, 29.85], [78.08, 29.75]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Bhagirathi', stream_order: 2, lengthKm: 205 },
      geometry: {
        type: 'LineString',
        coordinates: [[78.94, 30.99], [78.82, 30.92], [78.68, 30.86], [78.55, 30.79], [78.44, 30.73], [78.45, 30.56], [78.48, 30.40], [78.54, 30.26], [78.60, 30.14]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Alaknanda', stream_order: 2, lengthKm: 195 },
      geometry: {
        type: 'LineString',
        coordinates: [[79.49, 30.74], [79.55, 30.63], [79.56, 30.55], [79.43, 30.47], [79.32, 30.40], [79.25, 30.32], [79.22, 30.26], [79.10, 30.27], [78.98, 30.28], [78.88, 30.24], [78.78, 30.22], [78.69, 30.18], [78.60, 30.14]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Mandakini', stream_order: 1, lengthKm: 72 },
      geometry: {
        type: 'LineString',
        coordinates: [[79.06, 30.73], [79.04, 30.64], [79.02, 30.55], [78.99, 30.48], [78.98, 30.42], [78.98, 30.28]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Pindar', stream_order: 1, lengthKm: 105 },
      geometry: {
        type: 'LineString',
        coordinates: [[79.98, 30.25], [79.80, 30.18], [79.62, 30.14], [79.49, 30.15], [79.36, 30.18], [79.28, 30.22], [79.22, 30.26]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Yamuna', stream_order: 3, lengthKm: 136 },
      geometry: {
        type: 'LineString',
        coordinates: [[78.46, 31.01], [78.34, 30.91], [78.22, 30.81], [78.12, 30.66], [78.04, 30.52], [77.93, 30.50], [77.82, 30.48], [77.72, 30.45], [77.63, 30.42]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Tons', stream_order: 1, lengthKm: 148 },
      geometry: {
        type: 'LineString',
        coordinates: [[78.15, 31.12], [78.00, 31.03], [77.86, 30.94], [77.83, 30.79], [77.82, 30.65], [77.82, 30.48]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Ramganga', stream_order: 2, lengthKm: 168 },
      geometry: {
        type: 'LineString',
        coordinates: [[79.28, 30.08], [79.27, 29.98], [79.25, 29.88], [79.20, 29.78], [79.15, 29.68], [79.04, 29.61], [78.92, 29.55], [78.83, 29.51], [78.75, 29.48], [78.62, 29.32]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Kosi', stream_order: 2, lengthKm: 168 },
      geometry: {
        type: 'LineString',
        coordinates: [[79.62, 29.84], [79.63, 29.73], [79.63, 29.62], [79.49, 29.56], [79.35, 29.52], [79.23, 29.46], [79.12, 29.41], [79.10, 29.29], [79.08, 29.18]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Saryu', stream_order: 1, lengthKm: 146 },
      geometry: {
        type: 'LineString',
        coordinates: [[79.92, 30.05], [79.84, 29.94], [79.77, 29.84], [79.85, 29.73], [79.95, 29.62], [80.05, 29.55], [80.16, 29.48]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Kali (Sharda)', stream_order: 3, lengthKm: 252 },
      geometry: {
        type: 'LineString',
        coordinates: [[80.88, 30.22], [80.75, 30.07], [80.62, 29.92], [80.48, 29.77], [80.35, 29.62], [80.25, 29.55], [80.16, 29.48], [80.13, 29.28], [80.11, 29.07], [80.06, 28.97], [80.02, 28.88]],
      },
    },
  ],
};

// Uttarakhand Forest Cover Canopy Belts (Organic density tiers so relief stays crisp underneath)
export const UTTARAKHAND_FOREST_COVER_FC: GeoJSON.FeatureCollection = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      properties: { name: 'Dehradun–Rajaji Sal Belt', forest_type: 'Dense Terai Sal', density: 'dense' },
      geometry: {
        type: 'Polygon',
        coordinates: [[[77.78, 30.25], [78.02, 30.28], [78.26, 30.24], [78.42, 30.14], [78.45, 29.95], [78.24, 29.91], [77.96, 29.96], [77.80, 30.11], [77.78, 30.25]]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Garhwal Chir-Pine Mid-Hills', forest_type: 'Chir-Pine Canopy', density: 'medium' },
      geometry: {
        type: 'Polygon',
        coordinates: [[[78.42, 30.38], [78.75, 30.44], [79.10, 30.34], [79.28, 30.12], [79.26, 29.78], [78.96, 29.66], [78.58, 29.72], [78.40, 30.05], [78.42, 30.38]]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Kumaon Pine & Oak Ranges', forest_type: 'Mixed Pine & Banj Oak', density: 'medium' },
      geometry: {
        type: 'Polygon',
        coordinates: [[[79.24, 30.08], [79.64, 30.10], [80.04, 29.94], [80.24, 29.64], [80.14, 29.30], [79.72, 29.26], [79.32, 29.36], [79.18, 29.72], [79.24, 30.08]]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Corbett–Ramganga Dense Sal', forest_type: 'Dense Moist Sal', density: 'dense' },
      geometry: {
        type: 'Polygon',
        coordinates: [[[78.62, 29.68], [78.88, 29.74], [79.18, 29.66], [79.36, 29.46], [79.32, 29.26], [78.98, 29.24], [78.70, 29.36], [78.62, 29.68]]],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Upper Bhagirathi Conifer Belt', forest_type: 'Deodar & Sub-Alpine', density: 'moderate' },
      geometry: {
        type: 'Polygon',
        coordinates: [[[78.08, 30.92], [78.52, 31.02], [78.95, 30.92], [79.15, 30.66], [78.75, 30.52], [78.28, 30.58], [78.08, 30.92]]],
      },
    },
  ],
};

// Major Roads & Mountain Corridors
export const UTTARAKHAND_ROADS_FC: GeoJSON.FeatureCollection = {
  type: 'FeatureCollection',
  features: [
    { type: 'Feature', properties: { name: 'NH-7 (Dehradun–Badrinath)' }, geometry: { type: 'LineString', coordinates: [[78.03, 30.32], [78.27, 30.09], [78.60, 30.14], [78.78, 30.22], [78.98, 30.28], [79.32, 30.40], [79.56, 30.55]] } },
    { type: 'Feature', properties: { name: 'NH-309 (Ramnagar–Srinagar)' }, geometry: { type: 'LineString', coordinates: [[79.13, 29.39], [79.02, 29.60], [78.88, 29.84], [78.77, 30.15], [78.78, 30.22]] } },
    { type: 'Feature', properties: { name: 'NH-109 (Haldwani–Nainital–Almora–Karnaprayag)' }, geometry: { type: 'LineString', coordinates: [[79.51, 29.22], [79.45, 29.39], [79.65, 29.59], [79.42, 29.88], [79.22, 30.26]] } },
    { type: 'Feature', properties: { name: 'NH-9 (Tanakpur–Pithoragarh)' }, geometry: { type: 'LineString', coordinates: [[80.11, 29.07], [80.09, 29.39], [80.21, 29.58], [80.42, 29.78]] } },
    { type: 'Feature', properties: { name: 'NH-534 (Kotdwar–Lansdowne–Pauri)' }, geometry: { type: 'LineString', coordinates: [[78.52, 29.75], [78.68, 29.84], [78.72, 29.96], [78.77, 30.15]] } },
    { type: 'Feature', properties: { name: 'NH-34 (Haridwar–Uttarkashi–Gangotri)' }, geometry: { type: 'LineString', coordinates: [[78.16, 29.95], [78.27, 30.09], [78.44, 30.40], [78.44, 30.73], [78.94, 30.99]] } },
  ],
};

export interface Settlement {
  name: string;
  district: string;
  kind: 'town' | 'village';
  lat: number;
  lon: number;
  population: number;
}

export const UTTARAKHAND_SETTLEMENTS: Settlement[] = [
  // Major towns & cities
  { name: 'Dehradun', district: 'Dehradun', kind: 'town', lat: 30.3165, lon: 78.0322, population: 578420 },
  { name: 'Haridwar', district: 'Haridwar', kind: 'town', lat: 29.9457, lon: 78.1642, population: 228832 },
  { name: 'Rishikesh', district: 'Dehradun', kind: 'town', lat: 30.0869, lon: 78.2676, population: 102138 },
  { name: 'Haldwani', district: 'Nainital', kind: 'town', lat: 29.2183, lon: 79.5130, population: 156078 },
  { name: 'Nainital', district: 'Nainital', kind: 'town', lat: 29.3919, lon: 79.4542, population: 41377 },
  { name: 'Almora', district: 'Almora', kind: 'town', lat: 29.5892, lon: 79.6467, population: 34122 },
  { name: 'Pauri', district: 'Pauri Garhwal', kind: 'town', lat: 30.1499, lon: 78.7745, population: 25440 },
  { name: 'Kotdwar', district: 'Pauri Garhwal', kind: 'town', lat: 29.7464, lon: 78.5236, population: 33035 },
  { name: 'Srinagar', district: 'Pauri Garhwal', kind: 'town', lat: 30.2224, lon: 78.7834, population: 20115 },
  { name: 'Ramnagar', district: 'Nainital', kind: 'town', lat: 29.3948, lon: 79.1265, population: 54787 },
  { name: 'Pithoragarh', district: 'Pithoragarh', kind: 'town', lat: 29.5829, lon: 80.2182, population: 56044 },
  { name: 'Uttarkashi', district: 'Uttarkashi', kind: 'town', lat: 30.7268, lon: 78.4354, population: 17475 },
  { name: 'New Tehri', district: 'Tehri Garhwal', kind: 'town', lat: 30.3782, lon: 78.4326, population: 24014 },
  { name: 'Rudraprayag', district: 'Rudraprayag', kind: 'town', lat: 30.2844, lon: 78.9811, population: 9313 },
  { name: 'Gopeshwar', district: 'Chamoli', kind: 'town', lat: 30.4090, lon: 79.3220, population: 21447 },
  { name: 'Bageshwar', district: 'Bageshwar', kind: 'town', lat: 29.8362, lon: 79.7712, population: 9079 },
  { name: 'Champawat', district: 'Champawat', kind: 'town', lat: 29.3358, lon: 80.0910, population: 4801 },
  { name: 'Tanakpur', district: 'Champawat', kind: 'town', lat: 29.0722, lon: 80.1066, population: 17626 },
  { name: 'Mussoorie', district: 'Dehradun', kind: 'town', lat: 30.4598, lon: 78.0644, population: 30118 },
  { name: 'Ranikhet', district: 'Almora', kind: 'town', lat: 29.6434, lon: 79.4322, population: 18886 },

  // Forest-fringe Villages & Ranges (crucial for proximity risk alerts!)
  { name: 'Khirsu Village', district: 'Pauri Garhwal', kind: 'village', lat: 30.1680, lon: 78.8650, population: 1850 },
  { name: 'Pabo Range Village', district: 'Pauri Garhwal', kind: 'village', lat: 30.0890, lon: 78.7580, population: 1420 },
  { name: 'Lansdowne Cantonment', district: 'Pauri Garhwal', kind: 'village', lat: 29.8370, lon: 78.6810, population: 5667 },
  { name: 'Satpuli', district: 'Pauri Garhwal', kind: 'village', lat: 29.9240, lon: 78.7160, population: 2900 },
  { name: 'Thalisain', district: 'Pauri Garhwal', kind: 'village', lat: 30.0320, lon: 79.0510, population: 2400 },
  { name: 'Dhumakot', district: 'Pauri Garhwal', kind: 'village', lat: 29.7480, lon: 78.9950, population: 1350 },
  { name: 'Marchula', district: 'Almora', kind: 'village', lat: 29.6040, lon: 79.1040, population: 980 },
  { name: 'Garjia', district: 'Nainital', kind: 'village', lat: 29.4860, lon: 79.1460, population: 1650 },
  { name: 'Dhikala Range', district: 'Nainital', kind: 'village', lat: 29.5460, lon: 78.8980, population: 420 },
  { name: 'Mohan Village', district: 'Almora', kind: 'village', lat: 29.5450, lon: 79.1150, population: 1120 },
  { name: 'Someshwar', district: 'Almora', kind: 'village', lat: 29.7760, lon: 79.6020, population: 2150 },
  { name: 'Hawalbagh', district: 'Almora', kind: 'village', lat: 29.6280, lon: 79.6340, population: 1780 },
  { name: 'Kausani', district: 'Bageshwar', kind: 'village', lat: 29.8445, lon: 79.6039, population: 2650 },
  { name: 'Binsar Ayarpani', district: 'Almora', kind: 'village', lat: 29.7050, lon: 79.7540, population: 760 },
  { name: 'Mukteshwar', district: 'Nainital', kind: 'village', lat: 29.4720, lon: 79.6480, population: 1940 },
  { name: 'Bhowali', district: 'Nainital', kind: 'village', lat: 29.3830, lon: 79.5140, population: 6309 },
  { name: 'Bhimtal', district: 'Nainital', kind: 'village', lat: 29.3461, lon: 79.5519, population: 7722 },
  { name: 'Motichur', district: 'Dehradun', kind: 'village', lat: 30.0360, lon: 78.1760, population: 3400 },
  { name: 'Thano Forest Village', district: 'Dehradun', kind: 'village', lat: 30.2280, lon: 78.2040, population: 2200 },
  { name: 'Kansrao', district: 'Dehradun', kind: 'village', lat: 30.0880, lon: 78.1380, population: 1180 },
  { name: 'Chilla Range', district: 'Pauri Garhwal', kind: 'village', lat: 29.9720, lon: 78.2150, population: 950 },
  { name: 'Lacchhiwala', district: 'Dehradun', kind: 'village', lat: 30.2050, lon: 78.1280, population: 3100 },
  { name: 'Chakrata', district: 'Dehradun', kind: 'village', lat: 30.7016, lon: 77.8696, population: 5117 },
  { name: 'Purola', district: 'Uttarkashi', kind: 'village', lat: 30.8760, lon: 78.0810, population: 3200 },
  { name: 'Barkot', district: 'Uttarkashi', kind: 'village', lat: 30.8080, lon: 78.2060, population: 6720 },
  { name: 'Bhatwari', district: 'Uttarkashi', kind: 'village', lat: 30.8180, lon: 78.6180, population: 1900 },
  { name: 'Joshimath', district: 'Chamoli', kind: 'village', lat: 30.5506, lon: 79.5660, population: 16709 },
  { name: 'Okhimath', district: 'Rudraprayag', kind: 'village', lat: 30.5170, lon: 79.0970, population: 3100 },
  { name: 'Munsiari', district: 'Pithoragarh', kind: 'village', lat: 30.0680, lon: 80.2380, population: 2800 },
  { name: 'Dharchula', district: 'Pithoragarh', kind: 'village', lat: 29.8470, lon: 80.5440, population: 7039 },
  { name: 'Berinag', district: 'Pithoragarh', kind: 'village', lat: 29.7760, lon: 80.0560, population: 3450 },
  { name: 'Lohaghat', district: 'Champawat', kind: 'village', lat: 29.4020, lon: 80.0880, population: 7926 },
];

export const UTTARAKHAND_SETTLEMENTS_FC: GeoJSON.FeatureCollection = {
  type: 'FeatureCollection',
  features: UTTARAKHAND_SETTLEMENTS.map((s, idx) => ({
    type: 'Feature',
    id: idx + 1,
    properties: {
      name: s.name,
      district: s.district,
      kind: s.kind,
      population: s.population,
    },
    geometry: { type: 'Point', coordinates: [s.lon, s.lat] },
  })),
};

export interface ForestOfficerContact {
  role: string;
  division: string;
  name: string;
  phone: string;
}

export const UTTARAKHAND_CONTACTS: ForestOfficerContact[] = [
  { role: 'Divisional Forest Officer (DFO)', division: 'Dehradun', name: 'DFO Vaibhav Kumar Singh', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Dehradun (Mussoorie)', name: 'DFO Devi Prasad Baluni', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Dehradun (Chakrata)', name: 'DFO Amit Kanwar', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Uttarkashi', name: 'DFO Jeevan Mohan', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Uttarkashi (Tons)', name: 'DFO Ashutosh Singh', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Tehri Garhwal', name: 'DFO Himanshu Bagri', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Pauri Garhwal (Lansdowne)', name: 'DFO Gaurav Verma', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Chamoli (Badrinath)', name: 'DFO Pranali Ramesh', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Chamoli (Nanda Devi)', name: 'DFO Yash Dhoble', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Rudraprayag', name: 'DFO Vineet Kumar', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Rudraprayag (Kedarnath)', name: 'DFO Rajat Suman', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Pithoragarh', name: 'DFO Deepak Singh', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Almora', name: 'DFO Abhimanyu', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Bageshwar', name: 'DFO Prakash Chandra Arya', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Nainital (Haldwani)', name: 'DFO Aditya Ratna', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Udham Singh Nagar (Terai East)', name: 'DFO Rahul Mishra', phone: 'Phone not set' },
  { role: 'Divisional Forest Officer (DFO)', division: 'Udham Singh Nagar (Terai West)', name: 'DFO Puneet Tomar', phone: 'Phone not set' },
  { role: 'Range Forest Officer', division: 'Lansdowne / Pauri', name: 'RFO M. Bisht', phone: '+91-94120-55102' },
  { role: 'Field Director', division: 'Rajaji National Park', name: 'FD S. Negi', phone: '+91-135-262-1669' },
  { role: 'Deputy Director', division: 'Corbett Tiger Reserve', name: 'DD R. Joshi', phone: '+91-5947-251-489' },
  { role: 'State Forest Fire Control Room', division: 'Dehradun HQ', name: 'Uttarakhand FSI Desk', phone: '1800-180-4141' },
];

export function haversineKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371.0088;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(Math.min(1, a)));
}

export function findNearestSettlement(lat: number, lon: number): { settlement: Settlement; distanceKm: number } {
  let best = UTTARAKHAND_SETTLEMENTS[0];
  let bestKm = Infinity;
  for (const s of UTTARAKHAND_SETTLEMENTS) {
    const d = haversineKm(lat, lon, s.lat, s.lon);
    if (d < bestKm) {
      bestKm = d;
      best = s;
    }
  }
  return { settlement: best, distanceKm: Math.round(bestKm * 100) / 100 };
}

export function extractCoords(geom: GeoJSON.Geometry | null | undefined): [number, number] | null {
  if (!geom) return null;
  const pts: Array<[number, number]> = [];
  const walk = (n: unknown) => {
    if (Array.isArray(n) && n.length >= 2 && typeof n[0] === 'number' && typeof n[1] === 'number') {
      pts.push([n[0], n[1]]);
    } else if (Array.isArray(n)) {
      n.forEach(walk);
    }
  };
  if ('coordinates' in geom) walk(geom.coordinates);
  if (!pts.length) return null;
  return [pts.reduce((a, p) => a + p[0], 0) / pts.length, pts.reduce((a, p) => a + p[1], 0) / pts.length];
}

/** Generate a smooth geodesic circle polygon (used for 2 km village risk buffer around fires). */
export function circlePolygonGeoJson(lon: number, lat: number, radiusKm: number, steps = 36): GeoJSON.Polygon {
  const ring: [number, number][] = [];
  const latDeg = radiusKm / 111.195;
  const lonDeg = radiusKm / (111.195 * Math.cos((lat * Math.PI) / 180));
  for (let i = 0; i <= steps; i++) {
    const a = (i / steps) * Math.PI * 2;
    ring.push([lon + Math.cos(a) * lonDeg, lat + Math.sin(a) * latDeg]);
  }
  return { type: 'Polygon', coordinates: [ring] };
}

/** Generate a tapered downwind spread-forecast cone fanning out from the fire origin. */
export function spreadConeGeoJson(
  lon: number,
  lat: number,
  bearingDeg = 45,
  lengthKm = 3.2,
  halfAngleDeg = 22,
  steps = 14,
): GeoJSON.Polygon {
  const ring: [number, number][] = [[lon, lat]];
  const cosLat = Math.cos((lat * Math.PI) / 180);
  const startAngle = bearingDeg - halfAngleDeg;
  const endAngle = bearingDeg + halfAngleDeg;
  for (let i = 0; i <= steps; i++) {
    const deg = startAngle + ((endAngle - startAngle) * i) / steps;
    const rad = (deg * Math.PI) / 180;
    const dNorth = (Math.cos(rad) * lengthKm) / 111.195;
    const dEast = (Math.sin(rad) * lengthKm) / (111.195 * cosLat);
    ring.push([lon + dEast, lat + dNorth]);
  }
  ring.push([lon, lat]);
  return { type: 'Polygon', coordinates: [ring] };
}
