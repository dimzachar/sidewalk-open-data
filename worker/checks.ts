import { env } from "cloudflare:workers";

const CITY = "https://gis.dimosagn.gr/geoserver/agnvec/wfs?service=WFS&version=1.1.0&request=GetFeature&resultType=hits&typeName=agnvec:";
/** Municipal layers the dataset is made from. A new count means there is newer data to fetch. */
export const LAYERS = [
	"roa_pol_odiko_diktyo_entos_oikismon",
	"roa_pol_odiko_diktyo_ektos_oikismon",
	"roa_pol_pezodromos",
	"epo_lin_poleodomiki_grammi",
	"edu_poi_scholikes_monades",
	"cprot_las_choroi_parochis_ygeias",
	"ugs_lin_diadromi_tyflon",
];
/** The layer of another town, counted the same way. */
export const CHALANDRI =
	"https://services.chalandri.gr/geoserver/ows?service=WFS&version=1.1.0&request=GetFeature&resultType=hits&typeName=Dimos_Chalandriou:sw_walkability";
/** The street and ramp layers of Chania. */
export const CHANIA =
	"https://gisservices.chania.gr/geoserver/wfs?service=WFS&version=1.1.0&request=GetFeature&resultType=hits&typeName=chaniavec:";
/** Pages the map sends its readers to. */
export const PAGES = {
	"mobility plan": "https://www.agiosnikolaos.gr/svak-agiou-nikolaou/",
	"Walkable Athens": "https://walkable.cityofathens.gr/",
	"Lamia accessibility plan":
		"https://www.lamia.gr/sites/default/files/field/file/article/2023-11/%CE%A0%CE%91%CE%A1%CE%91%CE%94%CE%9F%CE%A4%CE%95%CE%9F%201_%CE%A3%CE%91%CE%A0%20%CE%94%CE%97%CE%9C%CE%9F%CE%A5%20%CE%9B%CE%91%CE%9C%CE%99%CE%95%CE%A9%CE%9D.pdf",
	"Rafina mobility plan":
		"https://rafina-pikermi.gr/wp-content/uploads/2023/02/%CE%9A%CE%95%CE%A6-8-%CE%95%CE%9D%CE%91%CE%9B%CE%9B%CE%91%CE%9A%CE%A4%CE%99%CE%9A%CE%97-%CE%9C%CE%95%CE%A4%CE%91%CE%9A__%CE%95%CE%9A%CE%942.pdf",
	"Acharnes mobility plan": "https://acharnes.gr/sites/default/files/%CE%A3%CE%92%CE%91%CE%9A%20%CE%A3%CE%A4%CE%91%CE%94%CE%99%CE%9F2.zip",
	"Elefsina mobility plan":
		"https://elefsina.gr/sites/default/files/%CE%A3%CF%84%CE%AC%CE%B4%CE%B9%CE%BF%202_%CE%A3%CE%92%CE%91%CE%9A%20%CE%95%CE%BB%CE%B5%CF%85%CF%83%CE%AF%CE%BD%CE%B1%CF%82.pdf",
	"Heraklion city blocks": "https://data.europa.eu/data/datasets/gis-heraklion-wms-herakliovect-tsp_pol_ot",
	"Patras city blocks": "https://gissrvweb.geopatras.gr/webapps/g-opengeodata/",
	"Ilion city blocks": "https://data.europa.eu/data/datasets/gis-ilion-wms-ilionvec-tsp_pol_oikodomika_tetragona",
	"Keratsini-Drapetsona city blocks": "https://data.europa.eu/data/datasets/gis-keratsini-drapetsona-wms-vec-ydom_pol_ot",
	"Maroussi city blocks": "https://data.europa.eu/data/datasets/gis-maroussi-wms-maroussi-mar_ot_pl_geom_new_kxkf_v2",
	"Egaleo city blocks": "https://data.europa.eu/data/datasets/gis-egaleo-wms-gis-tsp_pol_ot",
	"Agia Paraskevi city blocks": "https://data.europa.eu/data/datasets/gis-agia-paraskevi-wms-vec-tsp_pol_ot_xoris_tropop_ex",
	"Agrinio city blocks": "https://data.europa.eu/data/datasets/gis-agrinio-wms-agriniovec-tsp_pol_ot",
	"Kalamata city blocks": "https://data.europa.eu/data/datasets/gis-kalamata-wms-klmtvec-tsp_pol_ot",
	"Messolonghi city blocks": "https://data.europa.eu/data/datasets/gis-messolonghi-wms-mesvec-tsp_pol_ot",
	"Nikaia city blocks": "https://data.europa.eu/data/datasets/a55eca78-e69f-426d-9c64-78f3478587aa",
	"Rentis city blocks": "https://data.europa.eu/data/datasets/a44eae5a-ffcf-4c45-bb74-dfc1134dfb91",
	"NTUA thesis": "https://dspace.lib.ntua.gr/xmlui/handle/123456789/3323",
};

async function get(url: string): Promise<Response> {
	const response = await fetch(url, { signal: AbortSignal.timeout(20_000) });
	if (response.ok) {
		return response;
	}
	await response.body?.cancel();
	throw new Error(`answered ${response.status}`);
}

async function count(url: string): Promise<string> {
	const found = /numberOfFeatures="(\d+)"/.exec(await (await get(url)).text());
	if (!found?.[1]) {
		throw new Error("gave no count");
	}
	return `${found[1]} features`;
}

async function open(url: string): Promise<string> {
	await (await get(url)).body?.cancel();
	return "online";
}

/** Remember the state of one thing. A failure keeps the last known value, so an outage never looks like a change. */
export async function note(name: string, look: () => Promise<string>): Promise<void> {
	let value: string | null = null;
	let problem: string | null = null;
	try {
		value = await look();
	} catch (error) {
		problem = error instanceof Error ? error.message : String(error);
	}
	await env.REPORTS.prepare(
		`INSERT INTO checks (name, value, checked_at, failing_since, problem) VALUES (?1, ?2, ?4, iif(?3 IS NULL, NULL, ?4), ?3)
		 ON CONFLICT DO UPDATE SET checked_at = ?4, problem = ?3,
			failing_since = iif(?3 IS NULL, NULL, coalesce(failing_since, ?4)),
			previous = iif(?2 IS NOT NULL AND value IS NOT NULL AND ?2 <> value, value, previous),
			changed_at = iif(?2 IS NOT NULL AND value IS NOT NULL AND ?2 <> value, ?4, changed_at),
			value = coalesce(?2, value)`,
	)
		.bind(name, value, problem, new Date().toISOString())
		.run();
}

export async function runChecks(): Promise<void> {
	await Promise.all([
		...LAYERS.map((layer) => note(`layer ${layer}`, () => count(CITY + layer))),
		note("layer Chalandri sw_walkability", () => count(CHALANDRI)),
		note("layer Chania streets", () => count(`${CHANIA}svak_lin_net_road_study_area`)),
		note("layer Chania ramps", () => count(`${CHANIA}svak_lin_rampes_amea`)),
		...Object.entries(PAGES).map(([name, url]) => note(`page ${name}`, () => open(url))),
	]);
}
