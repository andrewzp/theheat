"""Per-product serving-leg contracts for the wired source inventory.

Advisory metadata only. It grants no claim permission, activation, source
qualification or production availability. Dated primary-document facts cover
only named products; incomplete quota/rights and costs stay explicit. Importing or exporting performs no adapter import,
network, environment/credential read or state mutation.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, replace
import hashlib
import json
import re
from typing import Any

from src.data.source_registry import CONTRACTS as REGISTRY_CONTRACTS
from src.data.source_registry import SCHEMA_VERSION as REGISTRY_SCHEMA_VERSION

LEGACY_SCHEMA = "theheat.source-product-contracts/v1"
PREVIOUS_SCHEMA = "theheat.source-product-contracts/v2"
GPM_SCHEMA = "theheat.source-product-contracts/v3"
GHCN_SCHEMA = "theheat.source-product-contracts/v4"
NOMINATION_SCHEMA = "theheat.source-product-contracts/v5"
CRW_CADENCE_SCHEMA = "theheat.source-product-contracts/v6"
CRW_REUSE_SCHEMA = "theheat.source-product-contracts/v7"
FIRMS_QUOTA_SCHEMA = "theheat.source-product-contracts/v8"
GHCN_REUSE_SCHEMA = "theheat.source-product-contracts/v9"
NINO12_SCHEMA = "theheat.source-product-contracts/v11"
INA_SCHEMA = "theheat.source-product-contracts/v12"
ECCC_SCHEMA = "theheat.source-product-contracts/v13"
CGE_SCHEMA = "theheat.source-product-contracts/v14"
ECCC_PUBLIC_SCHEMA = "theheat.source-product-contracts/v15"
NWS_RAIN_SCHEMA = "theheat.source-product-contracts/v16"
RIVER_OBSERVED_SCHEMA = "theheat.source-product-contracts/v17"
JMA_SNOW_CONTRACT_SCHEMA = "theheat.source-product-contracts/v18"
NWS_SNOW_CONTRACT_SCHEMA = "theheat.source-product-contracts/v19"
ASUNCION_CONTRACT_SCHEMA = "theheat.source-product-contracts/v20"
GWIS_CONTRACT_SCHEMA = "theheat.source-product-contracts/v21"
WIS2_CONTRACT_SCHEMA = "theheat.source-product-contracts/v22"
MATO_CONTRACT_SCHEMA = "theheat.source-product-contracts/v23"
ECCC_PRESSURE_CONTRACT_SCHEMA = "theheat.source-product-contracts/v24"
SANEWS_CONTRACT_SCHEMA = "theheat.source-product-contracts/v25"
ARPAE_CONTRACT_SCHEMA = "theheat.source-product-contracts/v26"
SPC_CONTRACT_SCHEMA = "theheat.source-product-contracts/v27"
SCHEMA = "theheat.source-product-contracts/v28"
_SCHEMAS = frozenset({LEGACY_SCHEMA, PREVIOUS_SCHEMA, GPM_SCHEMA, GHCN_SCHEMA, NOMINATION_SCHEMA,
                      CRW_CADENCE_SCHEMA, CRW_REUSE_SCHEMA, FIRMS_QUOTA_SCHEMA, GHCN_REUSE_SCHEMA, NINO12_SCHEMA, INA_SCHEMA, ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA})
_EXPANDED_INVENTORY_SCHEMAS = frozenset({NOMINATION_SCHEMA, CRW_CADENCE_SCHEMA, CRW_REUSE_SCHEMA,
                                       FIRMS_QUOTA_SCHEMA, GHCN_REUSE_SCHEMA, NINO12_SCHEMA, INA_SCHEMA, ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA})
_OBSERVED_RIVER_PRODUCTS = frozenset({"river_gauges.usgs_v1_gage_height", "river_gauges.nwps_observed_stage"})
_DISCOVERY_PRODUCT = "open_meteo_extreme_signals.ghcn_daily_access_hints"
_ARCHIVE_OBSERVATIONS = "open_meteo_extreme_signals.ghcn_archive_observations"
_V5_PRODUCTS = frozenset({_DISCOVERY_PRODUCT, _ARCHIVE_OBSERVATIONS})
_JMA_72H_PRODUCT = "jma_snow_records.amedas_72h_snowfall"
_NINO12_SOURCE = "nino12_monthly_record"
PURPOSE = "product_and_serving_leg_inventory_not_activation_or_claim_permission"
UNKNOWN_FIELDS = ("provider_cadence", "provider_quota", "reuse_rights", "cost")

# Exact public documentation snapshots, read 18 November 2026. These identities
# bind the reviewed documents, not current service, weather truth or permission.
_AWC_DOC = ("https://aviationweather.gov/data/api/",
            "0878d71049f7d391c5ea8e04b07e7bfdf17e863e898c70dc2e97bbd03eb23a86")
_NWS_DOC = ("https://www.weather.gov/disclaimer",
            "c08c1597ebd52b31e3ba749f76d2217c290dcd16dc894cb4c109655566ecbbd1")
_NIFC_ITEM_DOC = (
    "https://www.arcgis.com/sharing/rest/content/items/4181a117dc9e43db8598533e29972015?f=pjson",
    "2431ef268c3e0e941d018e6153155074965ba3543a6c15c0e5235045e8f1ba29")
_NIFC_LAYER_DOC = (
    "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
    "WFIGS_Incident_Locations_Current/FeatureServer/0?f=pjson",
    "a53be1fe171c7856cf9717f64a46ecb69046ac5b754ce5206c70f8aa4b66fcaf")
_GPM_DAILY_DOC = (
    "https://cmr.earthdata.nasa.gov/search/concepts/C2723754859-GES_DISC.umm_json",
    "207b5af8100c8bf7fe5d8d7d9830917bff1ba52ea7c01592c791dce095aee684")
_GPM_POLICY_DOC = ("https://gpm.nasa.gov/data/policy",
                   "7d1324d0298c7b19e56d33876a787d16606d78c66915a118647a5cc8e496aeb3")
_GPM_CHECKED_AT = "2026-11-18T11:28:57Z"
_GHCN_DAILY_DOC = (
    "https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily",
    "fcc22f1e025b3002df6ae09867d70375691b839da616f39a7120519131bf7fb0")
_GHCN_CHECKED_AT = "2026-11-21T07:47:37Z"
_GHCN_USE_DOC = ("https://www.ncei.noaa.gov/pub/data/cdo/documentation/GHCND_documentation.pdf",
                 "d67e69ce657d175dd301c2b9cdb162ff5be95327c9247f82235b1228577d717b")
_GHCN_README_DOC = ("https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt",
                    "0e4e6f0e6947cf1add884c328a01760f31c56ef5fb86b85ed57dd5dc4c4aeaa6")
_GHCN_USE_CHECKED_AT = "2026-11-24T19:01:10Z"
_CRW_SSTA_DOC = ("https://coralreefwatch.noaa.gov/product/5km/methodology.php",
                 "402f7b1c4629bdec4e2749e37351826e8e202bd8900afa9fd9ad415b02f66273")
_CRW_CHECKED_AT = "2026-11-22T01:46:45Z"
_CRW_REUSE_DOC = ("https://coralreefwatch.noaa.gov/satellite/docs/recommendations_crw_citation.php",
                 "eaf0a271b96c1950eb5897691a8f56899cba5c9c97316216421b0f645c59f93a")
_CRW_REUSE_CHECKED_AT = "2026-11-22T02:59:20Z"
_CRW_REUSE_PRODUCTS = {
    "ocean_sst_anomaly.coastwatch_erddap": "noaa_crw.ssta_daily_v3_1",
    "ocean_sst_anomaly.noaa_star_nc": "noaa_crw.ssta_daily_v3_1",
    "coral_dhw.crw_virtual_station": "noaa_crw.regional_virtual_stations",
    "coral_dhw.crw_erddap": "noaa_crw.dhw_daily_v3_1",
}
_FIRMS_AREA_DOC = ("https://firms.modaps.eosdis.nasa.gov/api/area/",
                   "cf7e8c1a26561bd42f4829ae6b45c697195d4ff24798f3be6aa2242ad14fcb64")
_FIRMS_CHECKED_AT = "2026-11-22T05:08:14Z"
_FIRMS_AREA_PRODUCTS = {
    f"firms.{name}": f"nasa_firms.{name}"
    for name in ("viirs_noaa21_nrt", "viirs_noaa20_nrt", "modis_nrt")
}


def _provider_fact(status, summary, limits, *references, checked_at="2026-11-18T07:44:10Z"):
    return {"status": status, "checked_at": checked_at, "summary": summary,
            "limits": limits, "references": [{"url": url, "sha256": sha} for url, sha in references]}


def _provider_fields(leg: ProductLeg, *, schema=SCHEMA) -> dict[str, Any]:
    """Detached, finite documentation facts; never caller-supplied grants."""
    fields: dict[str, Any] = {field: None for field in UNKNOWN_FIELDS}
    if type(schema) is not str or schema not in _SCHEMAS:
        raise ValueError("source_product_export_schema")
    if schema == LEGACY_SCHEMA:
        return fields
    product_id = leg.product_id
    if (schema in {MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA} and product_id == "mato_grosso_flood.statewide_flood_assessment"
            and (leg.provider, leg.upstream) == ("gov_ms", "gov_ms.statewide_flood_assessment")):
        fields["reuse_rights"] = _provider_fact(
            "documented", "The state press agency permits attributed reuse of its public reporting.",
            "Credit the issuing agency and retain the source link. TheHeat uses reported facts and no agency imagery.",
            ("https://agenciadenoticias.ms.gov.br/imprensa/",
             "6e7d69e60acfa08b62397261a623eea2b831378b9b5484ab9ddb73c5c4629648"),
            checked_at="2026-12-22T00:09:04Z",
        )
    if product_id in {"awc_observed.metar_observations", "awc_observed.station_catalogue"}:
        station = product_id == "awc_observed.station_catalogue"
        upstream = "noaa_awc.station_catalogue" if station else "noaa_awc.metar"
        if (leg.provider, leg.upstream) != ("noaa_awc", upstream):
            return fields
        fields["provider_cadence"] = _provider_fact(
            "documented", "Station catalogue cache updates once a day." if station else
            "Full METAR cache updates once a minute; most individual METARs update hourly.",
            "Publication schedule, not an uptime promise or fresh individual observation.", _AWC_DOC)
        if not station:
            fields["provider_quota"] = _provider_fact(
                "partial", "REST API documentation limits requests to 100 per minute.",
                "REST portion only; dedicated cache limits, quota scope and reserved capacity remain unverified.", _AWC_DOC)
        fields["reuse_rights"] = _provider_fact(
            "partial", "NWS material has public-domain use conditions, with separate third-party provisions.",
            "Per-product third-party or international origin and logo or imagery scope are not cleared here.", _NWS_DOC)
    elif product_id in {"fire_footprint.wfigs_incidents", "newsworthiness.nifc_incidents"}:
        if (leg.provider, leg.upstream) != ("nifc_wfigs", "nifc.wfigs_incident_locations_current"):
            return fields
        fields["provider_cadence"] = _provider_fact(
            "documented", "IRWIN synchronization occurs every 5 minutes; fall-off rules are enforced hourly.",
            "Not the size measurement time, a promise each incident changed or a service guarantee.", _NIFC_ITEM_DOC)
        fields["provider_quota"] = _provider_fact(
            "partial", "The exact layer reports maxRecordCount 2000.",
            "Default response-row limit, not a request-rate quota or complete census; other query modes and rate quota remain unverified.",
            _NIFC_LAYER_DOC)
        fields["reuse_rights"] = _provider_fact(
            "partial", "Published item terms disclaim accuracy, completeness and fitness.",
            "No affirmative reuse license for every contributing dataset or base map is established by this metadata.",
            _NIFC_ITEM_DOC)
    elif schema in {GPM_SCHEMA, GHCN_SCHEMA, NOMINATION_SCHEMA, CRW_CADENCE_SCHEMA, CRW_REUSE_SCHEMA,
                    FIRMS_QUOTA_SCHEMA, GHCN_REUSE_SCHEMA, NINO12_SCHEMA, INA_SCHEMA, ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA} and product_id in {"gpm_imerg.imerg_late_opendap", "gpm_imerg.imerg_late_grid_datapool"}:
        if (leg.provider, leg.upstream) != ("nasa_gesdisc", "nasa_gesdisc.gpm_3imergdl_07"):
            return fields
        fields["provider_cadence"] = _provider_fact(
            "documented", "The Late daily product follows the last half-hourly input by minutes; "
            "target availability is no earlier than 14 hours after the UTC day closes.",
            "A documented latency target, not an availability guarantee or current observation. "
            "The daily mean rate (mm/day) scales valid half-hourly rates by 24; "
            "it does not certify 48 valid samples or a station accumulation.",
            _GPM_DAILY_DOC, checked_at=_GPM_CHECKED_AT)
        fields["reuse_rights"] = _provider_fact(
            "partial", "GPM describes processed data as freely available and asks users to acknowledge the specific dataset.",
            "Dataset access and citation guidance only; account entitlement, route availability and "
            "third-party maps, logos or imagery are not cleared here.",
            _GPM_DAILY_DOC, _GPM_POLICY_DOC, checked_at=_GPM_CHECKED_AT)
    elif schema in {GHCN_SCHEMA, NOMINATION_SCHEMA, CRW_CADENCE_SCHEMA, CRW_REUSE_SCHEMA,
                    FIRMS_QUOTA_SCHEMA, GHCN_REUSE_SCHEMA, NINO12_SCHEMA, INA_SCHEMA, ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA} and product_id in {"open_meteo_extreme_signals.ghcn_daily",
                                             "open_meteo_extreme_signals.ghcn_station_history", _ARCHIVE_OBSERVATIONS}:
        upstream = ("noaa_ncei.ghcn_daily_superghcnd_diff" if product_id.endswith(".ghcn_daily")
                    else "noaa_ncei.ghcn_daily_station_archive")
        if (leg.provider, leg.upstream) != ("noaa_ncei_ghcn", upstream):
            return fields
        fields["provider_cadence"] = _provider_fact(
            "documented", "GHCN-Daily receives daily integrated updates and is reconstructed each weekend.",
            "Dataset processing, not each station's reporting clock or an availability/freshness guarantee. "
            "Values and QC flags can change after archive-quality inputs arrive; no publication-time certainty.",
            _GHCN_DAILY_DOC, checked_at=_GHCN_CHECKED_AT)
        if schema in {GHCN_REUSE_SCHEMA, NINO12_SCHEMA, INA_SCHEMA, ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}:
            fields["reuse_rights"] = _provider_fact(
                "partial", "GHCN-Daily requests citation of the dataset version, subset and access date. "
                "Its hosted documentation describes non-commercial use alongside international commercial-use/re-export restrictions.",
                "The use PDF was last modified in 2016 and also restricts onward provision of non-US data or derived products. "
                "Country-specific and current applicability remain unqualified. This is not blanket social-publication "
                "or commercial reuse clearance, nor clearance of third-party images. No route access, quota, cost, "
                "source truth, claim permission or publication activation is established.",
                _GHCN_USE_DOC, _GHCN_README_DOC, checked_at=_GHCN_USE_CHECKED_AT)
    elif schema in {CRW_CADENCE_SCHEMA, CRW_REUSE_SCHEMA, FIRMS_QUOTA_SCHEMA, GHCN_REUSE_SCHEMA, NINO12_SCHEMA, INA_SCHEMA, ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA} and product_id in {"ocean_sst_anomaly.coastwatch_erddap", "ocean_sst_anomaly.noaa_star_nc"}:
        if (leg.provider, leg.upstream) != ("noaa_crw", "noaa_crw.ssta_daily_v3_1"):
            return fields
        fields["provider_cadence"] = _provider_fact(
            "documented", "CRW v3.1 global 5 km SST anomaly data and images are updated daily.",
            "Product production frequency, not a route delivery clock, each cell's observation time "
            "or a freshness, access or uptime guarantee.",
            _CRW_SSTA_DOC, checked_at=_CRW_CHECKED_AT)
    if (schema in {CRW_REUSE_SCHEMA, FIRMS_QUOTA_SCHEMA, GHCN_REUSE_SCHEMA, NINO12_SCHEMA, INA_SCHEMA, ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA} and product_id in _CRW_REUSE_PRODUCTS
            and (leg.provider, leg.upstream) == ("noaa_crw", _CRW_REUSE_PRODUCTS[product_id])):
        fields["reuse_rights"] = _provider_fact(
            "partial", "CRW internet data are freely available to the public; "
            "CRW website content is public domain and freely distributable; "
            "NOAA Coral Reef Watch credit and dataset citation are requested.",
            "Redistribution rights for separately served material remain unresolved where identity with CRW website content is unestablished. "
            "No independent clearance of third-party layers, logos or linked publications. "
            "No service access, quota, cost, scientific qualification or publication activation is established.",
            _CRW_REUSE_DOC, checked_at=_CRW_REUSE_CHECKED_AT)
    if (schema in {FIRMS_QUOTA_SCHEMA, GHCN_REUSE_SCHEMA, NINO12_SCHEMA, INA_SCHEMA, ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA} and product_id in _FIRMS_AREA_PRODUCTS
            and (leg.provider, leg.upstream) == ("nasa_firms", _FIRMS_AREA_PRODUCTS[product_id])):
        fields["provider_quota"] = _provider_fact(
            "partial", "The FIRMS area API documents a default MAP_KEY allowance of 5000 transactions "
            "per 10-minute interval; larger queries may consume multiple transactions.",
            "Published default, not this key's actual negotiated allowance or remaining balance. "
            "Not a one-HTTP-request-one-transaction rule, reserved capacity, shared runtime enforcement, "
            "cost guarantee or current availability. This quota does not grant source qualification, "
            "reuse rights or independent serving hosts.",
            _FIRMS_AREA_DOC, checked_at=_FIRMS_CHECKED_AT)
    return fields

DATA_KINDS = frozenset({
    "observed_station", "forecast_model", "reanalysis", "satellite_derived", "expert_analysis",
    "official_warning", "official_event_report", "source_reported_impact", "official_reference",
    "derived_index", "derived_combination", "discovery",
})
ROLES = frozenset({
    "primary", "alternate_route", "alternate_product", "witness", "component",
    "reference", "corroboration", "cache", "retired", "unresolved",
})
STATUSES = frozenset({"wired", "conditional", "retired", "unresolved"})
# A provider may only declare the data kinds it can actually supply. A model
# provider can therefore never be relabelled as station observation.
PROVIDER_KINDS = {
    "open_meteo": frozenset({"forecast_model", "reanalysis"}),
    "noaa_ncei_ghcn": frozenset({"observed_station"}),
    "noaa_ncei_discovery": frozenset({"discovery"}),
    "nasa_firms": frozenset({"satellite_derived"}),
    "noaa_nesdis_hms": frozenset({"satellite_derived"}),
    "us_drought_monitor": frozenset({"expert_analysis"}),
    "nifc_wfigs": frozenset({"official_event_report", "source_reported_impact"}),
    "noaa_gml": frozenset({"observed_station", "derived_index"}),
    "nws": frozenset({"official_warning", "official_event_report"}),
    "jma": frozenset({"observed_station"}),
    "meteofrance": frozenset({"observed_station"}),
    "nhc": frozenset({"official_warning"}),
    "jtwc": frozenset({"official_warning"}),
    "gdacs": frozenset({"official_event_report"}),
    "usgs_earthquake": frozenset({"official_event_report"}),
    "copernicus_ems": frozenset({"official_event_report"}),
    "copernicus_gwis": frozenset({"satellite_derived"}),
    "copernicus_c3s": frozenset({"reanalysis"}),
    "nsidc": frozenset({"satellite_derived", "observed_station"}),
    "osi_saf": frozenset({"satellite_derived"}),
    "noaa_cpc": frozenset({"derived_index"}),
    "noaa_psl": frozenset({"derived_index"}),
    "climate_reanalyzer": frozenset({"satellite_derived"}),
    "noaa_crw": frozenset({"satellite_derived"}),
    "openaq": frozenset({"observed_station"}),
    "noaa_coops": frozenset({"observed_station"}),
    "noaa_awc": frozenset({"observed_station", "official_reference"}),
    "usgs_nwis": frozenset({"observed_station"}),
    "noaa_nwps": frozenset({"official_reference", "forecast_model"}),
    "ina_pna": frozenset({"observed_station"}),
    "mades": frozenset({"observed_station"}),
    "arpae": frozenset({"observed_station"}),
    "eccc": frozenset({"official_event_report"}),
    "cge": frozenset({"official_event_report"}),
    "gov_ms": frozenset({"official_event_report"}),
    "nasa_gesdisc": frozenset({"satellite_derived"}),
    "nasa_jpl_grace": frozenset({"satellite_derived"}),
    "nasa_ozone_watch": frozenset({"satellite_derived"}),
    "grounded_search": frozenset({"discovery"}),
    "sanews": frozenset({"discovery"}),
    "reliefweb": frozenset({"source_reported_impact"}),
    "theheat_retained": frozenset({"derived_combination", "reanalysis", "official_reference"}),
    # This names the actual supplied-packet input, never its upstream issuer or
    # an authenticated provider. Nomination/currentness remain story boundaries.
    "nominated_input": frozenset({"official_warning"}),
    # W05 national services: only owner-supplied retained packets; access unverified.
    "aemet": frozenset({"observed_station"}),
    "imd": frozenset({"observed_station"}),
    "saws": frozenset({"observed_station"}),
}
# Upstream product keys are namespaced by their provider, so a leg cannot borrow
# another provider's product (or kind) by relabelling.
PROVIDER_NAMESPACES = {
    "open_meteo": "open_meteo", "noaa_ncei_ghcn": "noaa_ncei", "noaa_ncei_discovery": "noaa_ncei", "nasa_firms": "nasa_firms",
    "noaa_nesdis_hms": "noaa_nesdis", "us_drought_monitor": "usdm", "nifc_wfigs": "nifc", "noaa_gml": "noaa_gml",
    "nws": "nws", "jma": "jma", "meteofrance": "meteofrance", "nhc": "nhc", "jtwc": "jtwc", "gdacs": "gdacs", "usgs_earthquake": "usgs",
    "copernicus_ems": "copernicus_ems", "copernicus_gwis": "gdacs", "copernicus_c3s": "copernicus_c3s", "nsidc": "nsidc", "osi_saf": "osi_saf", "noaa_cpc": "noaa_cpc",
    "noaa_psl": "noaa_psl", "climate_reanalyzer": "climate_reanalyzer", "noaa_crw": "noaa_crw", "openaq": "openaq",
    "noaa_coops": "noaa_coops", "noaa_awc": "noaa_awc", "usgs_nwis": "usgs_nwis", "noaa_nwps": "noaa_nwps", "nasa_gesdisc": "nasa_gesdisc",
    "ina_pna": "ina_pna", "mades": "mades", "eccc": "eccc", "cge": "cge", "gov_ms": "gov_ms",
    "sanews": "sanews", "arpae": "arpae",
    "nasa_jpl_grace": "nasa_jpl", "nasa_ozone_watch": "nasa_ozone_watch", "grounded_search": "grounded_search",
    "reliefweb": "reliefweb", "theheat_retained": "theheat", "nominated_input": "theheat_supplied",
    "aemet": "aemet", "imd": "imd", "saws": "saws",
}
# Each restriction is either advisory (only the accepted registry claim limit
# states it) or enforced by named checks scoped to the products they actually
# see. A product outside every scope keeps the restriction with enforcement
# "unresolved": a symbol elsewhere in the code base is not enforcement. Neither
# basis is a new grant.
_ADVISORY = "src/data/source_registry.py:CONTRACTS"
ADVISORY = "advisory"
_CLAIMS = "src/two_bot/scientific_claims.py:scientific_claim_failures"
_GHCN_HISTORY = "src/data/ghcn.py:record_comparison_qualified"
# forecast_as_observation: bundles marked as forecast evidence, model fallback or air quality.
_FORECAST_MARKED = ("open_meteo_extreme_signals.om_forecast", "ocean.marine_forecast", "air_quality.cams_pm25",
                    "air_quality.cams_dust")
_MODEL_FALLBACK = ("gpm_imerg.open_meteo_witness", "river_gauges.open_meteo_flood")
_RUNNER = "src/orchestrator/sources/{0}.py:run_{0}"
# Runners that record status "degraded" with the serving label for these legs.
_LABELLED_DEGRADED = (
    *((f"gdacs.subtype_witness_{name}", _RUNNER.format("gdacs")) for name in ("usgs", "nhc", "jtwc")),
    ("copernicus_ems.frontend_api", _RUNNER.format("copernicus_ems")),
    ("river_gauges.open_meteo_flood", _RUNNER.format("river_gauges")),
    ("sea_ice.osi_saf_arctic", _RUNNER.format("sea_ice")), ("sea_ice.osi_saf_antarctic", _RUNNER.format("sea_ice")),
    *((f"firms.{name}", _RUNNER.format("firms")) for name in ("viirs_noaa20_nrt", "modis_nrt", "noaa_hms")),
    ("gpm_imerg.open_meteo_witness", _RUNNER.format("gpm_imerg")),
    ("coral_dhw.crw_erddap", _RUNNER.format("coral_dhw")),
    ("jtwc.plain_rss", "src/orchestrator/cyclones.py:_process_cyclone_source"),
)
# Runners that record a retained last-good serving as "degraded", never success.
_CACHE_DEGRADED = tuple((source, _RUNNER.format(source)) for source in (
    "co2", "enso", "sea_ice", "ozone_hole", "nsidc_snow", "climate_indices", "ice_mass"))
RESTRICTIONS: dict[str, tuple[str, Any]] = {
    "airport_pair_not_record": ("Two exact same-time reported airport temperatures, not a record, ranking or forecast.",
                               (("awc_observed", "src/data/awc_observed.py:current_bundle_hold"),)),
    "not_station_observation": ("A model, reanalysis or satellite value is not a station measurement.",
                                tuple((selector, _CLAIMS) for selector in (*_FORECAST_MARKED, *_MODEL_FALLBACK))),
    "forecast_not_outcome": ("A forecast or warning does not prove the forecast impact occurred.",
                             tuple((selector, _CLAIMS) for selector in _FORECAST_MARKED)),
    "no_landfall_inference": ("Advisory positions and forecast points do not establish landfall.",
                              (("nhc", _CLAIMS), ("jtwc", _CLAIMS), ("gdacs", _CLAIMS))),
    "alternate_not_primary_recovery": ("An alternate or witness serving is degraded service, not primary recovery.",
                                       _LABELLED_DEGRADED),
    "cache_not_current_availability": ("A retained last-good value is not current provider availability.",
                                       _CACHE_DEGRADED),
    "reference_not_reading": ("A baseline, threshold or climatology is comparison input, not a new reading.",
                              (("open_meteo_extreme_signals.om_era5_archive",
                                "src/data/world_thresholds.py:record_comparison_qualification"),
                               ("open_meteo_extreme_signals.ghcn_station_history", _GHCN_HISTORY))),
    "record_needs_qualified_history": ("A record claim needs a qualified history for that station product.",
                                       (("open_meteo_extreme_signals.ghcn_daily", _GHCN_HISTORY),
                                        ("open_meteo_extreme_signals.ghcn_station_history", _GHCN_HISTORY),
                                        (_ARCHIVE_OBSERVATIONS, _GHCN_HISTORY),
                                        ("regional_observed",
                                         "src/data/temperature_evidence.py:temperature_claim_failures"))),
    "threshold_not_record": ("A trigger threshold is not an archive record.", (("gpm_imerg", _CLAIMS),)),
    "ambiguous_episode_held": ("Conflicting current GDACS episodes stay held; no episode is chosen.",
                               (("gdacs.georss", "src/data/gdacs_intake.py:reconcile"),)),
    "aq_window_contract": ("Air-quality windows must pass their model-window contract.",
                           tuple((selector, "src/data/air_quality_evidence.py:bundle_failures")
                                 for selector in ("air_quality.cams_pm25", "air_quality.cams_dust"))),
    "crw_climatology_contract": ("CRW anomalies keep their product climatology and sample bounds.",
                                 (("ocean_sst_anomaly", "src/two_bot/evidence_contract.py:audit_story_bundle"),)),
    "thermal_receipt_contract": ("Thermal detections need a consistent source minute and receipt.",
                                 (("firms.viirs_noaa21_nrt", "src/data/fire_evidence.py:fire_bundle_failures"),)),
    "association_not_shared_footprint": ("Paired products keep their own dates and footprints; a configured "
                                         "association is not a shared footprint or simultaneous event.",
                                         (("synthesis_fire_drought_heat.marine_compound",
                                           "src/editorial/marine_evidence.py:claim_failures"),)),
    "publisher_monthly_finding_scope": ("Attribute the completed-month finding and its comparison baseline to C3S; "
                                        "not an annual prediction or independent global reconstruction.",
                                        (("c3s_monthly", "src/data/c3s_monthly.py:bundle_failures"),)),
    "reported_not_adjudicated": ("A reported area, alert or activation is not an adjudicated impact total.", ADVISORY),
    "nifc_reported_size_contract": ("The attributed incident-size report keeps its own size, unit, identity and modification clock; not a measured burn perimeter.",
                                     (("fire_footprint.wfigs_incidents", "src/data/fire_footprint.py:report_bundle_hold"),)),
    "detection_not_cause_or_area": ("A thermal detection is not burned area, cause or casualties.", ADVISORY),
    "index_not_local_incident": ("An index or series milestone is not a local incident.", ADVISORY),
    "discovery_not_qualified": ("A discovery result is not a qualified candidate or event census.", ADVISORY),
    "crw_heat_stress_not_bleaching": ("Coral heat stress is not observed bleaching or reef death.", ADVISORY),
    "co_occurrence_not_causation": ("A derived overlap does not establish causation.", ADVISORY),
    "region_sample_not_census": ("Sampled points or regions are not complete geographic coverage.", ADVISORY),
}
_KIND_REQUIRES = {
    "forecast_model": {"not_station_observation"},
    "reanalysis": {"not_station_observation"},
    "satellite_derived": {"not_station_observation"},
    "expert_analysis": {"not_station_observation"},
    "official_warning": {"forecast_not_outcome"},
    "official_event_report": {"reported_not_adjudicated"},
    "source_reported_impact": {"reported_not_adjudicated"},
    "official_reference": {"reference_not_reading"},
    "derived_index": {"index_not_local_incident"},
    "derived_combination": {"co_occurrence_not_causation"},
    "discovery": {"discovery_not_qualified"},
    "observed_station": {"record_needs_qualified_history"},
}
_ROLE_REQUIRES = {
    "alternate_route": {"alternate_not_primary_recovery"},
    "alternate_product": {"alternate_not_primary_recovery"},
    "witness": {"alternate_not_primary_recovery"},
    "cache": {"cache_not_current_availability"},
    "reference": {"reference_not_reading"},
}
_SERVING_ROLES = frozenset({"alternate_route", "alternate_product", "witness", "cache"})
_ID = re.compile(r"[a-z][a-z0-9_]{0,79}\Z")
_PRODUCT_ID = re.compile(r"[a-z][a-z0-9_]{0,79}\.[a-z][a-z0-9_]{0,79}\Z")
_CODE_REF = re.compile(r"src/[a-zA-Z0-9_/]+\.py:[A-Za-z_][A-Za-z0-9_]*\Z")
_UPSTREAM = re.compile(r"[a-z][a-z0-9_]{0,63}\.[a-z0-9][a-z0-9_]{0,79}\Z")


@dataclass(frozen=True)
class ProductLeg:
    product_id: str
    source_id: str
    chain: str
    role: str
    status: str
    provider: str
    upstream: str
    data_kind: str
    health_keys: tuple[str, ...]
    runtime_leg_label: str | None
    product: str
    geographic_limit: str
    time_limit: str
    units_limit: str
    provenance: str
    request_bound: str
    disposition: str
    claim_restrictions: tuple[str, ...]
    code_refs: tuple[str, ...]
    claim_permissions: tuple[str, ...] = ()


_NOT_STATION = ("not_station_observation",)
_ALT = ("alternate_not_primary_recovery",)
_CACHE_TEXT = "Latest retained value only, bounded by the collector's last-good age limit."


def _leg(source_id, leg, chain, role, provider, upstream, kind, product, geo, time_limit, units, provenance,
         restrictions, refs, *, health=None, runtime=None, status="wired", bound="", disposition=""):
    return ProductLeg(f"{source_id}.{leg}", source_id, chain, role, status, provider, upstream, kind,
                      health or (source_id,), runtime, product, geo, time_limit, units, provenance, bound,
                      disposition, tuple(restrictions), tuple(refs))


def _cache(source_id, chain, kind, provider, upstream, refs, *, health=None, leg="last_good_cache"):
    restrictions = ("cache_not_current_availability", *sorted(_KIND_REQUIRES[kind]))
    return _leg(source_id, leg, chain, "cache", provider, upstream, kind, "Retained last-good reading",
                "Same as the product it retains.", _CACHE_TEXT, "Same as the retained product.",
                "Compact last-good payload written after a successful collection.", restrictions, refs,
                health=health, runtime="last_good")


LEGS: tuple[ProductLeg, ...] = (
    _leg("c3s_monthly", "completed_month_report", "monthly_report", "primary", "copernicus_c3s",
         "copernicus_c3s.era5_monthly_publisher_report", "reanalysis", "Published completed-month C3S ERA5 finding",
         "Global monthly average in the publisher's ERA5 analysis; not station coverage.",
         "Previous completed calendar month; retrieval is not measurement time.", "degrees C and monthly anomaly",
         "Fixed official C3S report page; retained selected finding and response hashes.",
         ("not_station_observation", "publisher_monthly_finding_scope"),
         ("src/data/c3s_monthly.py:fetch_report", "src/data/c3s_monthly.py:validate_bundle"),
         status="conditional", disposition="Explicit operator nomination in observed-report mode; required checks and current-source rereads remain.",
         bound="One fixed report GET per acquisition or recheck; 10s socket timeout, 1MiB, no redirects or retries."),
    _leg("official_warning", "nominated_packet", "supplied_warning", "primary", "nominated_input",
         "theheat_supplied.official_warning_v1", "official_warning", "Exact nominated warning packet v1",
         "Only the nominated source's anchored place; no provider-wide coverage.",
         "Aware issue/capture/expiry and independently current matching revision.", "Attributed warning statement",
         "Exact retained source with separately configured issuer/origin nomination; not authenticated by this inventory.",
         ("forecast_not_outcome", "region_sample_not_census"),
         ("src/orchestrator/sources/official_warning.py:run_official_warning_source",
          "src/editorial/warning_runtime.py:guard_warning_story"),
         status="conditional", disposition="Default absent; explicit trusted source and editorial nomination required.",
         bound="No source acquisition; existing generation call and output bounds apply."),
    # 1. GHCN observed station path versus the Open-Meteo forecast/model path.
    _leg("open_meteo_extreme_signals", "om_forecast", "forecast", "primary", "open_meteo",
         "open_meteo.best_match_forecast_daily", "forecast_model", "Best-match daily forecast",
         "Configured cities only.", "Forecast valid date; collection time is not measurement time.", "degrees C",
         "Open-Meteo best-match forecast product.", ("not_station_observation", "forecast_not_outcome"),
         ("src/data/open_meteo.py:fetch_forecasts_batch", "src/data/temperature_evidence.py:FORECAST_PRODUCT")),
    _leg("open_meteo_extreme_signals", "om_era5_archive", "forecast", "reference", "open_meteo",
         "open_meteo.era5_archive_daily", "reanalysis", "ERA5 daily archive climatology",
         "Configured cities; request-count-limited warm set.", "Archive cutoff and baseline period.", "degrees C",
         "ERA5 reanalysis through the Open-Meteo archive.", ("not_station_observation", "reference_not_reading"),
         ("src/data/open_meteo.py:fetch_archive_daily", "src/data/world_thresholds.py:record_comparison_qualification"),
         bound="Warm refresh is request-count-limited per run; not a spending cap."),
    _leg("open_meteo_extreme_signals", "ghcn_daily", "station", "primary", "noaa_ncei_ghcn",
         "noaa_ncei.ghcn_daily_superghcnd_diff", "observed_station", "GHCN-Daily station observations",
         "Stations returned in the daily diff; not every country.", "Station source-calendar day; not a UTC interval.",
         "degrees C", "NOAA NCEI GHCN-Daily diff files.", ("record_needs_qualified_history",),
         ("src/data/ghcn.py:_fetch_diff", "src/data/ghcn.py:record_comparison_qualified"), status="conditional",
         disposition="Separately gated GHCN supply path; existing qualification rules decide each station."),
    _leg("open_meteo_extreme_signals", "ghcn_station_history", "station", "reference", "noaa_ncei_ghcn",
         "noaa_ncei.ghcn_daily_station_archive", "observed_station", "GHCN-Daily station history",
         "Individual stations checked by the GHCN path.", "Archive cutoff and minimum archive years.", "degrees C",
         "NOAA NCEI per-station archive.", ("record_needs_qualified_history", "reference_not_reading"),
         ("src/data/ghcn.py:_fetch_station_archive", "src/data/ghcn.py:record_comparison_qualified"),
         status="conditional", disposition="Used only by the separately gated GHCN record comparison."),
    _leg("open_meteo_extreme_signals", "ghcn_archive_observations", "station", "alternate_route", "noaa_ncei_ghcn",
         "noaa_ncei.ghcn_daily_station_archive", "observed_station", "Current values in verified GHCN station archives",
         "At most20selected station archives; not every active station or country.",
         "Original station source-calendar day, bounded age and actual QC; not the lookup day or a UTC interval.",
         "Original .dly TMAX/TMIN tenths of degreesC converted by the existing parser.",
         "Current observations and history read from the same original NOAA archive; not an independent source.",
         ("record_needs_qualified_history", "alternate_not_primary_recovery"),
         ("src/data/ghcn.py:_verified_archive_observations", "src/data/ghcn.py:_thresholds_from_verified_archive",
          "src/data/ghcn.py:record_comparison_qualified"), status="conditional",
         bound="Shares the existing20archive cap with history verification; no additional archive request budget.",
         disposition="Only a complete no-diff-payload outcome may reuse independently parsed archive readings. "
             "A failed diff remains failed; lookup hints grant no permission."),
    _leg("open_meteo_extreme_signals", "ghcn_daily_access_hints", "station_discovery", "primary", "noaa_ncei_discovery",
         "noaa_ncei.daily_summaries_discovery_hints", "discovery", "Untrusted NOAA station nominations",
         "Active untracked registered stations returned by a bounded lookup; not a global census.",
         "At most four source-calendar days plus the requested current day; response schema/availability unverified.",
         "Metric temperature values requested only as nomination hints; never supplied as observations.",
         "NOAA's documented daily-summaries service; only original station archives supply facts.",
         ("discovery_not_qualified", "not_station_observation", "record_needs_qualified_history"),
         ("src/data/ghcn_discovery.py:fetch_nominations", "src/data/ghcn.py:check_extreme_signals_for_stations"),
         status="conditional", bound="One additional counted GET, no redirect or retry, at most32MiB; "
             "only after complete captured404s and with available archive slots. Existing20archive cap unchanged.",
         disposition="Nomination-only fallback in the existing legacy GHCN collector; cold starts and retained runtimes excluded. "
             "No source recovery, rights, quota, current schema or coverage qualification is established."),
    # 2. GPM full grid, bounded OPeNDAP fallback and Open-Meteo model witness.
    _leg("gpm_imerg", "imerg_late_opendap", "imerg_late", "primary", "nasa_gesdisc",
         "nasa_gesdisc.gpm_3imergdl_07", "satellite_derived", "IMERG Late daily (V07) point subsets",
         "Rotating canonical window of configured cities.", "Product date; walks back over unpublished dates.",
         "mm per day", "NASA GES DISC OPeNDAP point subsets.", (*_NOT_STATION, "threshold_not_record"),
         ("src/data/gpm_imerg.py:_fetch_city_precip", "src/data/gpm_imerg.py:_network_watchlist"),
         bound="At most 75 per-city network requests per leg per run; not a spending cap."),
    _leg("gpm_imerg", "imerg_late_grid_datapool", "imerg_late", "alternate_route", "nasa_gesdisc",
         "nasa_gesdisc.gpm_3imergdl_07", "satellite_derived", "IMERG Late daily (V07) full grid",
         "Whole qualified watchlist from one downloaded grid.", "Product date; walks back over unpublished dates.",
         "mm per day", "NASA GES DISC data pool grid file.", (*_NOT_STATION, *_ALT, "threshold_not_record"),
         ("src/data/gpm_imerg.py:_fetch_grid_bytes_datapool", "src/data/gpm_imerg.py:_subset_grid"),
         status="conditional", disposition="Selected only by the configured grid source.",
         bound="One grid download per walkback candidate."),
    _leg("gpm_imerg", "imerg_late_grid_s3", "imerg_late", "alternate_route", "nasa_gesdisc",
         "nasa_gesdisc.gpm_3imergdl_07", "satellite_derived", "IMERG Late daily (V07) full grid",
         "Whole qualified watchlist from one downloaded grid.", "Product date; walks back over unpublished dates.",
         "mm per day", "NASA GES DISC cloud bucket grid file.", (*_NOT_STATION, *_ALT, "threshold_not_record"),
         ("src/data/gpm_imerg.py:_fetch_grid_bytes_s3", "src/data/gpm_imerg.py:_gpm_grid_source_chain"),
         status="conditional", disposition="Selected only by deliberate configuration; same-region execution needed.",
         bound="One grid download per walkback candidate."),
    _leg("gpm_imerg", "open_meteo_witness", "imerg_late", "witness", "open_meteo",
         "open_meteo.forecast_ensemble_precipitation", "forecast_model", "Model precipitation with ensemble agreement",
         "Same rotating window; disagreeing cities are omitted.", "Previous UTC day from the fixed selection date.",
         "mm per day", "Open-Meteo deterministic forecast with ensemble agreement.",
         (*_NOT_STATION, *_ALT, "threshold_not_record"),
         ("src/data/gpm_imerg.py:_fetch_precip_open_meteo", "src/data/gpm_imerg.py:_open_meteo_precip_with_agreement"),
         runtime="open_meteo", bound="At most 75 witness points per run; not a spending cap."),
    _leg("gpm_imerg", "imerg_final_reference", "imerg_final", "retired", "nasa_gesdisc",
         "nasa_gesdisc.gpm_3imergdf_07", "satellite_derived", "IMERG Final daily (V07)",
         "Not collected by the alerts runner.", "Months of latency; archive reference only.", "mm per day",
         "NASA GES DISC Final product path retained in code.", _NOT_STATION,
         ("src/data/gpm_imerg.py:FINAL_OPENDAP_BASE",), status="retired",
         disposition="Archive reference path only; Barrow granule/gauge reconciliation remains unresolved."),
    _leg("nhc_advisory", "current_storms_index", "nhc_advisory", "component", "nhc", "nhc.current_storms_json",
         "official_warning", "CurrentStorms index row", "Only the nominated storm.",
         "Index issuance must equal the bulletin issue; never file update time.", "As stated in the index",
         "Fixed www.nhc.noaa.gov CurrentStorms.json confirming the nominated storm and advisory are current.",
         ("forecast_not_outcome", "no_landfall_inference"),
         ("src/data/nhc_advisory.py:read_capture", "src/editorial/nhc_advisory.py:index_row"),
         status="conditional", disposition="Default absent; explicit operator nomination and opt-in flag required.",
         bound="Two fixed requests per current read, 32 per command or trial phase; no redirects or retries."),
    _leg("nhc_advisory", "public_advisory_bulletin", "nhc_advisory", "primary", "nhc", "nhc.public_advisory_text",
         "official_warning", "Public advisory bulletin bytes", "Only the nominated hazard paragraph and place.",
         "Non-future issue at most 6 h old; operator recheck deadline at most 60 min after capture; no NHC expiry.",
         "As stated in the product", "Exact pre-formatted bulletin bytes from the fixed www.nhc.noaa.gov MIATCP{bin}.shtml page.",
         ("forecast_not_outcome", "no_landfall_inference"),
         ("src/data/nhc_advisory.py:read_capture", "src/editorial/nhc_advisory.py:parse_bulletin",
          "src/editorial/nhc_advisory_runtime.py:guard_advisory_story"),
         status="conditional", disposition="Default absent; explicit operator nomination and opt-in flag required.",
         bound="Bulletin at most 16 KiB; page at most 8 MiB; index at most 128 KiB."),
    # 3. NHC index versus retained advisory text products; JTWC serving RSS legs.
    _leg("nhc", "current_storms_index", "nhc", "primary", "nhc", "nhc.current_storms_json", "official_warning",
         "CurrentStorms index", "Atlantic and East Pacific active storms.", "Storm issue time; never file update time.",
         "kt, mb, degrees", "NHC CurrentStorms index rows.", ("forecast_not_outcome", "no_landfall_inference"),
         ("src/data/nhc.py:fetch_active_cyclones", "src/data/nhc.py:_parse_active_storm")),
    _leg("nhc", "public_advisory_text", "nhc_public", "component", "nhc", "nhc.public_advisory_text",
         "official_warning", "Public advisory text", "Storms named by the index.", "Product issuance in the advisory.",
         "As stated in the product", "NHC public advisory text product.", ("forecast_not_outcome", "no_landfall_inference"),
         ("src/data/nhc.py:_fetch_advisory_text",)),
    _leg("nhc", "forecast_advisory_text", "nhc_forecast", "component", "nhc", "nhc.forecast_advisory_tcm",
         "official_warning", "Forecast/advisory track text", "Storms named by the index.",
         "Forecast valid times; future points are forecasts.", "kt, degrees",
         "NHC forecast/advisory text, retained with exact bytes when observed.",
         ("forecast_not_outcome", "no_landfall_inference"),
         ("src/data/nhc.py:_fetch_advisory_text", "src/orchestrator/cyclone_episodes.py:CycloneEpisodeLane")),
    _leg("jtwc", "enhanced_rss", "jtwc", "primary", "jtwc", "jtwc.rss_enhanced", "official_warning",
         "Enhanced RSS warnings", "JTWC areas of responsibility represented in the RSS.", "Warning issue time.",
         "kt, degrees", "JTWC enhanced RSS layout.", ("forecast_not_outcome", "no_landfall_inference"),
         ("src/data/jtwc.py:fetch_active_cyclones", "src/data/jtwc.py:parse_rss")),
    _leg("jtwc", "plain_rss", "jtwc", "alternate_route", "jtwc", "jtwc.rss_plain", "official_warning",
         "Plain RSS warnings", "JTWC areas of responsibility represented in the RSS.", "Warning issue time.",
         "kt, degrees", "JTWC plain RSS layout.", ("forecast_not_outcome", "no_landfall_inference", *_ALT),
         ("src/data/jtwc.py:JTWC_PLAIN_RSS_LEG",), runtime="plain_rss"),
    _leg("jtwc", "warning_text", "jtwc_text", "component", "jtwc", "jtwc.warning_product_text", "official_warning",
         "Warning product text", "Warnings linked from the serving RSS.", "Warning issue time.", "kt, degrees",
         "JTWC warning text linked from the RSS item.", ("forecast_not_outcome", "no_landfall_inference"),
         ("src/data/jtwc.py:_fetch_product_text",)),
    # 4. GDACS current routes and ambiguous-episode containment.
    _leg("gdacs", "georss", "gdacs", "primary", "gdacs", "gdacs.georss", "official_event_report",
         "Limited GeoRSS product", "Configured alert levels in the returned feed.",
         "Publication clock and explicit current episode only.", "Alert level and source magnitude fields",
         "GDACS GeoRSS feed.", ("reported_not_adjudicated", "ambiguous_episode_held"),
         ("src/data/gdacs.py:_fetch_disasters_primary", "src/data/gdacs_intake.py:reconcile")),
    _leg("gdacs", "map_api", "gdacs_map", "retired", "gdacs", "gdacs.events_map_api", "official_event_report",
         "Events MAP API", "Not requested.", "Not applicable while withdrawn.", "Not applicable",
         "GDACS MAP route retained only as a parser.", ("reported_not_adjudicated",),
         ("src/data/gdacs.py:_events_from_features",), status="retired",
         disposition="Withdrawn pending qualification; never probed by the current primary."),
    *(
        _leg("gdacs", f"subtype_witness_{name}", "gdacs", "witness", provider, upstream, kind, label,
             scope, "Each upstream product's own time.", "As in the upstream product", provenance,
             ("reported_not_adjudicated", *_ALT, *extra), ("src/data/gdacs.py:_fetch_subtype_witnesses",),
             runtime="subtype_witnesses")
        for name, provider, upstream, kind, label, scope, provenance, extra in (
            ("usgs", "usgs_earthquake", "usgs.significant_day_feed", "official_event_report",
             "Earthquake subtype witness", "Earthquake subtype only.", "Reuses the USGS significant feed.", ()),
            ("nhc", "nhc", "nhc.current_storms_json", "official_warning", "Cyclone subtype witness",
             "Tropical-cyclone subtype only.", "Reuses the NHC CurrentStorms index.",
             ("forecast_not_outcome", "no_landfall_inference")),
            ("jtwc", "jtwc", "jtwc.rss_enhanced", "official_warning", "Cyclone subtype witness",
             "Tropical-cyclone subtype only.", "Reuses the JTWC warning RSS.",
             ("forecast_not_outcome", "no_landfall_inference")),
        )
    ),
    _leg("gdacs", "reliefweb_witness", "gdacs_reliefweb", "unresolved", "reliefweb", "reliefweb.disasters",
         "source_reported_impact", "Disaster reports", "Not requested.", "Not applicable.", "Not applicable",
         "No wired ReliefWeb route.", ("reported_not_adjudicated",), ("src/data/gdacs.py:_fetch_subtype_witnesses",),
         status="unresolved", disposition="Blocked on provider application approval; no route is wired."),
    # 5. FIRMS available instrument legs and retired S-NPP.
    _leg("firms", "viirs_noaa21_nrt", "firms", "primary", "nasa_firms", "nasa_firms.viirs_noaa21_nrt",
         "satellite_derived", "VIIRS NOAA-21 NRT detections", "Configured cluster selection.",
         "Acquisition minute; not fire start time.", "MW (FRP), confidence class", "NASA FIRMS area API.",
         (*_NOT_STATION, "detection_not_cause_or_area", "thermal_receipt_contract"),
         ("src/data/firms.py:fetch_fires", "src/data/fire_source_contract.py:parse_record")),
    _leg("firms", "viirs_noaa20_nrt", "firms", "alternate_product", "nasa_firms", "nasa_firms.viirs_noaa20_nrt",
         "satellite_derived", "VIIRS NOAA-20 NRT detections", "Same host and selection.",
         "Acquisition minute; not fire start time.", "MW (FRP), confidence class", "NASA FIRMS area API.",
         (*_NOT_STATION, "detection_not_cause_or_area", *_ALT), ("src/data/firms.py:_fetch_fires_product_chain",),
         runtime="VIIRS_NOAA20_NRT"),
    _leg("firms", "modis_nrt", "firms", "alternate_product", "nasa_firms", "nasa_firms.modis_nrt",
         "satellite_derived", "MODIS NRT detections", "Same host and selection.",
         "Acquisition minute; not fire start time.", "MW (FRP), confidence class", "NASA FIRMS area API.",
         (*_NOT_STATION, "detection_not_cause_or_area", *_ALT), ("src/data/firms.py:_fetch_fires_product_chain",),
         runtime="MODIS_NRT"),
    _leg("firms", "noaa_hms", "firms", "witness", "noaa_nesdis_hms", "noaa_nesdis.hms_fire_points",
         "satellite_derived", "HMS fire points", "North American box only; nothing outside it.",
         "Source minute on the daily file.", "MW (FRP) where supplied", "NOAA NESDIS HMS text file.",
         (*_NOT_STATION, "detection_not_cause_or_area", *_ALT), ("src/data/firms.py:_fetch_fires_hms",),
         runtime="noaa_hms"),
    _leg("firms", "viirs_snpp_nrt", "firms_snpp", "retired", "nasa_firms", "nasa_firms.viirs_snpp_nrt",
         "satellite_derived", "VIIRS S-NPP NRT detections", "Not collected.", "Historical receipts only.",
         "MW (FRP)", "Retained product enum for historical receipts.", (*_NOT_STATION, "detection_not_cause_or_area"),
         ("src/data/fire_source_contract.py:FIRMS_PRODUCTS", "src/data/firms.py:fetch_fires"), status="retired",
         disposition="Active collection refuses S-NPP; historical receipts stay readable."),
    # 6. CRW primary/alternate products and their point/region/climatology limits.
    _leg("ocean_sst_anomaly", "coastwatch_erddap", "crw_ssta", "primary", "noaa_crw", "noaa_crw.ssta_daily_v3_1",
         "satellite_derived", "CRW SST anomaly (5 km)", "Configured regional boxes; valid sampled cells only.",
         "Product day; CRW climatology baseline.", "degrees C anomaly", "NOAA CoastWatch ERDDAP grid.",
         (*_NOT_STATION, "crw_climatology_contract", "region_sample_not_census"),
         ("src/data/ocean_sst_anomaly.py:_fetch_region_sample_strict", "src/data/crw_contract.py:decode_csv")),
    _leg("ocean_sst_anomaly", "noaa_star_nc", "crw_ssta", "alternate_route", "noaa_crw", "noaa_crw.ssta_daily_v3_1",
         "satellite_derived", "CRW SST anomaly native file", "Same regional boxes from the native file.",
         "Product day; CRW climatology baseline.", "degrees C anomaly", "NOAA STAR native netCDF.",
         (*_NOT_STATION, "crw_climatology_contract", "region_sample_not_census", *_ALT),
         ("src/data/ocean_sst_anomaly.py:_fetch_noaa_star_ssta_samples_strict",), runtime="noaa_star_nc"),
    _leg("coral_dhw", "crw_virtual_station", "crw_dhw", "primary", "noaa_crw", "noaa_crw.regional_virtual_stations",
         "satellite_derived", "CRW regional virtual-station DHW", "Active regional virtual stations.",
         "Station product date.", "degree heating weeks", "NOAA CRW virtual-station files.",
         (*_NOT_STATION, "crw_heat_stress_not_bleaching", "region_sample_not_census"),
         ("src/data/coral_dhw.py:_fetch_coral_dhw_primary", "src/data/coral_regional_contract.py:decode_station")),
    _leg("coral_dhw", "crw_erddap", "crw_dhw", "alternate_product", "noaa_crw", "noaa_crw.dhw_daily_v3_1",
         "satellite_derived", "CRW DHW grid points", "Fixed point list, not the regional product.",
         "Grid day; can lag the regional index.", "degree heating weeks", "NOAA CoastWatch ERDDAP grid points.",
         (*_NOT_STATION, "crw_heat_stress_not_bleaching", "region_sample_not_census", *_ALT),
         ("src/data/coral_dhw.py:_fetch_coral_dhw_erddap", "src/data/coral_source_contract.py:decode_point"),
         runtime="crw_erddap"),
    # 7. AQ PM2.5, dust and optional station corroboration, with distinct availability.
    _leg("air_quality", "cams_pm25", "aq_pm25", "primary", "open_meteo", "open_meteo.cams_air_quality",
         "forecast_model", "CAMS PM2.5 window", "Configured cities; PM2.5 lane flag.",
         "Model window valid hours.", "micrograms per cubic metre", "CAMS estimates through Open-Meteo.",
         (*_NOT_STATION, "forecast_not_outcome", "aq_window_contract"),
         ("src/data/air_quality.py:detect_pm25_hazard", "src/data/air_quality_availability.py:source_status"),
         status="conditional", disposition="Enabled by the PM2.5 lane flag; availability reported per lane."),
    _leg("air_quality", "cams_dust", "aq_dust", "primary", "open_meteo", "open_meteo.cams_air_quality",
         "forecast_model", "CAMS dust window", "Configured cities; dust lane flag.", "Model window valid hours.",
         "micrograms per cubic metre", "CAMS estimates through Open-Meteo.",
         (*_NOT_STATION, "forecast_not_outcome", "aq_window_contract"),
         ("src/data/air_quality.py:detect_dust_event", "src/data/air_quality_availability.py:source_status"),
         status="conditional", disposition="Enabled by the dust lane flag; dust is not proof of smoke or cause."),
    _leg("air_quality", "openaq_pm25", "aq_pm25", "corroboration", "openaq", "openaq.latest_pm25",
         "observed_station", "OpenAQ latest PM2.5", "Nearest reporting station, when configured.",
         "Station reading time.", "micrograms per cubic metre", "OpenAQ latest measurements.",
         ("record_needs_qualified_history",), ("src/data/openaq.py:fetch_latest_pm25",), status="conditional",
         disposition="Optional; absent configuration means no station corroboration."),
)


def _single(source_id, leg, provider, upstream, kind, product, geo, units, provenance, refs, *,
            restrictions=(), health=None, time_limit="Product's own date or valid period.", status="wired",
            disposition="", chain=None, role="primary", runtime=None, bound=""):
    required = set(_KIND_REQUIRES[kind]) | set(restrictions)
    return _leg(source_id, leg, chain or source_id, role, provider, upstream, kind, product, geo, time_limit,
                units, provenance, tuple(sorted(required)), refs, health=health, runtime=runtime,
                status=status, disposition=disposition, bound=bound)


# Every other adapter in the frozen accepted-base inventory, including the leaderboard.
LEGS += (
    _single("awc_observed", "metar_observations", "noaa_awc", "noaa_awc.metar",
            "observed_station", "Decoded METAR temperature observations", "Two explicitly named reporting airports.",
            "degrees C at the same UTC instant", "NOAA Aviation Weather Center global METAR cache and exact historical API query.",
            ("src/data/awc_observed.py:nominate", "src/data/awc_observed.py:current_bundle_hold"),
            restrictions=("airport_pair_not_record", "region_sample_not_census"), status="conditional",
            time_limit="Non-future and no older than two hours; fresh exact-point rereads at writing, admission and sending.",
            disposition="Explicit default-off observed-only source opt-in; one candidate/sample and all required checks.",
            bound="Two fixed cache requests to nominate; two fixed requests per live exact-target recheck, no retries or redirects."),
    _single(_NINO12_SOURCE, "oisst_monthly_departures", "noaa_cpc", "noaa_cpc.oisst_v2_1_monthly_nino12",
            "derived_index", "NOAA CPC OISST v2.1 monthly Niño 1+2 departures",
            "Eastern Pacific off Peru and Ecuador in the NOAA Niño 1+2 region.",
            "Sea-surface temperature departures in degrees C from the 1991–2020 baseline.",
            "NOAA CPC monthly table and a retained comparison with all earlier rows in the series since 1982.",
            ("src/data/nino12_monthly_capture.py:capture_monthly_table", "src/editorial/nino12_monthly_story.py:current_bundle_hold"),
            status="conditional", time_limit="Previous completed month of a contiguous monthly series from January 1982.",
            disposition="Explicit nomination and manual review. Scope is the record monthly departure within this regional series.",
            bound="One fixed HTTPS transfer per capture or reread, with no retries or redirects and a 128 KiB response bound."),
    _single("awc_observed", "station_catalogue", "noaa_awc", "noaa_awc.station_catalogue",
            "official_reference", "Reporting-station metadata", "Source-matched airport names, country codes and coordinates.",
            "station identity and coordinates", "NOAA Aviation Weather Center station catalogue.",
            ("src/data/awc_observed.py:parse_stations",), role="reference", status="conditional",
            time_limit="Metadata only; never a new temperature observation.",
            disposition="Duplicate, ambiguous, non-airport or mismatched identities are held."),
    _single("drought", "usdm_state_statistics", "us_drought_monitor", "usdm.state_statistics", "expert_analysis",
            "US Drought Monitor state statistics", "US states selected by the collector.", "percent of area",
            "Weekly drought analysis.", ("src/data/drought.py:fetch_drought_data",)),
    _single("fire_footprint", "wfigs_incidents", "nifc_wfigs", "nifc.wfigs_incident_locations_current",
            "source_reported_impact", "WFIGS current incident locations", "US incidents in the configured query.",
            "acres (reported)", "NIFC WFIGS reported incident size.",
            ("src/data/fire_footprint.py:fetch_active_fire_perimeters",),
            restrictions=("nifc_reported_size_contract",),
            time_limit="Individual ModifiedOnDateTime_dt at most four UTC calendar days old; no inferred size-measurement interval.",
            bound="At most three HTTP attempts, no redirects; at most 2000 returned rows and 2 MiB accepted decoded payload after download. Not a network-byte or monetary ceiling.",
            disposition="Source-bound reported incident size; legacy IDs and manual-only approval remain. Invalid rows/packets are held; truncated coverage is degraded."),
    _single("co2", "mlo_daily", "noaa_gml", "noaa_gml.co2_daily_mlo", "observed_station",
            "Mauna Loa daily CO2", "One observatory series; milestone framing only.", "ppm",
            "NOAA GML Mauna Loa daily series.", ("src/data/co2.py:fetch_co2_data",),
            restrictions=("index_not_local_incident",)),
    _cache("co2", "co2", "observed_station", "noaa_gml", "noaa_gml.co2_daily_mlo",
           ("src/orchestrator/sources/co2.py:_write_co2_last_good", "src/data/last_good.py:read")),
    _single("ch4_milestone", "global_monthly_mean", "noaa_gml", "noaa_gml.ch4_global_monthly", "derived_index",
            "Global monthly methane", "Global marine-surface mean.", "ppb", "NOAA GML global monthly series.",
            ("src/data/methane.py:fetch_ch4_milestones",)),
    _single("nws_alerts", "active_alerts", "nws", "nws.alerts_active", "official_warning", "Active alerts",
            "US warning areas returned by the feed.", "As stated in the product", "NWS issued alert products.",
            ("src/data/nws_alerts.py:fetch_alerts",), time_limit="Issue, effective and expiry times."),
    _single("usgs_quakes", "significant_day_feed", "usgs_earthquake", "usgs.significant_day_feed",
            "official_event_report", "Significant earthquakes (past day)", "Events in the feed.",
            "magnitude, depth km", "USGS event products.", ("src/data/usgs_quakes.py:fetch_significant_earthquakes",)),
    _single("copernicus_ems", "rapid_mapping_api", "copernicus_ems", "copernicus_ems.rapid_mapping_activations",
            "official_event_report", "Rapid Mapping flood activations", "Activations in the configured routes.",
            "Not a measured footprint", "Copernicus EMS activation summary/detail routes.",
            ("src/data/copernicus_ems.py:_fetch_active_flood_activations_primary",)),
    _single("copernicus_ems", "frontend_api", "copernicus_ems", "copernicus_ems.rapid_mapping_activations",
            "official_event_report", "Rapid Mapping activations (frontend route)", "Same activations, other route.",
            "Not a measured footprint", "Copernicus EMS frontend activation route.",
            ("src/data/copernicus_ems.py:_fetch_frontend_flood_activations",), role="alternate_route",
            restrictions=_ALT, runtime="frontend_api", chain="copernicus_ems"),
    *(
        leg
        for hemisphere, key in (("arctic", "sea_ice_arctic"), ("antarctic", "sea_ice_antarctic"))
        for leg in (
            _single("sea_ice", f"nsidc_{hemisphere}", "nsidc", f"nsidc.g02135_{hemisphere}_daily", "satellite_derived",
                    f"Sea Ice Index daily extent ({hemisphere})", f"{hemisphere.title()} hemisphere series.",
                    "million km2", "NSIDC G02135 daily extent file.", ("src/data/sea_ice.py:_fetch_sea_ice_primary",),
                    health=(key,), chain=f"sea_ice_{hemisphere}"),
            _single("sea_ice", f"osi_saf_{hemisphere}", "osi_saf", f"osi_saf.ice_conc_{hemisphere}",
                    "satellite_derived", f"Sea-ice concentration witness ({hemisphere})",
                    f"{hemisphere.title()} hemisphere grids.", "million km2 (derived extent)",
                    "OSI SAF concentration grids; extent derived locally.",
                    ("src/data/sea_ice_witness.py:fetch_osi_saf_sea_ice",), health=(key,),
                    chain=f"sea_ice_{hemisphere}", role="witness", restrictions=_ALT, runtime="osi_saf"),
            _cache("sea_ice", f"sea_ice_{hemisphere}", "satellite_derived", "nsidc", f"nsidc.g02135_{hemisphere}_daily",
                   ("src/orchestrator/sources/sea_ice.py:run_sea_ice", "src/data/last_good.py:read"),
                   health=(key,), leg=f"last_good_cache_{hemisphere}"),
        )
    ),
    _single("enso", "oni", "noaa_cpc", "noaa_cpc.oni", "derived_index", "Oceanic Nino Index",
            "Nino 3.4 region index.", "degrees C anomaly", "NOAA CPC ONI table.", ("src/data/enso.py:fetch_enso_data",),
            time_limit="Three-month season of the index row."),
    _cache("enso", "enso", "derived_index", "noaa_cpc", "noaa_cpc.oni",
           ("src/orchestrator/sources/enso.py:run_enso", "src/data/last_good.py:read")),
    *(
        leg
        for name, provider, upstream, ref in (
            ("nao", "noaa_cpc", "noaa_cpc.nao_monthly", "src/data/climate_indices.py:fetch_nao"),
            ("ao", "noaa_cpc", "noaa_cpc.ao_monthly", "src/data/climate_indices.py:fetch_ao"),
            ("pdo", "noaa_psl", "noaa_psl.pdo_ersstv5", "src/data/climate_indices.py:fetch_pdo"),
        )
        for leg in (
            _single("climate_indices", name, provider, upstream, "derived_index", f"{name.upper()} monthly index",
                    "Basin-scale index.", "standardized index", "Published monthly index series.", (ref,),
                    health=(name,), chain=name, time_limit="Index month."),
            _cache("climate_indices", name, "derived_index", provider, upstream,
                   ("src/orchestrator/sources/climate_indices.py:run_climate_indices", "src/data/last_good.py:read"),
                   health=(name,), leg=f"last_good_cache_{name}"),
        )
    ),
    _single("climate_indices", "nao_ao_alignment", "theheat_retained", "theheat.nao_ao_alignment",
            "derived_combination", "NAO/AO alignment", "Derived from the two index rows.", "index sign agreement",
            "Local combination of NAO and AO.", ("src/data/climate_indices.py:detect_nao_ao_alignment",),
            health=("nao_ao_alignment",), chain="nao_ao_alignment", restrictions=("index_not_local_incident",)),
    _single("ocean", "marine_forecast", "open_meteo", "open_meteo.marine", "forecast_model", "Marine model",
            "Configured marine sampling points.", "m, s", "Open-Meteo Marine model.",
            ("src/data/ocean.py:fetch_ocean_conditions",), restrictions=("forecast_not_outcome", "region_sample_not_census")),
    _single("ocean_sst", "oisst_global", "climate_reanalyzer", "climate_reanalyzer.oisst_v2_1_world",
            "satellite_derived", "OISST v2.1 world series", "Global summary series only.", "degrees C",
            "NOAA OISST v2.1 via ClimateReanalyzer.", ("src/data/ocean_sst.py:fetch_global_sst",),
            restrictions=("region_sample_not_census",)),
    _single("water_levels", "coops_water_level", "noaa_coops", "noaa_coops.water_level", "observed_station",
            "CO-OPS water level", "Configured coastal stations.", "m relative to station datum",
            "NOAA CO-OPS station readings.", ("src/data/water_levels.py:fetch_water_levels", "src/data/coastal_observed.py:fetch_point"),
            restrictions=("region_sample_not_census",)),
    _single("river_gauges", "usgs_gauge_height", "usgs_nwis", "usgs_nwis.instantaneous_values", "observed_station",
            "Instantaneous gauge height", "Configured US river stations.", "ft gauge height",
            "USGS NWIS instantaneous values.", ("src/data/river_gauges.py:_fetch_river_levels_primary",),
            chain="river_gauges"),
    _single("river_gauges", "usgs_v1_gage_height", "usgs_nwis", "usgs_nwis.wdfn_latest_continuous", "observed_station",
            "USGS Water Data v1 gage height", "Configured US river stations.", "ft gauge height",
            "USGS latest continuous observation and exact instantaneous time-series metadata.",
            ("src/data/usgs_water_data.py:fetch_latest_gage_heights",),
            restrictions=("region_sample_not_census",), status="conditional", chain="river_gauges_v1",
            time_limit="Exact UTC observation from the current or preceding two UTC dates.",
            disposition="Default-off acquisition. The optional NWPS review uses the USGS point as an identity, time and value guard.",
            bound="One metadata and one observation GET, each one complete page, no retries or redirects."),
    _single("river_gauges", "nwps_flood_stage", "noaa_nwps", "noaa_nwps.gauge_flood_categories",
            "official_reference", "NWPS flood categories", "Configured US river stations.", "ft stage thresholds",
            "NOAA NWPS gauge flood categories.", ("src/data/river_gauges.py:_fetch_flood_stages",),
            chain="river_gauges", role="reference"),
    _single("river_gauges", "nwps_observed_stage", "noaa_nwps", "noaa_nwps.gauge_observed_stage",
            "official_reference", "Observed stage and flood categories from one NWPS gauge",
            "Configured US gauges and Astor, Florida, with an exact current USGS point.",
            "Instantaneous local gauge stage and local flood thresholds, feet.",
            "NOAA gauge status observed and local flood categories; no cross-datum conversion.",
            ("src/data/nwps_observed_stage.py:collect_bundle", "src/data/nwps_observed_stage.py:bundle_hold"),
            restrictions=("region_sample_not_census",), status="conditional",
            time_limit="Same UTC instant as the newest qualified USGS point; at most six hours old.",
            disposition="Default off. Moderate or major stage supports review. Astor automatic candidates require the observed series and a verified new crossing.",
            bound="One bounded metadata GET per qualified gauge. Astor crossing checks add one bounded observed series GET. No redirects or retries.",
            chain="river_gauges_v1", role="reference"),
    _single("river_gauges", "open_meteo_flood", "open_meteo", "open_meteo.glofas_flood", "forecast_model",
            "GloFAS model discharge", "Explicitly mapped alternate points only.", "m3/s discharge (not stage)",
            "Open-Meteo flood (GloFAS) model.", ("src/data/river_gauges.py:_fetch_open_meteo_flood",),
            chain="river_gauges", role="witness", restrictions=_ALT, runtime="open_meteo_flood"),
    _single("gwis_wildfire_area", "affected_area", "copernicus_gwis", "gdacs.gwis_wildfire_affected_area",
            "satellite_derived", "Satellite-derived wildfire affected-area estimate",
            "One selected event from a capped public page; no census.", "ha and km² affected area",
            "Copernicus GWIS estimate via GDACS current event and matching dated polygon.",
            ("src/data/gwis_wildfire_area.py:fetch_current", "src/data/gwis_wildfire_area.py:recheck"),
            restrictions=("region_sample_not_census", "not_station_observation"), status="conditional",
            disposition="Default off. Current estimate and exact checked chart before delivery.",
            time_limit="Latest detection UTC day and same edition; no continuous burning or impact claim.",
            bound="One capped search and two fixed GETs per nomination; two fixed GETs per recheck."),
    _single("arpae_reno_flood", "gandazzolo_stage", "arpae", "arpae.reno_gandazzolo_instantaneous_height",
            "observed_station", "Quarter-hour Reno gauge observations and same-datum second threshold",
            "Only Arpae station 13252 on the Reno at Gandazzolo near Bologna.", "metres above the gauge datum",
            "Arpae documented recent observations API, B13215 variable catalogue and exact station metadata.",
            ("src/data/arpae_reno.py:fetch_phase", "src/editorial/arpae_reno_story.py:source_hold"),
            restrictions=("region_sample_not_census",), status="conditional",
            disposition="Default off. A complete observed phase, current source checks and an original chart are required.",
            time_limit="Contiguous 15-minute samples and recent below-threshold readings on both ends of the phase.",
            bound="One fixed series GET and, for a qualifying phase, two fixed metadata GETs in 12 seconds."),
    _single("spc_observed_tornado", "observed_tornado_episode", "nws", "nws.spc_preliminary_tornado_reports_cap",
            "official_event_report", "Observed tornado and preliminary building damage reports",
            "One joined episode from SPC reports in the contiguous US.", "reported event times in UTC",
            "NOAA SPC preliminary reports matched to NWS CAP editions by office, county, geometry and timestamp.",
            ("src/data/spc_tornado.py:read_case", "src/editorial/spc_tornado_story.py:source_hold"),
            restrictions=("region_sample_not_census",), status="conditional",
            disposition="Default off. Confirmed touchdown and attributed damage reports only; exact evidence and chart rechecked.",
            time_limit="12 UTC source day; paired reports within 25 minutes and at most 12 hours old.",
            bound="Up to two dated SPC GETs and three NWS archive GETs per qualification in 18 seconds; no retries."),
    _single("asuncion_river", "daily_gauge_stage", "mades", "mades.asuncion_daily_stage", "observed_station",
            "Daily gauge height and local disaster threshold", "Asunción gauge 2000086218 only.", "m gauge height",
            "MADES SIAGUAPY manual daily observed series declared CC BY 4.0 for this product.",
            ("src/data/asuncion_river.py:fetch_stage",), restrictions=("region_sample_not_census",),
            status="conditional", disposition="Default off. Current evidence and required checks before delivery.",
            time_limit="Today or yesterday locally. Two-week rise and an observed disaster-threshold crossing.",
            bound="Two fixed public HTTPS GETs per current-source check; no retries or redirects."),
    _single("ina_river", "direct_gauge_stage", "ina_pna", "ina_pna.series_55", "observed_station",
            "Direct gauge observations", "Puerto Pilcomayo, Argentina only.", "m gauge height",
            "Prefectura Naval Argentina observations and same-gauge evacuation threshold via INA.",
            ("src/data/ina_river.py:fetch_series",), restrictions=("region_sample_not_census",),
            status="conditional", disposition="Default off; current source rereads and the existing checks remain required.",
            time_limit="At most 36 hours old. Same-gauge observed points seven days apart and an observed threshold reset within the 14-day lookback.",
            bound="One bounded public HTTPS request per source check; no retries or redirects."),
    _single("eccc_daily_records", "nb_daily_area_maximum", "eccc", "eccc.nb_daily_area_maximum",
            "official_event_report", "Official daily maximum area records", "New Brunswick selected areas only.",
            "degrees C, count of areas", "Environment Canada AWCN14 CWHX issue on its official Weather Summaries page.",
            ("src/data/eccc_daily_records.py:fetch_summary",), restrictions=("region_sample_not_census",),
            status="conditional", disposition="Default off; current issue and required checks before delivery.",
            time_limit="Issue within 30 hours. Date is the preceding local day in the bulletin.",
            bound="One bounded public HTTPS read per source check; no retries or redirects."),
    _single("sanews_storm_discovery", "dated_storm_leads", "sanews", "sanews.dated_storm_leads",
            "discovery", "Dated storm reports from the South African government newsroom",
            "South African newsroom coverage.", "Dated links; no measured units",
            "Publisher RSS, capped listing walk and the canonical identified original article.",
            ("src/data/sanews_storms.py:discover",),
            restrictions=("region_sample_not_census",), status="conditional",
            disposition="Default off. Editorial leads only; no incident, draft or publication permission.",
            time_limit="Exact publisher timestamp within 48 hours; no event-time inference from a listing day.",
            bound="At most eight public reads, within 20 seconds, with no redirects or retries."),
    _single("eccc_pressure_records", "nl_monthly_land_pressure", "eccc", "eccc.nl_monthly_land_pressure",
            "official_event_report", "Official provincial monthly minimum pressure measured on land.",
            "Newfoundland and Labrador only.", "hPa converted exactly from millibars",
            "Environment Canada AWCN16 CWHX index row and exact archived observation report.",
            ("src/data/eccc_pressure_records.py:fetch_record",), restrictions=("region_sample_not_census",),
            status="conditional", disposition="Default off; current source and required checks before any delivery.",
            time_limit="Issue within 30 hours. Source local weekday resolves the recent observed day.",
            bound="At most two bounded public HTTPS reads per source check; no retries or redirects."),
    _single("mato_grosso_flood", "statewide_flood_assessment", "gov_ms", "gov_ms.statewide_flood_assessment",
            "official_event_report", "Dated state-government rain damage assessment.",
            "Mato Grosso do Sul, Brazil only.", "municipalities with reported damage and nested emergency/calamity count",
            "Advertised state RSS and canonical Agência de Notícias do Governo de Mato Grosso do Sul report.",
            ("src/data/mato_grosso_flood.py:fetch_report",), restrictions=("region_sample_not_census",),
            status="conditional", disposition="Default off. Current official report and required checks before sending.",
            time_limit="Exact release time; no more than 24 hours. No inferred event onset.",
            bound="One fixed public RSS GET and at most one canonical article GET per check; no redirects."),
    _single("cge_flood_bulletin", "sao_paulo_municipal_bulletin", "cge", "cge.sao_paulo_municipal_bulletin",
            "official_event_report", "Municipal rain and confirmed named overflows", "São Paulo city only.",
            "mm, named waterways", "CGE dated archive and exact municipal bulletin.",
            ("src/data/cge_flood_bulletin.py:fetch_completed_bulletin",), restrictions=("region_sample_not_census",),
            status="conditional", disposition="Default off. Verify current edition and required checks. Scheduled use terms unresolved.",
            time_limit="Most recent issue for one completed local day. Observed rainfall cutoff at most 30 hours old.",
            bound="At most two bounded public HTTPS reads per source check; no retries or redirects."),
    _single("nws_precipitation_statement", "tbw_storm_gauge_totals", "nws", "nws.tbw_storm_gauge_totals",
            "official_event_report", "Public storm gauge rainfall report", "Florida counties in NWS Tampa Bay statements.",
            "inches per reported gauge", "Exact NWS office, index and public statement, with displayed and metadata values.",
            ("src/data/nws_precipitation_statement.py:fetch_statement",), restrictions=("region_sample_not_census",),
            status="conditional", disposition="Default off. Observed-only scheduled collection and source checks before sending.",
            time_limit="Current issue within 20 hours; individual observation clocks are retained.",
            bound="One index and at most three report requests per check within a shared deadline."),
    _single("jma_snow_records", "amedas_24h_snowfall", "jma", "jma.amedas_24h_snowfall",
            "observed_station", "Completed 24-hour snowfall and historical station comparison", "Named stations in Japan.",
            "cm of snowfall in a 24-hour window", "Official dated JMA CSV and matching AMeDAS station catalog.",
            ("src/data/jma_snow.py:fetch_records",), restrictions=("record_needs_qualified_history",),
            status="conditional", disposition="Default off. Exact approved bulletin, prior-winter record and source attribution.",
            time_limit="Completed Japan calendar day; observed interval ends within 36 hours.",
            bound="At most two fixed public HTTPS reads per source check, with one shared deadline."),
    _single("nws_seattle_daily_snow", "cli_snowfall", "nws", "nws.seattle_cli_snowfall",
            "official_event_report", "Completed daily snowfall and issuer date record", "Seattle–Tacoma International Airport only.",
            "inches of snowfall over one local reporting day", "Exact NWS Seattle daily climate report.",
            ("src/data/nws_completed_snow.py:read_current",), restrictions=("record_needs_qualified_history",),
            status="conditional", disposition="Default off. Current NWS issue, required checks and verified source-owned chart.",
            time_limit="Completed local calendar day. Exact issue within 18 hours.",
            bound="One index and at most one exact product read under one deadline."),
    _single("jma_snow_records", "amedas_72h_snowfall", "jma", "jma.amedas_72h_snowfall",
            "observed_station", "Completed 72-hour snowfall and historical station comparison", "Named stations in Japan.",
            "cm of snowfall in a 72-hour window", "Official dated JMA 72-hour CSV and matching AMeDAS station catalog.",
            ("src/data/jma_snow.py:fetch_records",), restrictions=("record_needs_qualified_history",),
            status="conditional", chain="jma_snow_72h",
            disposition="Default off. Fallback after 24-hour intake; at most two completed issue days, with one story total.",
            time_limit="Completed Japan calendar day; observed interval ends within 36 hours.",
            bound="At most two fixed public reads per dated check and four across both 72-hour collection checks."),
    _single("wis2_french_synop", "core_hourly_synop", "meteofrance", "meteofrance.wis2_core_hourly_synop",
            "observed_station", "Hourly French weather station observations", "Five verified coastal stations in western France.",
            "m/s peak gust for a 10-minute or 1-hour window", "Météo-France core SYNOP via the Met Office–NOAA WIS2 cache.",
            ("src/data/wis2_french_synop.py:fetch_hour",), restrictions=("region_sample_not_census",),
            status="conditional", disposition="Default off. Checked ordinary scheduled story with source-owned graphic.",
            time_limit="One completed UTC observation hour, at least 15 minutes after the hour.",
            bound="At most five listings and five conditionally bound objects under one shared deadline."),
    _single("nwps_major_forecasts", "verified_stage_forecast", "noaa_nwps", "noaa_nwps.official_point_stage",
            "forecast_model", "Official issued point forecast", "At most two verified gauges from the 72-hour shortlist.",
            "ft gauge stage", "NOAA NWPS major-stage point forecast and conditional thresholds.",
            ("src/data/nwps_major_forecasts.py:fetch_major_forecasts",
             "src/data/nwps_major_forecasts.py:verify_major_forecast"),
            restrictions=("region_sample_not_census", "forecast_not_outcome"),
            time_limit="Current issue and first supplied major point within the next 72 hours.",
            status="conditional", disposition="Default off; exact-gauge forecasts require manual review.",
            bound="One shortlist read and at most two gauge/forecast pairs per collector run."),
    *(
        leg
        for region, key in (("greenland", "ice_mass_greenland"), ("antarctica", "ice_mass_antarctica"))
        for leg in (
            _single("ice_mass", f"grace_fo_{region}", "nasa_jpl_grace", f"nasa_jpl.grace_fo_mascon_{region}",
                    "satellite_derived", f"GRACE-FO mass series ({region})", f"{region.title()} regional series.",
                    "Gt", "NASA GRACE-FO granules found through CMR.", ("src/data/ice_mass.py:fetch_grace_mass",),
                    health=(key,), chain=f"ice_mass_{region}", time_limit="Monthly solution period."),
            _cache("ice_mass", f"ice_mass_{region}", "satellite_derived", "nasa_jpl_grace",
                   f"nasa_jpl.grace_fo_mascon_{region}",
                   ("src/orchestrator/sources/ice_mass.py:run_ice_mass", "src/data/last_good.py:read"),
                   health=(key,), leg=f"last_good_cache_{region}"),
        )
    ),
    _single("nsidc_snow", "snow_today_swe", "nsidc", "nsidc.snow_today_swe_points", "observed_station",
            "Snow Today SWE points", "Provider-returned points; completeness unverified.", "mm SWE (not depth)",
            "NSIDC Snow Today point product.", ("src/data/nsidc_snow.py:fetch_snow_today",),
            restrictions=("region_sample_not_census",)),
    _cache("nsidc_snow", "nsidc_snow", "observed_station", "nsidc", "nsidc.snow_today_swe_points",
           ("src/orchestrator/sources/nsidc_snow.py:run_nsidc_snow", "src/data/last_good.py:read")),
    _single("ozone_hole", "area_daily", "nasa_ozone_watch", "nasa_ozone_watch.to3_areas", "satellite_derived",
            "Ozone-hole daily area", "Antarctic ozone hole.", "million km2", "NASA Ozone Watch area table.",
            ("src/data/ozone_hole.py:fetch_ozone_hole_data",)),
    _single("ozone_hole", "annual_peaks", "nasa_ozone_watch", "nasa_ozone_watch.annual_peaks", "satellite_derived",
            "Ozone-hole annual peaks", "Antarctic ozone hole.", "million km2", "NASA Ozone Watch annual statistics.",
            ("src/data/ozone_hole.py:fetch_ozone_hole_annual_peaks",), role="reference",
            restrictions=("reference_not_reading",), chain="ozone_hole"),
    _cache("ozone_hole", "ozone_hole", "satellite_derived", "nasa_ozone_watch", "nasa_ozone_watch.to3_areas",
           ("src/orchestrator/sources/ozone_hole.py:run_ozone_hole", "src/data/last_good.py:read")),
    _single("reanalysis_anomaly", "era5_daily", "open_meteo", "open_meteo.era5_archive_daily", "reanalysis",
            "ERA5 daily 2 m temperature", "Configured sampled-city regions.", "degrees C",
            "ERA5 reanalysis through the Open-Meteo archive.", ("src/data/reanalysis_anomaly.py:fetch_all_reganom_t2m",),
            restrictions=("region_sample_not_census",), status="conditional",
            disposition="Collected only when its opt-in flag and climatology allow."),
    _single("reanalysis_anomaly", "retained_climatology", "theheat_retained", "theheat.era5_daily_climatology",
            "reanalysis", "Checked-in daily climatology", "Configured sampled-city regions.", "degrees C",
            "Repository ERA5-derived climatology cache.", ("src/data/reanalysis_anomaly.py:load_daily_climatology",),
            role="reference", restrictions=("reference_not_reading",), chain="reanalysis_anomaly",
            status="conditional", disposition="Absent cache skips the collector."),
    _single("newsworthiness", "nifc_incidents", "nifc_wfigs", "nifc.wfigs_incident_locations_current",
            "official_event_report", "WFIGS current incidents", "US incidents in the configured query.",
            "acres, personnel (reported)", "NIFC WFIGS structured incident fields.",
            ("src/data/newsworthiness.py:_fetch_nifc_events",), chain="nifc", status="conditional",
            disposition="Collected only when the newsworthiness opt-in flag allows."),
    _single("newsworthiness", "grounded_search", "grounded_search", "grounded_search.cited_results", "discovery",
            "Grounded-search cited events", "Results cited by the verification path.", "As cited",
            "Search-grounded model output, kept only when verified.", ("src/data/newsworthiness.py:_grounded_leg",),
            chain="grounded", status="conditional",
            disposition="Opt-in discovery lane; verification usage cost remains unattributed."),
    _single("synthesis_fire_drought_heat", "component_overlap", "theheat_retained", "theheat.fire_drought_heat_overlap",
            "derived_combination", "Fire/drought/heat overlap", "Overlaps among retained components.",
            "Component units", "Derived from component sources; not an independent feed.",
            ("src/orchestrator/sources/synthesis.py:run_synthesis", "src/editorial/synthesis.py:detect_fire_drought_heat")),
    # The same runner also pairs retained CRW DHW and regional SST anomaly components.
    _single("synthesis_fire_drought_heat", "marine_compound", "theheat_retained", "theheat.crw_dhw_sst_marine_compound",
            "derived_combination", "CRW DHW / regional SST anomaly pairing",
            "Configured coral-region to SST-region association; not a shared measurement footprint.",
            "degree heating weeks; degrees C anomaly",
            "Pairs separately qualified retained CRW DHW and regional SST anomaly components; not an independent feed.",
            ("src/editorial/synthesis.py:detect_marine_compound", "src/editorial/marine_evidence.py:select_component"),
            chain="marine_compound",
            restrictions=("crw_heat_stress_not_bleaching", "region_sample_not_census", "association_not_shared_footprint"),
            time_limit="Each component keeps its own independent product date within the 14-day window; not simultaneous."),
    _single("leaderboard", "om_forecast_daily_max", "open_meteo", "open_meteo.best_match_forecast_daily",
            "forecast_model", "Best-match daily maximum temperature forecast", "Configured city sample.", "degrees C",
            "Open-Meteo best-match daily forecast: temperature_2m_max, provider-local day, one forecast day.",
            ("src/data/open_meteo.py:fetch_city_forecast", "src/data/open_meteo.py:fetch_all_city_temps"),
            chain="leaderboard", restrictions=("forecast_not_outcome", "region_sample_not_census"),
            time_limit="Forecast valid date in the provider-local day; not a current or measured temperature."),
    _single("leaderboard", "attributable_normals", "theheat_retained", "theheat.city_normals", "official_reference",
            "Attributable city normals", "Configured city sample.", "degrees C",
            "Repository normals with their product and period.", ("src/data/open_meteo.py:load_normals",),
            chain="leaderboard", role="reference"),
    _leg("regional_observed", "aemet_daily", "aemet", "primary", "aemet", "aemet.opendata_climatological_daily", "observed_station",
         "AEMET OpenData daily climatological values", "Named stations in owner-supplied packets; Spain.",
         "Source reporting day; not a UTC interval.", "degrees C", "Owner-supplied retained packet with its access contract.",
         ("record_needs_qualified_history",), ("src/data/regional_observations.py:parse_packet",), status="conditional",
         disposition="Default off; owner-supplied packets only; provider access and terms unverified."),
    _leg("regional_observed", "imd_daily", "imd", "primary", "imd", "imd.station_daily", "observed_station",
         "IMD station daily values under an owner schema contract", "Named stations in owner-supplied packets; India.",
         "Source reporting day; not a UTC interval.", "degrees C", "Owner-supplied retained packet with its access contract.",
         ("record_needs_qualified_history",), ("src/data/regional_observations.py:parse_packet",), status="conditional",
         disposition="Default off; owner-supplied packets only; provider access and terms unverified."),
    _leg("regional_observed", "saws_daily", "saws", "primary", "saws", "saws.station_daily", "observed_station",
         "SAWS station daily values under an owner schema contract", "Named stations in owner-supplied packets; South Africa.",
         "Source reporting day; not a UTC interval.", "degrees C", "Owner-supplied retained packet with its access contract.",
         ("record_needs_qualified_history",), ("src/data/regional_observations.py:parse_packet",), status="conditional",
         disposition="Default off; owner-supplied packets only; provider access and terms unverified."),
)


def _schema_source(source_id, schema):
    if source_id == "nws_seattle_daily_snow":
        return schema in {NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "asuncion_river":
        return schema in {ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "mato_grosso_flood":
        return schema in {MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "arpae_reno_flood":
        return schema in {ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "spc_observed_tornado":
        return schema in {SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "sanews_storm_discovery":
        return schema in {SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "eccc_pressure_records":
        return schema in {ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "wis2_french_synop":
        return schema in {WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "gwis_wildfire_area":
        return schema in {GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "jma_snow_records":
        return schema in {JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "nws_precipitation_statement":
        return schema in {NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "cge_flood_bulletin":
        return schema in {CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "eccc_daily_records":
        return schema in {ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == "ina_river":
        return schema in {INA_SCHEMA, ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    if source_id == _NINO12_SOURCE:
        return schema in {NINO12_SCHEMA, INA_SCHEMA, ECCC_SCHEMA, CGE_SCHEMA, ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}
    return True


def _schema_registry(registry, schema):
    rows = tuple(row for row in registry if _schema_source(row.source_id, schema))
    if schema != SCHEMA:
        return tuple(replace(row, collection_rule="Default off. At most one completed-day candidate and two public reads per check.")
                     if row.source_id == "jma_snow_records" else row for row in rows)
    return rows


def _inventory_legs(schema):
    legs = tuple(leg for leg in LEGS if _schema_source(leg.source_id, schema)
                 and (schema == SCHEMA or leg.product_id != _JMA_72H_PRODUCT)
                 and (schema in {RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA} or leg.product_id not in _OBSERVED_RIVER_PRODUCTS))
    if schema in {ECCC_PUBLIC_SCHEMA, NWS_RAIN_SCHEMA, RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA}:
        return legs
    return tuple(replace(leg, provenance="Environment Canada AWCN14 CWHX issue and archived body.",
                         request_bound="At most two bounded public HTTPS reads per source check; no retries or redirects.")
                 if leg.source_id == "eccc_daily_records" else leg for leg in legs)


def validate_legs(legs=LEGS, registry=REGISTRY_CONTRACTS, *, schema=SCHEMA) -> None:
    """Reject unknown identities, invalid parents/keys and unsupported permissions."""
    if type(schema) is not str or schema not in _SCHEMAS:
        raise ValueError("source_product_export_schema")
    registry = _schema_registry(registry, schema)
    if legs is LEGS:
        legs = _inventory_legs(schema)
    parents = {row.source_id: row for row in registry}
    if not 1 <= len(legs) <= 256:
        raise ValueError("source_product_size")
    seen: set[str] = set()
    chains: dict[tuple[str, str], list[ProductLeg]] = {}
    for leg in legs:
        if not isinstance(leg, ProductLeg) or not _PRODUCT_ID.fullmatch(leg.product_id) or leg.product_id in seen:
            raise ValueError("source_product_identity")
        if schema != SCHEMA and leg.product_id == _JMA_72H_PRODUCT:
            raise ValueError("source_product_export_inventory")
        if schema not in {RIVER_OBSERVED_SCHEMA, JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, WIS2_CONTRACT_SCHEMA, MATO_CONTRACT_SCHEMA, ECCC_PRESSURE_CONTRACT_SCHEMA, SANEWS_CONTRACT_SCHEMA, ARPAE_CONTRACT_SCHEMA, SPC_CONTRACT_SCHEMA, SCHEMA} and leg.product_id in _OBSERVED_RIVER_PRODUCTS:
            raise ValueError("source_product_export_inventory")
        seen.add(leg.product_id)
        parent = parents.get(leg.source_id)
        if parent is None or leg.product_id.split(".", 1)[0] != leg.source_id or not _ID.fullmatch(leg.chain):
            raise ValueError("source_product_parent")
        if not leg.health_keys or len(set(leg.health_keys)) != len(leg.health_keys) or \
                not set(leg.health_keys) <= set(parent.health_keys):
            raise ValueError("source_product_health_key")
        if leg.role not in ROLES or leg.status not in STATUSES or leg.data_kind not in DATA_KINDS:
            raise ValueError("source_product_vocabulary")
        if leg.data_kind not in PROVIDER_KINDS.get(leg.provider, frozenset()) or not _UPSTREAM.fullmatch(leg.upstream) \
                or leg.upstream.split(".", 1)[0] != PROVIDER_NAMESPACES[leg.provider]:
            raise ValueError("source_product_kind_provider")
        if (leg.status == "retired") != (leg.role == "retired") or (leg.status == "unresolved") != (leg.role == "unresolved"):
            raise ValueError("source_product_disposition")
        if leg.status in {"retired", "unresolved", "conditional"} and not leg.disposition:
            raise ValueError("source_product_disposition")
        if leg.claim_permissions:
            raise ValueError("source_product_claim_permission")
        restrictions = set(leg.claim_restrictions)
        if not restrictions or len(restrictions) != len(leg.claim_restrictions) or not restrictions <= RESTRICTIONS.keys():
            raise ValueError("source_product_restriction")
        if not _KIND_REQUIRES[leg.data_kind] <= restrictions or not _ROLE_REQUIRES.get(leg.role, set()) <= restrictions:
            raise ValueError("source_product_required_restriction")
        if leg.runtime_leg_label is not None and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", leg.runtime_leg_label):
            raise ValueError("source_product_runtime_label")
        if leg.role in _SERVING_ROLES and leg.role != "alternate_route" and leg.runtime_leg_label is None:
            raise ValueError("source_product_runtime_label")
        if not leg.code_refs or len(leg.code_refs) > 4 or not all(_CODE_REF.fullmatch(ref) for ref in leg.code_refs):
            raise ValueError("source_product_code_ref")
        for value in (leg.product, leg.geographic_limit, leg.time_limit, leg.units_limit, leg.provenance,
                      leg.request_bound, leg.disposition):
            if not isinstance(value, str) or len(value) > 300 or any(ord(c) < 32 for c in value) or "://" in value:
                raise ValueError("source_product_text")
        chains.setdefault((leg.source_id, leg.chain), []).append(leg)
    for (source_id, _chain), members in chains.items():
        active = [leg for leg in members if leg.status in {"wired", "conditional"}]
        primaries = [leg for leg in active if leg.role == "primary"]
        if len(primaries) > 1 or (len(primaries) == 0 and any(leg.role in _SERVING_ROLES | {"corroboration"}
                                                                for leg in active)):
            raise ValueError("source_product_chain_primary")
        if primaries and primaries[0].runtime_leg_label is not None:
            raise ValueError("source_product_chain_primary")
    # One runtime label names one leg per chain. GDACS subtype witnesses are the
    # single exception: one label covers several reused upstream feeds.
    labels = Counter((leg.source_id, leg.chain, leg.runtime_leg_label) for leg in legs
                     if leg.runtime_leg_label is not None and leg.status != "retired")
    for (_source, _chain, label), count in labels.items():
        if count > 1 and label != "subtype_witnesses":
            raise ValueError("source_product_runtime_label")
    covered = {leg.source_id for leg in legs}
    if covered != set(parents):
        raise ValueError("source_product_inventory")
    for row in registry:
        keys = {key for leg in legs if leg.source_id == row.source_id for key in leg.health_keys}
        if keys != set(row.health_keys):
            raise ValueError("source_product_health_key")
    # A scoped check must name products that actually carry its restriction.
    for code, (_meaning, enforcement) in RESTRICTIONS.items():
        if enforcement == ADVISORY:
            continue
        if len({selector for selector, _ref in enforcement}) != len(enforcement):
            raise ValueError("source_product_enforcement_scope")
        for selector, ref in enforcement:
            if schema not in _EXPANDED_INVENTORY_SCHEMAS and selector in _V5_PRODUCTS:
                continue
            carriers = [leg for leg in legs if code in leg.claim_restrictions
                        and selector in {leg.product_id, leg.source_id}]
            if not carriers or not _CODE_REF.fullmatch(ref):
                raise ValueError("source_product_enforcement_scope")


def legs_by_id(legs=LEGS) -> dict[str, ProductLeg]:
    return {leg.product_id: leg for leg in legs}


def restriction_enforcement(leg: ProductLeg) -> dict[str, dict[str, str | None]]:
    """Per-product enforcement: a scoped check, advisory text, or explicitly unresolved."""
    result: dict[str, dict[str, str | None]] = {}
    for code in leg.claim_restrictions:
        _meaning, enforcement = RESTRICTIONS[code]
        if enforcement == ADVISORY:
            result[code] = {"basis": "advisory", "reference": _ADVISORY}
            continue
        scoped = dict(enforcement)
        ref = scoped.get(leg.product_id) or scoped.get(leg.source_id)
        result[code] = {"basis": "check", "reference": ref} if ref else {"basis": "unresolved", "reference": None}
    return result


def corroboration_groups(product_ids, legs=LEGS) -> list[list[str]]:
    """Group products that are known not to corroborate one another.

    Products of one adapter, or legs reading the same upstream product through
    different adapters, form one group. Separate groups are not proven
    independent: the group count is only an upper bound on independent sources,
    and product count is never a source count.
    """
    index = legs_by_id(legs)
    ids = sorted(set(product_ids))
    if any(product_id not in index for product_id in ids):
        raise ValueError("source_product_identity")
    parent = {product_id: product_id for product_id in ids}

    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    by_key: dict[tuple[str, str], str] = {}
    for product_id in ids:
        leg = index[product_id]
        for key in (("source", leg.source_id), ("upstream", leg.upstream)):
            if key in by_key:
                parent[find(product_id)] = find(by_key[key])
            else:
                by_key[key] = product_id
    groups: dict[str, list[str]] = {}
    for product_id in ids:
        groups.setdefault(find(product_id), []).append(product_id)
    return sorted(groups.values())


def max_independent_source_count(product_ids, legs=LEGS) -> int:
    """Upper bound only; independence between the remaining groups is not established."""
    return len(corroboration_groups(product_ids, legs))


def shared_upstream_groups(legs=LEGS) -> list[list[str]]:
    """Products of different adapters that read one upstream product."""
    by_upstream: dict[str, list[ProductLeg]] = {}
    for leg in legs:
        by_upstream.setdefault(leg.upstream, []).append(leg)
    return sorted(sorted(leg.product_id for leg in members) for members in by_upstream.values()
                  if len({leg.source_id for leg in members}) > 1)


_OBSERVED_STATUSES = frozenset({"success", "degraded", "partial_failure", "failed", "skipped"})


def serving_disposition(source_id: str, *, status: str, runtime_leg_label: str | None = None,
                        served_product_ids=None, health_key: str | None = None, legs=LEGS,
                        infer_unlabelled_primary: bool = True) -> dict[str, Any]:
    """Describe what one observed source-run entry can and cannot show.

    Status alone never identifies a served product: evidence is a runtime leg label
    or explicit served product IDs. The one exception is an unlabelled success
    when a single wired, unlabelled primary exists for the observed health key
    and the caller permits that inference,
    because runners record every labelled alternate or retained serving as
    degraded. Anything else stays unknown (None). A workflow success, empty
    result, alternate response or static contract never establishes operational
    recovery, and an alternate or retained serving is not primary recovery.
    """
    members = [leg for leg in legs if leg.source_id == source_id and leg.status != "retired"
               and (health_key is None or health_key in leg.health_keys)]
    if not members or status not in _OBSERVED_STATUSES or (runtime_leg_label is not None
                                                             and served_product_ids is not None):
        raise ValueError("source_product_disposition_input")
    served: list[ProductLeg] = []
    reasons: list[str] = []
    evidence = "none"
    if status in {"failed", "skipped"}:
        if runtime_leg_label is not None or served_product_ids is not None:
            raise ValueError("source_product_disposition_input")
        reasons.append(f"observed_{status}")
    elif served_product_ids is not None:
        ids = list(served_product_ids)
        index = {leg.product_id: leg for leg in members}
        if not ids or len(set(ids)) != len(ids) or any(type(item) is not str or item not in index for item in ids):
            raise ValueError("source_product_disposition_input")
        served, evidence = [index[item] for item in sorted(ids)], "served_product_ids"
    elif runtime_leg_label is not None:
        served, evidence = [leg for leg in members if leg.runtime_leg_label == runtime_leg_label], "runtime_leg_label"
        if not served:
            reasons.append("unknown_serving_label")
    else:
        candidates = [leg for leg in members if leg.role in {"primary", "alternate_route"} and leg.runtime_leg_label is None]
        if infer_unlabelled_primary and status == "success" and len(candidates) == 1 and candidates[0].role == "primary" \
                and candidates[0].status == "wired":
            served, evidence = candidates, "sole_wired_unlabelled_primary"
            reasons.append("unlabelled_success_sole_wired_primary")
        else:
            reasons.append("serving_leg_not_evidenced")
            if any(leg.role == "alternate_route" for leg in candidates):
                reasons.append("unlabelled_alternate_routes_exist")
    nothing_served = status in {"failed", "skipped"}
    primary_served: bool | None = False if nothing_served else None
    alternate: bool | None = False if nothing_served else None
    retained: bool | None = None
    if served:
        alternate = any(leg.role in _SERVING_ROLES for leg in served)
        has_primary = any(leg.role == "primary" for leg in served)
        retained = any(leg.role == "cache" for leg in served)
        if alternate:
            reasons.append("alternate_served_primary_not_recovered")
        if has_primary and alternate:
            primary_served = None
            reasons.append("mixed_chain_serving")
        else:
            primary_served = has_primary and not alternate
    kinds = sorted({leg.data_kind for leg in served})
    station_only: bool | None = (bool(served) and kinds == ["observed_station"] and alternate is False) \
        if served or nothing_served else None
    return {
        "source_id": source_id,
        "health_key": health_key,
        "observed_status": status,
        "evidence": evidence,
        "serving_product_ids": sorted(leg.product_id for leg in served),
        "candidate_product_ids": sorted(leg.product_id for leg in members),
        "serving_roles": sorted({leg.role for leg in served}),
        "serving_data_kinds": kinds,
        "primary_leg_served_this_run": primary_served,
        "alternate_served": alternate,
        "retained_not_fresh": retained,
        "observed_station_kind_only": station_only,
        "operational_recovery": "not_established",
        "reasons": reasons,
    }


# Runner wording: _witness.degraded_via and the last-good fallbacks.
_SERVED_VIA = re.compile(r"served via ([A-Za-z][A-Za-z0-9_]{0,63})(?![A-Za-z0-9_])")
_SERVED_LAST_GOOD = "served last-good ("
_AQ_LANES = (("pm25", "air_quality.cams_pm25"), ("dust", "air_quality.cams_dust"))


def _aq_served(details: Any) -> list[str] | None:
    """Enabled CAMS lanes with complete slots, from the runner's own availability summary."""
    try:
        hazards = details["aq_availability"]["hazards"]
        served = []
        for key, product_id in _AQ_LANES:
            lane = hazards[key]
            if type(lane.get("enabled")) is not bool or type(lane.get("complete")) is not int or lane["complete"] < 0:
                return None
            if lane["enabled"] and lane["complete"] > 0:
                served.append(product_id)
    except (KeyError, TypeError, AttributeError):
        return None
    return served or None


def _gdacs_witness_served(details: Any) -> list[str] | None:
    """Resolve the shared witness label from the runner's per-feed diagnostics.

    Missing/contradictory diagnostics establish no serving product. Success with
    zero selected events is still a completed feed, never proof of global recall.
    """
    try:
        diagnostics = details["feed_diagnostics"]
        feeds = diagnostics["legs"]
        if diagnostics.get("source_leg") != "subtype_witnesses" or type(feeds) is not dict \
                or set(feeds) != {"usgs_quakes", "nhc", "jtwc"}:
            return None
        served = []
        selected_total = 0
        for name, product in (("usgs_quakes", "usgs"), ("nhc", "nhc"), ("jtwc", "jtwc")):
            feed = feeds[name]
            if type(feed) is not dict or set(feed) != {"status", "records_received", "records_selected"}:
                return None
            received, selected = feed.get("records_received"), feed.get("records_selected")
            if feed.get("status") == "success":
                if type(received) is not int or type(selected) is not int or not 0 <= selected <= received:
                    return None
                selected_total += selected
                served.append("gdacs.subtype_witness_" + product)
            elif feed.get("status") != "failed" or received is not None or selected is not None:
                return None
        if type(diagnostics.get("selected_alerts")) is not int or diagnostics["selected_alerts"] != selected_total:
            return None
        expected = "witnesses_completed" if len(served) == 3 else "partial_witness_failure"
        if "status" in diagnostics and diagnostics["status"] != expected:
            return None
        if "primary_status" in diagnostics and diagnostics["primary_status"] != "unavailable":
            return None
    except (KeyError, TypeError, AttributeError):
        return None
    return served or None


def serving_disposition_from_run_entry(entry: Any, *, legs=LEGS, registry=REGISTRY_CONTRACTS) -> dict[str, Any]:
    """Read serving evidence from one actual source-run entry, never from status alone."""
    if type(entry) is not dict or type(entry.get("source")) is not str or type(entry.get("status")) is not str:
        raise ValueError("source_product_disposition_input")
    health_key = entry["source"]
    source_id = next((row.source_id for row in registry if health_key in row.health_keys), None)
    if source_id is None:
        raise ValueError("source_product_disposition_input")
    labels = set()
    for field in ("error", "note"):
        text = entry.get(field)
        if isinstance(text, str):
            if text.startswith(_SERVED_LAST_GOOD):
                labels.add("last_good")
            match = _SERVED_VIA.match(text)
            if match:
                labels.add(match.group(1))
    if entry["status"] in {"failed", "skipped"} or len(labels) > 1:
        result = serving_disposition(source_id, status=entry["status"], health_key=health_key, legs=legs)
        if len(labels) > 1:
            result["reasons"].append("conflicting_serving_labels")
        return result
    if labels:
        label = labels.pop()
        if source_id == "gdacs" and label == "subtype_witnesses":
            served = _gdacs_witness_served(entry.get("details"))
            # A known subtype label cannot become an unlabelled primary merely
            # because its diagnostics fail to identify the supplying witnesses.
            result = serving_disposition(source_id, status=entry["status"], served_product_ids=served,
                                         health_key=health_key, legs=legs, infer_unlabelled_primary=False)
            if served is None:
                result["reasons"].append("witness_serving_diagnostics_missing_or_inconsistent")
            return result
        return serving_disposition(source_id, status=entry["status"], runtime_leg_label=label,
                                   health_key=health_key, legs=legs)
    served = _aq_served(entry.get("details")) if source_id == "air_quality" else None
    return serving_disposition(source_id, status=entry["status"], served_product_ids=served,
                               health_key=health_key, legs=legs)


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _missing_work(legs) -> list[dict[str, Any]]:
    return [{"product_id": leg.product_id, "status": leg.status, "disposition": leg.disposition}
            for leg in legs if leg.status in {"unresolved", "retired"}]


def _unmet_criteria(legs, *, schema=SCHEMA) -> list[dict[str, Any]]:
    """Requirements the rows themselves leave open; derived, never supplied."""
    unmet: list[dict[str, Any]] = []
    for field in UNKNOWN_FIELDS:
        if schema == LEGACY_SCHEMA:
            unmet.append({"field": field, "products": "all", "status": "unknown",
                          "needs": "Exact current provider documentation or a measured record for that product."})
            continue
        fields = {leg.product_id: _provider_fields(leg, schema=schema)[field] for leg in legs}
        for status in ("unknown", "partial"):
            members = sorted(product_id for product_id, fact in fields.items()
                             if (fact is None if status == "unknown" else fact is not None and fact["status"] == "partial"))
            if members:
                unmet.append({"field": field, "products": members, "status": status,
                              "needs": "Exact current provider documentation or a measured record for that product."})
    unmet.append({"field": "current_availability", "products": "all", "status": "unverified",
                  "needs": "Observed qualified collection; static contracts cannot show it."})
    unresolved = {leg.product_id: sorted(code for code, item in restriction_enforcement(leg).items()
                                         if item["basis"] == "unresolved") for leg in legs}
    unresolved = {product_id: codes for product_id, codes in unresolved.items() if codes}
    if unresolved:
        unmet.append({"field": "restriction_enforcement", "products": sorted(unresolved),
                      "codes": sorted({code for codes in unresolved.values() for code in codes}),
                      "status": "unresolved",
                      "needs": "A product-specific automated check; advisory text or another product's check is not one."})
    return unmet


def _schema_legs(legs, schema):
    return legs if schema in _EXPANDED_INVENTORY_SCHEMAS else tuple(leg for leg in legs if leg.product_id not in _V5_PRODUCTS)


def product_contract_document(legs=LEGS, registry=REGISTRY_CONTRACTS, *, schema=SCHEMA) -> dict[str, Any]:
    """Current product facts or exact prior published documents."""
    if type(schema) is not str or schema not in _SCHEMAS:
        raise ValueError("source_product_export_schema")
    registry = _schema_registry(registry, schema)
    if legs is LEGS:
        legs = _inventory_legs(schema)
    validate_legs(legs, registry, schema=schema)
    legs = _schema_legs(legs, schema)
    adapters = []
    for row in registry:
        members = [leg for leg in legs if leg.source_id == row.source_id]
        adapters.append({
            "source_id": row.source_id,
            "registry_kind": row.kind,
            "health_keys": list(row.health_keys),
            "product_ids": [leg.product_id for leg in members],
            "chains": sorted({leg.chain for leg in members}),
            "unresolved_product_ids": [leg.product_id for leg in members if leg.status == "unresolved"],
            "retired_product_ids": [leg.product_id for leg in members if leg.status == "retired"],
        })
    rows = []
    for leg in legs:
        item = asdict(leg)
        item.update(_provider_fields(leg, schema=schema))
        item["configured_collection_rule"] = next(r.collection_rule for r in registry if r.source_id == leg.source_id)
        item["claim_permission_granted"] = False
        item["restriction_enforcement"] = restriction_enforcement(leg)
        rows.append(item)
    restrictions = {}
    for code, (meaning, enforcement) in RESTRICTIONS.items():
        advisory = enforcement == ADVISORY
        restrictions[code] = {"meaning": meaning, "basis": "advisory" if advisory else "scoped_checks",
                              "reference": _ADVISORY if advisory else None,
                              "checks": [] if advisory else [{"applies_to": selector, "reference": ref}
                                  for selector, ref in enforcement if schema in _EXPANDED_INVENTORY_SCHEMAS or selector not in _V5_PRODUCTS]}
    body = {
        "schema": schema,
        "registry_schema_version": REGISTRY_SCHEMA_VERSION,
        "purpose": PURPOSE,
        "claim_permission_granted": False,
        "current_availability": "unverified",
        "operational_recovery": "not_established",
        "source_independence": "not_established",
        "coverage_denominator": None,
        "unknown_fields": list(UNKNOWN_FIELDS),
        "restrictions": restrictions,
        "adapters": adapters,
        "products": rows,
        "shared_upstream_groups": shared_upstream_groups(legs),
        "missing_work": _missing_work(legs),
        "unmet_criteria": _unmet_criteria(legs, schema=schema),
    }
    body = json.loads(_canonical(body))  # JSON-native: identical once detached and reloaded
    return {**body, "contracts_sha256": hashlib.sha256(_canonical(body).encode()).hexdigest()}


_LEG_FIELDS = tuple(ProductLeg.__dataclass_fields__)
_TUPLE_FIELDS = frozenset({"health_keys", "claim_restrictions", "code_refs", "claim_permissions"})
_ROW_KEYS = frozenset({*_LEG_FIELDS, *UNKNOWN_FIELDS, "configured_collection_rule", "claim_permission_granted",
                       "restriction_enforcement"})
_DOCUMENT_KEYS = frozenset({"schema", "registry_schema_version", "purpose", "claim_permission_granted",
                            "current_availability", "operational_recovery", "source_independence",
                            "coverage_denominator", "unknown_fields", "restrictions", "adapters", "products",
                            "shared_upstream_groups", "missing_work", "unmet_criteria", "contracts_sha256"})


def _decode_leg(row: Any, *, schema=SCHEMA) -> ProductLeg:
    if type(row) is not dict or set(row) != _ROW_KEYS:
        raise ValueError("source_product_export_row")
    values: dict[str, Any] = {}
    for field in _LEG_FIELDS:
        value = row[field]
        if field in _TUPLE_FIELDS:
            if type(value) is not list or len(value) > 32 or any(type(item) is not str for item in value):
                raise ValueError("source_product_export_row")
            value = tuple(value)
        elif field == "runtime_leg_label":
            if value is not None and type(value) is not str:
                raise ValueError("source_product_export_row")
        elif type(value) is not str or len(value) > 300:
            raise ValueError("source_product_export_row")
        values[field] = value
    leg = ProductLeg(**values)
    expected_provider = _provider_fields(leg, schema=schema)
    if values["claim_permissions"] or row["claim_permission_granted"] is not False \
            or any(row[field] != expected_provider[field] for field in UNKNOWN_FIELDS):
        raise ValueError("source_product_export_permission")
    if type(row["restriction_enforcement"]) is not dict or type(row["configured_collection_rule"]) is not str:
        raise ValueError("source_product_export_row")
    return leg


def decode_product_contract_document(document: Any) -> dict[str, Any]:
    """Validate a detached export's decoded rows, not just its digest.

    The digest binds bytes, not truth. Rows must decode to the finite supported
    inventory with valid kinds, parents, health keys, restrictions and scoped
    enforcement, and every summary is recomputed from those rows. Unknown
    versions or data are refused (held by the caller), never coerced.
    """
    if type(document) is not dict or type(document.get("schema")) is not str \
            or document["schema"] not in _SCHEMAS or set(document) != _DOCUMENT_KEYS \
            or document.get("registry_schema_version") != REGISTRY_SCHEMA_VERSION \
            or type(document["registry_schema_version"]) is not int or document.get("purpose") != PURPOSE \
            or document.get("unknown_fields") != list(UNKNOWN_FIELDS):
        raise ValueError("source_product_export_schema")
    digest = document["contracts_sha256"]
    body = {key: value for key, value in document.items() if key != "contracts_sha256"}
    try:
        canonical = _canonical(body)
    except (TypeError, ValueError, RecursionError):
        raise ValueError("source_product_export_schema") from None
    if type(digest) is not str or hashlib.sha256(canonical.encode()).hexdigest() != digest:
        raise ValueError("source_product_export_digest")
    if document["claim_permission_granted"] is not False or document["operational_recovery"] != "not_established" \
            or document["current_availability"] != "unverified" or document["coverage_denominator"] is not None \
            or document["source_independence"] != "not_established":
        raise ValueError("source_product_export_permission")
    rows = document["products"]
    if type(rows) is not list or len(rows) > 256:
        raise ValueError("source_product_export_row")
    legs = tuple(_decode_leg(row, schema=document["schema"]) for row in rows)
    validate_legs(legs, REGISTRY_CONTRACTS, schema=document["schema"])
    if legs != _schema_legs(_inventory_legs(document["schema"]), document["schema"]):
        raise ValueError("source_product_export_inventory")
    expected = product_contract_document(legs, schema=document["schema"])
    if [row["restriction_enforcement"] for row in rows] != [row["restriction_enforcement"] for row in expected["products"]]:
        raise ValueError("source_product_export_enforcement")
    if rows != expected["products"]:
        raise ValueError("source_product_export_row")
    if document["restrictions"] != expected["restrictions"]:
        raise ValueError("source_product_export_restrictions")
    if document["adapters"] != expected["adapters"]:
        raise ValueError("source_product_export_adapters")
    for key in ("shared_upstream_groups", "missing_work", "unmet_criteria"):
        if document[key] != expected[key]:
            raise ValueError("source_product_export_summary")
    return {
        "contracts_sha256": digest,
        "product_ids": sorted(leg.product_id for leg in legs),
        "adapters": len(expected["adapters"]),
        "missing_work": expected["missing_work"],
        "unmet_criteria": expected["unmet_criteria"],
    }


def verify_product_contract_document(document: Any) -> str:
    """Return the export identity after full decoded validation."""
    return decode_product_contract_document(document)["contracts_sha256"]
