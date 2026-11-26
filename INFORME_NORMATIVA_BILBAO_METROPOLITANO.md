# Normativa Urbanística y Ordenanzas — Gran Bilbao y Zona Minera (5 Municipios)

Recopilación de **PGOU, ordenanzas reguladoras, ordenanzas fiscales y normativa superior** para **Bilbao, Barakaldo, Portugalete, Basauri y Muskiz**, organizada bajo `data/<municipio>/` (`pgou/`, `ordenanzas_reguladoras/`, `ordenanzas_fiscales/`) y `data/superior/` (`estatal/`, `autonomica/`), alineada con los 4 ejes de **RegulAI**:
1. **Estética** (fachadas, rótulos, publicidad exterior, paisaje urbano, aire acondicionado)
2. **Antenas y Telecomunicaciones** (estaciones base, telefonía móvil, radiocomunicación)
3. **Construcción de Edificios** (edificabilidad, alturas, usos, licencias, accesibilidad, urbanización, ICIO)
4. **Eventos y Vía Pública** (ocupación del espacio público, terrazas, txosnas, ruido, tasas de dominio público)

> **Nota práctica:** En Euskadi/Bizkaia, *Construcción* y *Estética básica* viven dentro del **PGOU** (Normas Urbanísticas / Ordenanzas de Edificación), mientras que *Antenas*, *Publicidad/Rótulos* y *Eventos/Vía Pública* suelen regularse en **ordenanzas municipales específicas** y decretos locales, además de leyes transversales (Ley 11/2022 General de Telecomunicaciones y Ley de Espectáculos Públicos y Actividades Recreativas del País Vasco). Las **ordenanzas fiscales** aportan las tasas, cuotas y bonificaciones estructuradas (útiles para cruzar con PostgreSQL).

---

## 1. Bilbao

- **Estado del PGOU:** PGOU vigente aprobado definitivamente en **2022** (BOB 04/04/2022).
- **Carpeta local:** `data/bilbao/`

### Documentos descargados
| Subcarpeta | Archivo | Temas que cubre | Fuente |
|---|---|---|---|
| `pgou/` | `PGOU_Bilbao_Casco_Viejo_Normativa_Urbanistica.pdf` | Estética y construcción en Casco Viejo (Plan Especial) | [Surbisa / Bilbao](https://www.surbisa.eus) |
| `ordenanzas_reguladoras/` | `Ordenanza_Espacio_Publico_Bilbao.pdf` | Eventos, ocupación vía pública, usos y licencias | [Euskadi.eus](https://www.euskadi.eus/contenidos/informacion/ordenanzas_adicciones/es_def/adjuntos/ORDENANZA_ESPACIO_PUBLICO_BILBAO.pdf) |
| `ordenanzas_reguladoras/` | `Compendio_Ordenanzas_Municipales_Antenas.pdf` | Antenas / estaciones base (compendio genérico de referencia, no ordenanza propia de Bilbao) | [EstacionBase](https://www.estacionbase.com/wp-content/uploads/2014/06/ORDENANZAS-MUNICIPALES-DE-ANTENAS.pdf) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_ICIO_Bilbao.pdf` | Impuesto sobre Construcciones, Instalaciones y Obras (ICIO) | [Periódico Bilbao (PDF)](https://periodicobilbao.com/wp-content/uploads/2025/01/cord200605.pdf) |

### Enlaces clave para consulta / descarga adicional
- **PGOU 2022 completo (texto consolidado por Títulos):** [Normatia — PGOU Bilbao 2022](https://normatia.com/es/normativa/pgou-bilbao/2022)
  - *Título III (Ordenación Pormenorizada)* → construcción, usos, edificabilidad.
  - *Título VI (Ordenanzas)* → condiciones estéticas, prohibición de cables grapados en fachada, aire acondicionado visible, telecomunicaciones.
- **Registro oficial de expedientes (Bizkaia):** [Buscador de Planeamiento Urbanístico de Bizkaia](https://www.bizkaia.eus/es/planeamiento-urbanistico-buscador) (filtrar por `BILBAO`).
- **Visor cartográfico de parcelas:** [GeoBilbao](https://www.geobilbao.eus).
- **Normativa municipal adicional a revisar en [bilbao.eus](https://www.bilbao.eus):** *Ordenanza Local sobre instalación de equipos y elementos de telecomunicación (Antenas)* y *Ordenanza Reguladora de las Instalaciones de Publicidad (OPE)*.

---

## 2. Barakaldo

- **Estado del PGOU:** PGOU vigente aprobado en **1999/2000** (BOB n.º 155 de 14/08/2000) con modificaciones puntuales; en tramitación de revisión del **nuevo HAPO/PGOU**.
- **Carpeta local:** `data/barakaldo/`

### Documentos descargados
| Subcarpeta | Archivo | Temas que cubre | Fuente |
|---|---|---|---|
| `pgou/` | `BOB_2000_08_14_PGOU_Barakaldo_Aprobacion.pdf` | Anejo resumen de planeamiento urbanístico (7 págs.) | [Boletín Oficial de Bizkaia](https://www.bizkaia.eus) |
| `pgou/` | `PGOU_Tomo_II_Normas_Generales.pdf` | Tomo II: Normas Generales del PGOU (mod. enero 2023, 111 págs.) | [Barakaldo.eus PGOU](https://www.barakaldo.eus/portal/documents/75453/96b7211a-0c57-4e23-b051-478d882c714a) |
| `pgou/` | `PGOU_Tomo_III_Normas_Edificacion_y_Usos.pdf` | Tomo III: Normas de Edificación y Usos del PGOU (mod. enero 2023, 199 págs.) | [Barakaldo.eus PGOU](https://www.barakaldo.eus/portal/documents/75453/9c3a6bee-7a23-4c9f-b855-8c0ab8027a96) |
| `ordenanzas_reguladoras/` | `Ordenanza_Vallas_Carteleras_Publicitarias.pdf` | Publicidad exterior: vallas, carteleras, monopostes y monolitos (13 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=593#lang=es_es) |
| `ordenanzas_reguladoras/` | `Ordenanzas_Proteccion_Medioambiental_Ruidos.pdf` | Protección medioambiental y ruidos (3 págs.) *(requiere OCR)* | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=593#lang=es_es) |
| `ordenanzas_reguladoras/` | `Ordenanza_Establecimientos_Hosteleria.pdf` | Establecimientos de hostelería y asimilados (128 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=593#lang=es_es) |
| `ordenanzas_reguladoras/` | `Ordenanza_Accesibilidad_Edificios.pdf` | Mejora de condiciones de accesibilidad en edificios (14 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=593#lang=es_es) |
| `ordenanzas_reguladoras/` | `Ordenanza_Terrazas_y_Veladores.pdf` | Terrazas y veladores en vía pública (74 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=593#lang=es_es) |
| `ordenanzas_reguladoras/` | `Ordenanza_Limpieza_Viaria.pdf` | Limpieza viaria (96 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=593#lang=es_es) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_01_General_Gestion_Inspeccion_2026.pdf` | Ordenanza fiscal general de gestión e inspección (2026, 12 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=562#lang=es_es) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_06_ICIO_2026.pdf` | Impuesto sobre Construcciones, Instalaciones y Obras (2026, 7 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=562#lang=es_es) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_07_Dominio_Publico_2026.pdf` | Tasa por utilización privativa / dominio público municipal (2026, 4 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=562#lang=es_es) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_07_Dominio_Publico_Anexo_2026.pdf` | Anexo de tarifas de dominio público (2026, 17 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=562#lang=es_es) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_10_Licencias_Apertura_2026.pdf` | Tasa por licencia de apertura de establecimientos (2026, 4 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=562#lang=es_es) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_11_Control_Actividades_2026.pdf` | Tasa por control administrativo de actividades e instalaciones (2026, 5 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=562#lang=es_es) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_12_Servicios_Urbanisticos_2026.pdf` | Tasa por prestación de servicios urbanísticos y medioambientales (2026, 10 págs.) | [SIBAE Barakaldo](https://www.barakaldo.eus/OficinaVirtualBarakaldo/tramites/accesoOpendata.do?id=562#lang=es_es) |

### Enlaces clave para consulta / descarga adicional
- **Portal de Planeamiento y Revisión del PGOU:** [Urbanismo y Planeamiento — Barakaldo](https://www.barakaldo.eus/portal/web/planeamiento-y-gestion/planeamiento-y-gestion)
- **Aprobación provisional del nuevo PGOU:** [Documento de Aprobación Provisional](https://www.barakaldo.eus/portal/web/planeamiento-y-gestion/aprobacion-provisional-del-documento-del-plan-general)
- **Registro oficial de tomos y modificaciones puntuales:** [Buscador de Planeamiento Urbanístico de Bizkaia](https://www.bizkaia.eus/es/planeamiento-urbanistico-buscador) (filtrar por `BARAKALDO`).
- **Ordenanzas sectoriales y fiscales en [barakaldo.eus](https://www.barakaldo.eus):** *Ordenanza de Terrazas y Veladores*, *Ordenanza de Publicidad Exterior (OPE)* y *Ordenanzas Fiscales (ICIO y ocupación de vía pública)*.

---

## 3. Portugalete

- **Estado del PGOU:** PGOU vigente (2010) con modificaciones puntuales y actualización en curso de su ordenanza de telecomunicaciones (adaptación a 4G/5G y Ley 11/2022).
- **Carpeta local:** `data/portugalete/`

### Documentos descargados
| Subcarpeta | Archivo | Temas que cubre | Fuente |
|---|---|---|---|
| `pgou/` | `PGOU_Tomo_II_Normativa_Urbanistica.pdf` | Construcción, usos, ordenación urbanística (196 págs.) | [Portugalete.org HAPO/PGOU](https://www.portugalete.org/eu-ES/Zerbitzuak/HirigintzaetaObrak/HAPO/Tomo%20II%20Normativa.pdf) |
| `ordenanzas_reguladoras/` | `Ordenanza_Edificacion_y_Urbanizacion.pdf` | Construcción, estética de fachadas y ocupación de obra *(requiere OCR)* | [Portugalete.org Ordenanzas](https://www.portugalete.org/es-ES/Ayuntamiento/normativa_ona/Ordenanzas%20municipales/0_1811_1_.pdf) |
| `ordenanzas_reguladoras/` | `Ordenanza_Vallas_Publicidad.pdf` | Estética, vallas y elementos publicitarios *(requiere OCR)* | [Portugalete.org Ordenanzas](https://www.portugalete.org/es-ES/Ayuntamiento/normativa_ona/Ordenanzas%20municipales/0_1804_1.pdf) |
| `ordenanzas_reguladoras/` | `Modif_Ordenanza_Instalacion_Actividades.pdf` | Licencias de actividades e instalaciones *(requiere OCR)* | [Portugalete.org Ordenanzas](https://www.portugalete.org/es-ES/Ayuntamiento/normativa_ona/Ordenanzas%20municipales/0_1798_1.pdf) |
| `ordenanzas_reguladoras/` | `Ordenanza_Accesibilidad.pdf` | Condiciones de accesibilidad en edificación y vía pública | [Portugalete.org Ordenanzas](https://www.portugalete.org/es-ES/Ayuntamiento/normativa_ona/Ordenanzas%20municipales/0_2788_1_.pdf) |
| `ordenanzas_fiscales/` | `Ordenanzas_Fiscales_y_Precios_Publicos_2025.pdf` | Compendio general de ordenanzas fiscales y precios públicos 2025 (163 págs.) | [Portugalete.org Fiscales](https://www.portugalete.org/es-ES/Ayuntamiento/normativa_ona/ordenanzas_fiscales_2023/20250915-ordenanzas-fiscales-precios-publicos-2025.pdf) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_08_Dominio_Publico_Terrazas.pdf` | Tasas por ocupación del dominio público y terrazas (Epígrafe B.2) | [Portugalete.org Fiscales](https://www.portugalete.org/es-ES/Ayuntamiento/normativa_ona/Ordenanzas%20fiscales%202014/0_3015_1_2014.pdf) |

### Enlaces clave para consulta / descarga adicional
- **Página oficial del PGOU y modificaciones:** [PGOU — Portugalete](https://www.portugalete.org/es-ES/VivirenPortugalete/UrbanismoyObras/Paginas/PGOU.aspx)
- **Listado paginado de Ordenanzas Municipales:** [Ordenanzas Municipales — Portugalete](https://www.portugalete.org/es-ES/Ayuntamiento/normativa_ona/Paginas/Ordenanzasmunicipales_berria.aspx)
- **Actualización de Ordenanza de Telecomunicaciones (5G):** [Informe de consulta previa (PDF)](https://www.portugalete.org/es-ES/Ayuntamiento/avisos/Tablon%202016/20251021-informe-consulta-previa.pdf)

---

## 4. Basauri

- **Estado del PGOU (HAPO):** Aprobado definitivamente en **diciembre de 2020** (con modificaciones puntuales posteriores).
- **Carpeta local:** `data/basauri/`

### Documentos descargados
| Subcarpeta | Archivo | Temas que cubre | Fuente |
|---|---|---|---|
| `pgou/` | `PGOU_Normativa_Urbanistica.pdf` | Construcción, estética básica, usos y parámetros (287 págs.) | [Basauri.eus PGOU](https://www.basauri.eus/sites/basauri/files/2023-05/02_normativabasauri_apdef_reducido.pdf) |
| `ordenanzas_reguladoras/` | `Ordenanza_Infraestructuras_Radiocomunicacion_Antenas.pdf` | Antenas e infraestructuras de radiocomunicación | [Basauri.eus Ordenanzas](https://www.basauri.eus/sites/basauri/files/2023-04/ordenanza_radiocomunicaciones_es.pdf) |
| `ordenanzas_reguladoras/` | `Ordenanza_Espacio_Publico.pdf` | Uso, ocupación y convivencia en vía pública / eventos | [Basauri.eus Ordenanzas](https://www.basauri.eus/sites/basauri/files/2023-04/web_ordenanza_reguladora_espacio_publico.pdf) |
| `ordenanzas_reguladoras/` | `Ordenanza_Terrazas_Hosteleria.pdf` | Terrazas y ocupación hostelera | [Basauri.eus Ordenanzas](https://www.basauri.eus/sites/basauri/files/2023-04/ordenanza_terrazas_hosteleria_castellano.pdf) |
| `ordenanzas_reguladoras/` | `Reglamento_Txosnas_Eventos.pdf` | Regulación de txosnas en fiestas y eventos | [Basauri.eus Ordenanzas](https://www.basauri.eus/sites/basauri/files/2023-04/reglamento_txosnas.pdf) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_06_ICIO.pdf` | Modificación ICIO (BOB 12/11/2024) | [Basauri.eus Fiscales](https://www.basauri.eus/sites/basauri/files/2024-11/bob_no_218_12-11-2024.pdf) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_07_Servicios_Urbanisticos.pdf` | Tasa por servicios y documentación urbanística | [Basauri.eus Fiscales](https://www.basauri.eus/sites/basauri/files/2023-04/of_2012_07_tservicio_documentacion_urbanistica.pdf) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_16_Dominio_Publico.pdf` | Tasas por utilización privativa del dominio público | [Basauri.eus Fiscales](https://www.basauri.eus/sites/basauri/files/2023-04/of_2013_16_tocup.pdf) |
| `ordenanzas_fiscales/` | `Ordenanza_Fiscal_16G_Telefonia_Movil.pdf` | Tasa por aprovechamiento del dominio público (telefonía móvil) *(requiere OCR)* | [Basauri.eus Fiscales](https://www.basauri.eus/sites/basauri/files/2023-04/of_16g_2009.pdf) |

### Enlaces clave para consulta adicional
- **Portal del PGOU y modificaciones puntuales:** [PGOU — Basauri](https://www.basauri.eus/es/pgou)
- **Catálogo completo de Reglamentos y Ordenanzas:** [Ordenanzas — Basauri](https://www.basauri.eus/es/reglamentos-y-ordenanzas-municipales)

---

## 5. Muskiz

- **Estado del Planeamiento:** **Normas Subsidiarias de Planeamiento** (aprobadas en 1992, publicadas en BOB n.º 32 de 09/02/1993).
- **Carpeta local:** `data/muskiz/`

### Documentos descargados
| Subcarpeta | Archivo | Temas que cubre | Fuente / Notas |
|---|---|---|---|
| `pgou/` | `Normas subsidiarias 1993.pdf` | Normas urbanísticas generales, alturas, usos, estética básica (44 págs.) | BOB 09/02/1993 *(pág. 44 incluye inicio de Lanestosa; revisar antes de indexar)* |
| `pgou/` | `Urb_planeamiento_municipal.pdf` | Reglamento del Consejo Asesor de Planeamiento Municipal (21 págs.) | [Muskiz.org](https://www.muskiz.org/es-ES/Ayuntamiento/Normativa-municipal/Paginas/Ord_Otrasordenanzas.aspx) |
| `ordenanzas_reguladoras/` | `Ordenanzas fachadas.pdf` | Ayudas a rehabilitación de fachadas; el **Anexo III** regula estética y ornato | Ayuntamiento de Muskiz (feb. 2003) |
| `ordenanzas_reguladoras/` | `Ordenanza_Ascensores.pdf` | Ayudas económicas para instalación de ascensores (5 págs.) | [Muskiz.org](https://www.muskiz.org/es-ES/Ayuntamiento/Normativa-municipal/Paginas/Ord_Otrasordenanzas.aspx) |
| `ordenanzas_reguladoras/` | `ordenanzas_ruidos_y_vibraciones.pdf` | Ordenanza de ruidos y vibraciones (BOB n.º 128, 04/07/2013) | *(Contiene el BOB completo en euskera, 138 págs.; Muskiz en págs. 50–77)* |
| `ordenanzas_reguladoras/` | `Texto definitivo Ordenanza reguladora de los espacios multiusos txoko.pdf` | Uso y cesión de espacios multiusos municipales (*Barbadun txokogunea*) | BOB 02/10/2024 *(fuera de vía pública)* |
| `ordenanzas_reguladoras/` | `ordenanza residuos.pdf` | Recogida y gestión de residuos domésticos y comerciales | BOB 13/05/2025 *(fuera de los 4 ejes)* |
| `ordenanzas_fiscales/` | `5.- ORDENANZA FISCAL MUNICIPAL REGULADORA DEL IMPUESTO DE INSTALACIONES CONSTRUCCIONES Y OBRAS.pdf` | ICIO vigente desde 01/01/2025 | Ayuntamiento de Muskiz |
| `ordenanzas_fiscales/` | `7.- ORDENANZA FISCAL MUNICIPAL REGULADORA DE LAS TASAS PRESTACION SERVICIOS PÚBLICOS Y REALIZACIÓN DE ACTIVIDADES ADMINISTRATIVAS 2026.pdf` | Tasas por servicios públicos y licencias de apertura (2026) | Ayuntamiento de Muskiz |
| `ordenanzas_fiscales/` | `9.- ORDENANZA FISCAL MUNICIPAL REGULADORA DE LAS TASAS POR UTILIZACIÓN PRIVATIVA O APROVECHAMIENTO ESPECIAL DEL DOMINIO PÚBLICO 2026.pdf` | Tasas por terrazas, puestos/barracas, vados y dominio público (2026) | Ayuntamiento de Muskiz |

> **Nota para RAG (escalado jerárquico):** Muskiz carece de ordenanzas locales específicas de *Antenas/Telecomunicaciones* y *Publicidad Exterior*, lo que permite validar el escalado automático hacia normativa foral, autonómica y estatal.

---

## 6. Normativa Superior (Estatal y Autonómica)

- **Carpeta local:** `data/superior/`

### Documentos descargados
| Subcarpeta | Archivo | Temas que cubre | Fuente |
|---|---|---|---|
| `estatal/` | `Ley_11_2022_General_Telecomunicaciones.pdf` | Ley 11/2022, de 28 de junio, General de Telecomunicaciones (147 págs., texto consolidado) | [BOE-A-2022-10757](https://www.boe.es/buscar/pdf/2022/BOE-A-2022-10757-consolidado.pdf) |
| `autonomica/` | `Ley_2_2006_Suelo_y_Urbanismo_Pais_Vasco.pdf` | Ley 2/2006, de 30 de junio, de Suelo y Urbanismo del País Vasco (125 págs., texto consolidado) | [BOE-A-2011-17400](https://www.boe.es/buscar/pdf/2011/BOE-A-2011-17400-consolidado.pdf) |
| `autonomica/` | `Ley_10_2015_Espectaculos_Publicos_Pais_Vasco.pdf` | Ley 10/2015, de 23 de diciembre, de Espectáculos Públicos y Actividades Recreativas (43 págs., texto consolidado) | [BOE-A-2016-729](https://www.boe.es/buscar/pdf/2016/BOE-A-2016-729-consolidado.pdf) |
