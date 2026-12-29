"""Code-supported source inventory. Metadata never grants scientific permission.

No adapter imports, network, environment/credential reads or acquisition occurs
here. Collection rules describe wired code, not an active schedule or provider SLA.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re

SCHEMA_VERSION = 1
PURPOSE = "wired_inventory_not_activation_or_claim_permission"
CLAIM_POLICY = "Existing per-story evidence and required checks remain mandatory."
UNKNOWN_LIMITS = (
    "Current access and availability",
    "Provider quota and update guarantee",
    "Reuse rights for a particular product",
    "Scientific qualification of an individual story",
    "Geographic completeness and missed events",
)
_CYCLE = "Each eligible alerts run; existing deduplication and story limits still apply."
_DATED = "Use the product's own date or valid period; collection time is not measurement time."
_KEY = re.compile(r"[a-z][a-z0-9_]{0,79}\Z")
_FAMILIES = frozenset({
    "mixed", "forecast_model", "station_points", "satellite_analysis",
    "official_warning", "official_report", "derived_index", "discovery", "internal",
})


@dataclass(frozen=True)
class SourceContract:
    source_id: str
    health_keys: tuple[str, ...]
    kind: str
    entry_point: str
    scope: str
    data_family: str
    provenance: str
    collection_rule: str
    time_rule: str
    claim_limit: str
    evidence_files: tuple[str, ...]


def _source(source_id, module, function, scope, family, provenance, claim_limit,
            *, health=None, collection=_CYCLE, time_rule=_DATED, support=(), kind="adapter"):
    entry_file = f"src/orchestrator/sources/{module}.py"
    return SourceContract(source_id, health or (source_id,), kind,
                          f"{entry_file}:{function}", scope, family, provenance,
                          collection, time_rule, claim_limit, (entry_file, *support))


CONTRACTS = (
    _source("awc_observed", "awc_observed", "run_awc_observed",
        "Named reporting airports: same-time cross-country temperatures or one qualified observed gust.",
        "station_points", "NOAA Aviation Weather Center decoded METARs and reporting-station catalogue.",
        "Observed airport temperature contrast or primary-body 50–100 kt gust; no sustained-wind, impact, global ranking, record, rarity, cause or forecast claim.",
        collection="Default OFF; explicit observed-only opt-in and one-candidate/sample budget, no refill.",
        time_rule="Same UTC timestamp, at most two hours old; exact historical METAR and station metadata reread before writing, admission and sending.",
        support=("src/data/awc_observed.py", "src/data/awc_gust.py", "src/orchestrator/metar_report.py")),
    SourceContract("c3s_monthly", ("c3s_monthly",), "derived",
        "src/orchestrator/observed_report.py:run_observed_report",
        "One explicitly nominated previous completed-month global C3S temperature finding.",
        "official_report", "Copernicus C3S/ECMWF published retrospective ERA5 finding.",
        "Explicit observed_report workflow only; one candidate, no automatic discovery or substitute.",
        "Previous completed calendar month; source retrieval is not measurement time; reread before sending.",
        "Attributed publisher finding, not a new station measurement, independent global reconstruction or annual prediction.",
        ("src/orchestrator/observed_report.py", "src/data/c3s_monthly.py")),
    SourceContract("nino12_monthly_record", ("nino12_monthly_record",), "derived",
        "src/orchestrator/observed_report.py:run_observed_report",
        "One explicitly nominated previous-month regional ocean-temperature record off Peru and Ecuador.",
        "derived_index", "NOAA CPC monthly OISST v2.1 table and its 1991–2020 Niño 1+2 departures.",
        "Explicit observed_report nomination only; at most one manually reviewed text draft.",
        "Previous completed month in a contiguous table since 1982; exact rereads before writing, draft save and manual delivery.",
        "Regional sea-surface temperature departures and their series high.",
        ("src/orchestrator/observed_report.py", "src/editorial/nino12_monthly_story.py",
         "src/data/nino12_monthly_capture.py", "src/data/nino12_monthly_contract.py")),
    _source("open_meteo_extreme_signals", "open_meteo", "run_extreme_signals",
            "Configured cities and station candidates; not every place worldwide.", "mixed",
            "Open-Meteo forecasts/models and the separately gated GHCN station path.",
            "Keep forecast, model and station evidence distinct; a station record needs its qualified history.",
            support=("src/data/temperature_evidence.py", "src/data/ghcn.py", "src/data/ghcn_discovery.py")),
    _source("firms", "firms", "run_firms", "Configured fire-cluster selection and available source legs.", "mixed",
            "FIRMS satellite detections; an alternate leg retains its own provenance.",
            "A detection or alternate footprint is not burned area, a death toll or proof of fire cause.",
            support=("src/data/fire_source_contract.py", "src/data/firms.py", "src/data/admin0_geography.py")),
    _source("drought", "drought", "run_drought", "US Drought Monitor areas selected by the collector.", "official_report",
            "US Drought Monitor analysis.", "A regional drought analysis is not a local rainfall observation.",
            collection="Fridays on the collector's calendar; existing tier and deduplication guards apply.",
            support=("src/data/drought.py",)),
    _source("fire_footprint", "nifc", "run_fire_footprint", "US active incident records returned by the configured NIFC point-location feed.", "official_report",
            "NIFC WFIGS reported incident size in acres, with separately derived hectares.",
            "Reported size is not a measured burn perimeter, new daily burning or a growth rate; manual-only policy remains.",
            collection="After a successful collection, at most once per collector calendar date.",
            time_rule="The individual record's ModifiedOnDateTime_dt is at most four UTC calendar days old; modification/retrieval is not a measurement interval.",
            support=("src/data/fire_footprint.py",)),
    _source("co2", "co2", "run_co2", "NOAA GML series used for carbon-dioxide milestones.", "derived_index",
            "NOAA GML dated atmospheric CO2 series.", "A series milestone is not a local extreme-weather incident.",
            support=("src/data/co2.py",)),
    _source("ch4_milestone", "methane", "run_methane", "NOAA GML series used for methane milestones.", "derived_index",
            "NOAA GML dated methane series.", "A series milestone is not a local extreme-weather incident.",
            support=("src/data/methane.py",)),
    _source("nws_alerts", "nws_alerts", "run_nws_alerts", "Rare warnings selected from the saved NWS active-alert response.", "official_warning",
            "NWS issued alert products, including their issue, effective and expiry times.",
            "A warning or forecast does not prove the forecast impact occurred.",
            support=("src/data/nws_alerts.py",)),
    _source("official_warning", "official_warning", "run_official_warning_source",
            "One explicitly nominated English-original warning; not an autonomous provider feed.", "official_warning",
            "Exact retained source bytes and an independent issuer/origin/report/revision nomination.",
            "Attributed prospective warning only; no inferred observed impact, source authentication or translation.",
            collection="Only with an explicitly supplied WarningSource and EditorialScore; absent by default; no source fetch.",
            time_rule="Require coherent issue/capture/expiry times and an independently current matching source revision.",
            support=("src/editorial/official_warning.py", "src/editorial/warning_runtime.py", "src/two_bot/intern/warnings.py")),
    _source("nhc_advisory", "nhc_advisory", "run_nhc_advisory_source",
            "One explicitly nominated NHC public advisory (operator storm/advisory/hazard/place scope); not discovery.",
            "official_warning",
            "Exact CurrentStorms row and public-advisory bulletin bytes from the fixed www.nhc.noaa.gov products.",
            "Attributed NHC forecast only; no observed impact, inferred landfall, population or record; upstream expiry unknown.",
            collection="Only with THEHEAT_NHC_ADVISORY_ACQUISITION=1 and an explicit nomination; absent by default; "
                       "two fixed requests per current read and at most 32 per command.",
            time_rule="Issue non-future and at most 6 h old; operator recheck deadline at most 60 min after capture; "
                      "a fresh index/advisory read must match at each spend, admission and send boundary.",
            support=("src/data/nhc_advisory.py", "src/editorial/nhc_advisory.py",
                     "src/editorial/nhc_advisory_runtime.py", "src/two_bot/intern/nhc_advisory.py")),
    SourceContract("nhc", ("nhc",), "adapter", "src/orchestrator/cyclones.py:_process_cyclone_source",
                   "NHC Atlantic and East Pacific active-storm products.", "official_warning",
                   "NHC active-storm entries and their advisory products.", _CYCLE, _DATED,
                   "Keep advisory conditions and future forecast points distinct; do not infer landfall.",
                   ("src/orchestrator/cyclones.py", "src/data/nhc.py")),
    SourceContract("jtwc", ("jtwc",), "adapter", "src/orchestrator/cyclones.py:_process_cyclone_source",
                   "JTWC tropical warnings represented by the configured RSS products.", "official_warning",
                   "JTWC enhanced or plain RSS; South Pacific comparison uses original JTWC positions in NOAA IBTrACS.",
                   _CYCLE, _DATED,
                   "Keep advisory conditions and forecasts distinct. The position comparison covers qualifying archive tracks "
                   "in the same calendar month. Drafting requires the explicit scheduled text setting and matching current issue.",
                   ("src/orchestrator/cyclones.py", "src/data/jtwc.py", "src/data/cyclone_rarity.py", "src/editorial/jtwc_position_story.py")),
    _source("gdacs", "gdacs", "run_gdacs", "Disaster alerts/reports returned by the configured GDACS routes.", "official_report",
            "GDACS dated disaster products and explicit route provenance.",
            "One alert/report is not a complete incident census or a validated impact total.",
            support=("src/data/gdacs.py",)),
    _source("usgs_quakes", "usgs_quakes", "run_usgs_quakes", "Significant earthquakes returned by the USGS feed.", "official_report",
            "USGS event products.", "Earthquake magnitude alone does not certify weather relevance or human impacts.",
            support=("src/data/usgs_quakes.py",)),
    _source("copernicus_ems", "copernicus_ems", "run_copernicus_ems", "Flood mapping activations returned by the configured EMS routes.", "official_report",
            "Copernicus EMS Rapid Mapping activations and explicit alternate legs.",
            "A mapping activation is not a measured flood footprint or certified impact total.",
            support=("src/data/copernicus_ems.py",)),
    _source("sea_ice", "sea_ice", "run_sea_ice", "Arctic and Antarctic sea-ice extent series.", "satellite_analysis",
            "NSIDC series and explicitly retained alternate/cache provenance.",
            "Series extent and source dates must remain distinct from local ice conditions.",
            health=("sea_ice_arctic", "sea_ice_antarctic"),
            collection="Mondays on the collector's calendar; existing caps still apply.",
            support=("src/data/sea_ice.py",)),
    _source("enso", "enso", "run_enso", "NOAA CPC ENSO index series used by this collector.", "derived_index",
            "NOAA CPC dated index and transition products.", "An ENSO state is not a prediction of a specific local disaster.",
            collection="First day of the month on the collector's calendar.", support=("src/data/enso.py",)),
    _source("climate_indices", "climate_indices", "run_climate_indices", "NAO, AO, PDO and the derived NAO/AO alignment.", "derived_index",
            "NOAA index series; alignment is a derived combination.",
            "Do not turn an index or alignment into a supported local impact forecast.",
            health=("nao", "ao", "pdo", "nao_ao_alignment"),
            collection="First day of the month on the collector's calendar; existing annual caps apply.",
            support=("src/data/climate_indices.py",)),
    _source("ocean", "marine", "run_ocean", "Configured marine sampling points; not all oceans or buoys.", "forecast_model",
            "Open-Meteo Marine model/forecast products.", "A sampled model grid point is not a buoy observation.",
            support=("src/data/ocean.py",)),
    _source("ocean_sst", "ocean_sst", "run_ocean_sst", "Global ocean SST summary series used by this collector.", "satellite_analysis",
            "NOAA OISST v2.1 series via ClimateReanalyzer and retained alternate provenance.",
            "A global summary is not an individual coast's water temperature.", support=("src/data/ocean_sst.py",)),
    _source("ocean_sst_anomaly", "ocean_sst_anomaly", "run_ocean_sst_anomaly", "Configured regional SST-anomaly boxes and valid sampled cells.", "satellite_analysis",
            "NOAA Coral Reef Watch gridded anomaly products and native-product fallback.",
            "Qualified regional cells are not a global event/opportunity denominator.",
            support=("src/data/ocean_sst_anomaly.py", "src/data/crw_contract.py")),
    _source("air_quality", "air_quality", "run_air_quality", "Configured cities with separately enabled PM2.5 and dust windows.", "mixed",
            "CAMS via Open-Meteo model estimates; optional OpenAQ station corroboration.",
            "A model estimate is not a station observation; dust does not prove wildfire smoke or cause.",
            collection="Each eligible alerts run; PM2.5/dust flags and optional station access apply.",
            support=("src/data/air_quality_contract.py", "src/data/air_quality_availability.py")),
    _source("coral_dhw", "coral_dhw", "run_coral_dhw", "Configured coral-reef sites/regions in the CRW collector.", "satellite_analysis",
            "NOAA Coral Reef Watch heat-stress products and retained source leg.",
            "Heat stress is not observed bleaching, reef death or a measured local impact.",
            support=("src/data/coral_regional_contract.py", "src/data/coral_source_contract.py", "src/data/coral_dhw.py")),
    _source("water_levels", "co_ops", "run_water_levels", "Configured NOAA coastal-water-level stations.", "station_points",
            "NOAA CO-OPS station readings and their station/datum context.",
            "A station water level is not a supported regional inundation or damage claim.",
            support=("src/data/water_levels.py",)),
    _source("river_gauges", "river_gauges", "run_river_gauges", "Configured US river stations and explicitly mapped alternate points.", "mixed",
            "USGS gauge height plus NOAA NWPS thresholds; Open-Meteo/GloFAS model alternate.",
            "Model discharge is not an observed gauge height; retain the serving leg and units.",
            support=("src/data/river_gauges.py", "src/data/usgs_water_data.py", "src/data/nwps_observed_stage.py")),
    _source("gwis_wildfire_area", "gwis_wildfire", "run_gwis_wildfire",
            "One bounded GDACS wildfire search page and its selected current GWIS estimate.", "satellite_analysis",
            "Copernicus GWIS affected-area estimate and exact dated GDACS map.",
            "Affected-area estimate only; no physical burn scar, continuously burning area, impact or global census.",
            collection="Default off; one search and at most two exact follow-up GETs under a shared 12-second deadline.",
            time_rule="Recent detection UTC day and same current edition across search, report and map.",
            support=("src/data/gwis_wildfire_area.py", "src/data/_bulletin_http.py", "src/editorial/gwis_wildfire_story.py")),
    _source("arpae_reno_flood", "arpae_reno_flood", "run_arpae_reno_flood",
            "One Arpae Reno River gauge, Gandazzolo station 13252 near Bologna.",
            "station_points", "Arpae instantaneous gauge readings, variable catalogue and current station thresholds.",
            "Same-datum sample span and peak excess over the second local threshold. No impact, record or exact crossing time.",
            collection="Default off. One fixed station read, plus two fixed metadata reads only for a qualifying phase.",
            time_rule="Contiguous quarter-hour samples with below-threshold observations on both ends. Recession at most 12 hours old.",
            support=("src/data/_bulletin_http.py", "src/data/arpae_reno.py",
                     "src/editorial/arpae_reno_story.py", "src/media/arpae_reno_card.py")),
    _source("spc_observed_tornado", "spc_observed_tornado", "run_spc_observed_tornado",
            "One reported tornado and corroborating preliminary damage episode in the contiguous US.",
            "official_report", "SPC preliminary reports and the contemporaneous NWS observed warning editions.",
            "Confirmed occurrence and attributed building damage reports. No surveyed path, rating or final tally.",
            collection="Default off. At most two dated SPC tables and three fixed warning archive pages in 18 seconds.",
            time_rule="SPC day starts at 12 UTC. Same-office reports at most 25 minutes apart and 12 hours old.",
            support=("src/data/_bulletin_http.py", "src/data/spc_tornado.py", "src/media/published_radar.py",
                     "src/editorial/spc_tornado_story.py", "src/media/spc_tornado_card.py")),
    _source("asuncion_river", "asuncion_gauge", "run_asuncion_river",
            "One MADES surface-water gauge (2000086218) at Asunción, Paraguay.", "station_points",
            "MADES SIAGUAPY daily observed levels and the same gauge's published disaster threshold.",
            "Gauge-relative stage in metres. Daily labels do not locate the actual crossing within a day.",
            collection="Default off. Two fixed HTTPS GETs per check, no retries or redirects.",
            time_rule="Today or yesterday in Paraguay, with an exact two-week comparison and a recent new crossing.",
            support=("src/data/asuncion_river.py", "src/editorial/asuncion_river_story.py")),
    _source("ina_river", "river_gauges", "run_ina_river",
            "Opt-in Puerto Pilcomayo gauge in Argentina.", "station_points",
            "Direct Prefectura Naval Argentina readings and same-gauge evacuation threshold via INA.",
            "Gauge height in metres, not overland flood depth. One named station, no basin coverage claim.",
            collection="Default off; explicit observed-only opt-in. One fixed station query per collection.",
            support=("src/data/ina_river.py", "src/editorial/ina_river_story.py")),
    _source("eccc_daily_records", "eccc_daily_records", "run_eccc_daily_records",
            "Observed daily maximum-temperature area records in New Brunswick.", "official_report",
            "Environment Canada public Weather Summaries page, exact New Brunswick daily area issue.",
            "Limited to preliminary issuer area records for the named local calendar date. Ties are separate.",
            collection="Default off; explicit observed-only opt-in with one candidate per bulletin.",
            time_rule="Latest exact issue within 30 hours; observation date is the issuer's previous local day.",
            support=("src/data/eccc_daily_records.py", "src/editorial/eccc_area_story.py")),
    _source("eccc_pressure_records", "eccc_pressure_records", "run_eccc_pressure_records",
            "Environment Canada monthly land-pressure minima in Newfoundland and Labrador.", "official_report",
            "Official AWCN16 CWHX Newfoundland summary with a named prior provincial comparator.",
            "Scope is the named province and month, with both land observations at their reported stations.",
            collection="Default off. Up to two fixed public reads per check; no retries or redirects.",
            time_rule="Exact issue within 30 hours and completed observation on the reported local weekday.",
            support=("src/data/eccc_pressure_records.py", "src/data/eccc_daily_records.py", "src/editorial/eccc_pressure_story.py")),
    _source("sanews_storm_discovery", "sanews_storms", "run_sanews_storm_discovery",
            "South African government news reports about rain, storms and floods.",
            "discovery", "SAnews.gov.za RSS, three fixed listings and identified dated articles.",
            "Official reporting leads only. No incident credit, impact totals, measurement, draft or automatic publication.",
            collection="Default off. Up to eight public reads in an eligible alerts run.",
            time_rule="Exact publisher time within 48 hours. Listing days carry no time or event freshness claim.",
            support=("src/data/sanews_storms.py", "src/data/_bulletin_http.py"), kind="discovery"),
    _source("mato_grosso_flood", "mato_grosso_flood", "run_mato_grosso_flood",
            "One statewide impact assessment from the Mato Grosso do Sul state government.",
            "official_report", "Advertised state press feed plus its exact official observed damage report.",
            "Attributed numbers of damaged municipalities and the subset with emergency/calamity decrees.",
            collection="Default off. One state RSS read and at most one canonical article GET per check.",
            time_rule="Exact zoned release time, not the flood onset. Maximum 24 hours.",
            support=("src/data/mato_grosso_flood.py", "src/editorial/mato_grosso_flood_story.py")),
    _source("cge_flood_bulletin", "cge_flood_bulletin", "run_cge_flood_bulletin",
            "São Paulo city rainfall and named confirmed overflows from CGE.",
            "official_report", "Municipal completed-day bulletin index and selected individual article.",
            "City average through the stated local cutoff. Distinguish confirmed overflows, forecasts and station values.",
            collection="Default off. At most two bounded public reads per source check.",
            time_rule="Latest issue for the pinned completed city date. Observation cutoff within 30 hours.",
            support=("src/data/cge_flood_bulletin.py", "src/editorial/cge_flood_story.py")),
    _source("nws_precipitation_statement", "nws_precipitation_statement", "run_nws_precipitation_statement",
            "Reported storm rainfall from nearby Tampa Bay forecast office gauges.",
            "official_report", "NWS Tampa Bay Public Information Statement index and issue.",
            "Three distinct points in the same county. No county average, historical rank or impact claim.",
            collection="Default off. Only ordinary scheduled collection in observed-only mode.",
            time_rule="Current issue within 20 hours, with separate retained observation clocks.",
            support=("src/data/nws_precipitation_statement.py", "src/editorial/nws_rain_story.py")),
    _source("jma_snow_records", "jma_snow_records", "run_jma_snow_records",
            "Observed 24- or 72-hour station snowfall above the same month's pre-winter mark in Japan.",
            "official_report", "Dated JMA snowfall bulletin for the claimed window and official AMeDAS station catalog.",
            "Same-station historical comparison. No countrywide record, snow depth or impact assertion.",
            collection="Default off. At most one candidate and six public reads under a shared deadline per collection.",
            time_rule="Completed Japan calendar day. Times and observations must be within the 36-hour window.",
            support=("src/data/jma_snow.py", "src/editorial/jma_snow_story.py")),
    _source("nws_seattle_daily_snow", "nws_snow_records", "run_nws_snow_records",
            "Observed daily snowfall and previous record for the date at Seattle–Tacoma International Airport.",
            "official_report", "NWS Seattle daily climate report with fixed product identity.",
            "One airport's calendar date. No broader record, depth or impact claim.",
            collection="Default off. Ordinary schedule only. At most two bounded public reads per check.",
            time_rule="Completed local calendar day. Exact original issue within 18 hours.",
            support=("src/data/nws_completed_snow.py", "src/editorial/nws_snow_story.py")),
    _source("wis2_french_synop", "wis2_french_synop", "run_wis2_french_synop",
            "Five named coastal stations in western France, from Ouessant to Socoa.",
            "station_points", "Météo-France WIS2 hourly observations via the Met Office–NOAA Global Cache.",
            "Exact 10-minute and 1-hour gust observations. No sustained wind, forecast, record or area average.",
            collection="Default off. At most ten bounded public reads per source check on the ordinary schedule.",
            time_rule="Use one hour at least 15 minutes complete. Separate observed time from cache modification.",
            support=("src/data/wis2_french_synop.py", "src/data/_bulletin_http.py")),
    _source("nwps_major_forecasts", "river_gauges", "run_nwps_major_forecasts",
            "Opt-in NOAA national major-flood shortlist; at most two verified point forecasts.", "forecast_model",
            "NOAA NWPS gauge identity, flood-stage thresholds and issued point forecasts.",
            "A future major-stage point is forecast stage. Impacts are conditional on stage.",
            support=("src/data/nwps_major_forecasts.py", "src/two_bot/intern/nwps_forecast.py")),
    _source("ice_mass", "ice_mass", "run_ice_mass", "Greenland and Antarctica ice-mass series.", "satellite_analysis",
            "NASA GRACE-FO / JPL PODAAC regional series and retained cache provenance.",
            "A dated regional series change is not today's local melt measurement.",
            health=("ice_mass_greenland", "ice_mass_antarctica"),
            collection="Mondays on the collector's calendar; existing annual caps apply.", support=("src/data/ice_mass.py",)),
    _source("gpm_imerg", "gpm_imerg", "run_gpm_imerg", "Bounded configured-city selection and rotating rainfall scan.", "mixed",
            "GPM IMERG Late daily product; Final archive reference; model alternate remains labeled.",
            "A grid product/model is not a gauge record; product-window and gauge reconciliation remain required.",
            support=("src/data/gpm_imerg.py",)),
    _source("regional_observed", "regional_observed", "run_regional_observed",
            "Named stations in owner-supplied AEMET/IMD/SAWS packets; default off; not national coverage.",
            "station_points", "National-service observed station values from retained packets with their access contract.",
            "A source reporting day is not an exact UTC day; without a scoped comparator only value wording is supported.",
            collection="Only when THEHEAT_REGIONAL_OBSERVED is exactly 1 and packets are supplied; nothing is fetched.",
            support=("src/data/regional_observations.py",)),
    _source("nsidc_snow", "nsidc_snow", "run_nsidc_snow", "Provider-returned Snow Today SWE points; completeness is unverified.", "station_points",
            "NSIDC Snow Today dated snow-water-equivalent point product.",
            "Snow water equivalent is not snowfall depth; record claims require qualified history.",
            support=("src/data/nsidc_snow.py",)),
    _source("ozone_hole", "ozone_hole", "run_ozone_hole", "Antarctic ozone-hole series used by this collector.", "satellite_analysis",
            "NASA Ozone Watch dated area series.", "A seasonal area peak is not local UV exposure or a health impact measurement.",
            collection="August–November on the collector's calendar; existing annual cap applies.",
            support=("src/data/ozone_hole.py",)),
    _source("reanalysis_anomaly", "reanalysis_anomaly", "run_reanalysis_anomaly", "Configured sampled-city regions and retained daily climatology.", "forecast_model",
            "ERA5 reanalysis via Open-Meteo archive, compared with the configured climatology.",
            "Reanalysis is not station observation; samples do not establish a whole-region record.",
            collection="Only when the existing opt-in flag and required climatology allow collection.",
            support=("src/data/reanalysis_anomaly.py",)),
    _source("newsworthiness", "newsworthiness", "run_newsworthiness", "Retrieved cited events selected by this discovery lane.", "discovery",
            "NIFC feed and the existing grounded-search verification path.",
            "Discovery results are not scientifically qualified candidates or a global event census.",
            collection="Only when the existing newsworthiness opt-in flag allows collection.",
            support=("src/data/newsworthiness.py",), kind="discovery"),
    _source("synthesis_fire_drought_heat", "synthesis", "run_synthesis", "Overlaps among retained fire/drought/heat and marine components.", "mixed",
            "Derived combinations of the original component sources, not an independent feed.",
            "Co-occurrence does not establish causation; all component provenance and time bounds still apply.",
            kind="derived"),
    SourceContract("leaderboard", ("leaderboard",), "derived", "src/orchestrator/hot10.py:run_leaderboard",
                   "Configured city sample ranked against its attributable normals.", "mixed",
                   "Open-Meteo temperatures and the collector's retained normals.",
                   "Requested leaderboard runs; existing score/deduplication gates apply.", _DATED,
                   "A sample ranking is not the hottest places on Earth or a station-record table.",
                   ("src/orchestrator/hot10.py", "src/data/open_meteo.py")),
)

TELEMETRY_KEYS = ("load_cities", "budget", "twitter_metrics", "manual_publish", "auto_publish_due")


def validate_contracts(contracts=CONTRACTS):
    """Reject ambiguous ownership and malformed metadata before generation."""
    if not 1 <= len(contracts) <= 96:
        raise ValueError("source_registry_size")
    ids, keys = set(), set()
    for row in contracts:
        if not isinstance(row, SourceContract) or not _KEY.fullmatch(row.source_id) or row.source_id in ids:
            raise ValueError("source_registry_identity")
        ids.add(row.source_id)
        if row.kind not in {"adapter", "derived", "discovery"} or row.data_family not in _FAMILIES:
            raise ValueError("source_registry_family")
        if not row.health_keys or len(row.health_keys) > 8:
            raise ValueError("source_registry_health_keys")
        for key in row.health_keys:
            if not isinstance(key, str) or not _KEY.fullmatch(key) or key in keys or key in TELEMETRY_KEYS:
                raise ValueError("source_registry_ambiguous_health_key")
            keys.add(key)
        for value in (row.scope, row.provenance, row.collection_rule, row.time_rule, row.claim_limit):
            if not isinstance(value, str) or not 1 <= len(value) <= 300 or any(ord(c) < 32 for c in value):
                raise ValueError("source_registry_text")
        if not row.evidence_files or len(row.evidence_files) > 8 or len(set(row.evidence_files)) != len(row.evidence_files):
            raise ValueError("source_registry_evidence")
        for path in row.evidence_files:
            if not re.fullmatch(r"src/[a-zA-Z0-9_/]+\.py", path) or ".." in path:
                raise ValueError("source_registry_evidence")
        file, separator, name = row.entry_point.partition(":")
        if separator != ":" or file not in row.evidence_files or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", name):
            raise ValueError("source_registry_entry_point")


def registry_document(root: Path) -> dict:
    """Generate from local code bytes only; no source/client modules are executed."""
    validate_contracts()
    paths = {"src/data/source_registry.py", "src/orchestrator/run_alerts.py", "src/orchestrator/hot10.py"}
    paths.update(path for row in CONTRACTS for path in row.evidence_files)
    body = {
        "schema_version": SCHEMA_VERSION,
        "purpose": PURPOSE,
        "claim_policy": CLAIM_POLICY,
        "unknown_limits": list(UNKNOWN_LIMITS),
        "provider_quota": None,
        "reuse_rights": None,
        "current_availability": "unverified",
        "coverage_denominator": None,
        "claim_permission_granted": False,
        "sources": [asdict(row) for row in CONTRACTS],
        "telemetry_keys": list(TELEMETRY_KEYS),
        "referenced_code_sha256": {path: hashlib.sha256((root / path).read_bytes()).hexdigest() for path in sorted(paths)},
        "evidence_scope": "Referenced local code inventory; not live/provider/transitive-source qualification.",
    }
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    return {**body, "registry_sha256": digest}
