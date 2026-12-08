// XYZ definitions checked against opengeos/qgis-basemaps/qgis_basemaps.py.
export const basemaps={
 esri:{name:'Esri.WorldImagery',url:'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',maxNativeZoom:19,attribution:'Tiles © <a href="https://www.esri.com/">Esri</a> — Source: Esri, Vantor, Earthstar Geographics, and the GIS User Community'},
 google:{name:'Google Hybrid',url:'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',maxNativeZoom:20,attribution:'Map data and imagery © <a href="https://maps.google.com/">Google</a>'},
 topo:{name:'OpenTopoMap',url:'https://a.tile.opentopomap.org/{z}/{x}/{y}.png',maxNativeZoom:17,attribution:'Map data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, SRTM | Map style © <a href="https://opentopomap.org/">OpenTopoMap</a> (<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC-BY-SA</a>)'}
};
export const pointColors={agreement:'#007b78',disagreement:'#cc3927',excluded:'#777',sampled:'#2679a2'};
