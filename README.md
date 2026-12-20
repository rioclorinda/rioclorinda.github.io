# Río Paraguay en Clorinda

Mapa interactivo de exposición estimada a la crecida del río Paraguay en los barrios de Clorinda, Formosa.

**Sitio:** https://rioclorinda.github.io

## Qué muestra

- La altura oficial del río en Puerto Pilcomayo, con sus niveles de alerta (5,35 m) y de evacuación (6,00 m).
- Un simulador de altura: cómo cambia la exposición de cada barrio y sector a medida que sube el río.
- Comparación con las mayores crecidas registradas (1983, 1992, 2016, 2019, 2014 y 1998).
- Defensas y estaciones de bombeo de la ciudad, y los últimos comunicados oficiales.
- Barrios con afectación informada (Municipio, Gobierno de Formosa, Cruz Roja y prensa, con fecha y fuente).
- Teléfonos de emergencia y centros de evacuados informados.
- El análisis se centra en el lado argentino. El lado paraguayo se puede ver como referencia aproximada.

## Actualización

Los datos se revisan solos varias veces al día (cada 30 minutos cuando el entorno `espera` tiene el temporizador) desde la estación automática de Nación en Puerto Pilcomayo (Sistema Nacional de Información Hídrica, mide cada 4 horas), Prefectura Naval Argentina y el INA. Las lecturas automáticas que no coinciden con la escala de Prefectura se descartan y no se muestran. El sitio muestra siempre el dato oficial más reciente. Los partes de Prefectura también se pueden cargar a mano con un issue.

La revisión cada 30 minutos usa el entorno `espera` (Settings > Environments) con un temporizador de 29 minutos: GitHub retiene cada revisión ese tiempo sin usar servidores y al terminar programa la siguiente. Si se corta, el horario de GitHub la reanuda.

## Cómo calcula el mapa

Nivel del agua = altura de la escala de Puerto Pilcomayo + cero oficial de la escala (52,29 m sobre el nivel del mar, Sistema Nacional de Información Hídrica, estación 12606). Se compara con el relieve de AWS Terrain Tiles.

## Aviso importante

Es una **estimación orientativa**. No confirma calles inundadas ni zonas seguras, y no reemplaza a los organismos oficiales. **Ante una emergencia, seguí siempre las indicaciones de Defensa Civil y de las autoridades locales.**

## Fuentes

- Altura del río: [Prefectura Naval Argentina](https://contenidosweb.prefecturanaval.gob.ar/alturas/) · [INA](https://alerta.ina.gob.ar/a5/diario/reporte_diario) · [Sistema Nacional de Información Hídrica](https://snih.hidricosargentina.gob.ar/) (dato automático, sin validar)
- Relieve: [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/)
- Barrios: [ReNaBaP 2023](https://www.argentina.gob.ar/obras-publicas/sisu/renabap/mapa) (CC BY)
- Mapa base: © [colaboradores de OpenStreetMap](https://www.openstreetmap.org/copyright) · Imágenes satelitales © Esri
- Sectores urbanos: Plan Estratégico de Desarrollo Local, Municipio de Clorinda (2007)
