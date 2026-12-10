"""Source-bound current publication overlay, retaining ambiguity and tiny intersections."""
from __future__ import annotations
import hashlib
import html
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from itertools import combinations
import pyproj
import shapely
from pyproj import Transformer
from shapely.geometry import Polygon, MultiPolygon, shape, mapping
from shapely.ops import transform, unary_union
from shapely.validation import explain_validity

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/consultation-2026-09-18'
OUT = ROOT / 'outputs/consultation-2026-09-18'
NS = {'k': 'http://www.opengis.net/kml/2.2'}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def check_geometry(g, label):
    if g.is_empty or not g.is_valid or g.geom_type not in ('Polygon', 'MultiPolygon'):
        raise ValueError(f'{label}: {explain_validity(g)}, {g.geom_type}, empty={g.is_empty}')
    return g


def parse_kml(content):
    sites, district = {}, None
    for pm in ET.fromstring(content).findall('.//k:Placemark', NS):
        values = {d.attrib['name']: d.findtext('k:value', default='', namespaces=NS)
                  for d in pm.findall('k:ExtendedData/k:Data', NS)}
        polygons = []
        for p in pm.findall('.//k:Polygon', NS):
            def ring(path):
                text = p.findtext(path, namespaces=NS)
                if text is None:
                    raise ValueError('Missing polygon ring')
                return [tuple(map(float, point.split(',')[:2])) for point in text.split()]
            outer = ring('k:outerBoundaryIs/k:LinearRing/k:coordinates')
            holes = [[tuple(map(float, point.split(',')[:2])) for point in e.text.split()]
                     for e in p.findall('k:innerBoundaryIs/k:LinearRing/k:coordinates', NS)]
            polygons.append(Polygon(outer, holes))
        g = check_geometry(MultiPolygon(polygons) if len(polygons) > 1 else polygons[0], values.get('Policy', 'district'))
        if 'Policy' not in values:
            if district is not None:
                raise ValueError('Multiple district geometries')
            district = g
            continue
        # Never use the known truncated Policy R_1 field.
        match = re.fullmatch(r'(?:Policy\s+)?(\d+\.\d+)(?::.*)?', values['Policy'])
        if not match or match[1] in sites:
            raise ValueError(f'Ambiguous/duplicate policy: {values["Policy"]}')
        sites[match[1]] = (g, values)
    if district is None:
        raise ValueError('District geometry missing')
    return sites, district


def relation(site, admin, config):
    inter = site.intersection(admin)
    if inter.is_empty:
        return None
    area = inter.area
    fraction = area / site.area
    if area == 0:
        status = 'BOUNDARY_CONTACT_ONLY'
    elif area < config['small_intersection_review_threshold_sqm'] or fraction < config['small_intersection_review_threshold_site_fraction']:
        status = 'SMALL_POSITIVE_INTERSECTION_REQUIRES_REVIEW'
    else:
        status = 'POSITIVE_AREA_INTERSECTION'
    return dict(intersection_sqm=area, site_area_fraction=fraction, relation=status)


def main():
    config = json.loads((DATA/'geography-overlay-contract.json').read_text())
    for source in config['sources']:
        if hashlib.sha256((ROOT/source['path']).read_bytes()).hexdigest() != source['sha256']:
            raise ValueError(f'Source changed: {source["path"]}')
    source_paths = {Path(s['path']).suffix: ROOT/s['path'] for s in config['sources']}
    with zipfile.ZipFile(source_paths['.kmz']) as z:
        raw_sites, raw_district = parse_kml(z.read('doc.kml'))
    admins = json.loads(source_paths['.geojson'].read_text())
    if len(raw_sites) != config['expected_policy_geometries'] or len(admins['features']) != config['expected_administrative_features']:
        raise ValueError('Source count changed')
    if admins['numberMatched'] != admins['numberReturned'] or admins['numberReturned'] != len(admins['features']):
        raise ValueError('Truncated administrative layer')
    if not admins['crs']['properties']['name'].endswith('EPSG::4326'):
        raise ValueError('Unexpected administrative CRS')
    t = Transformer.from_crs(config['source_crs'], config['measurement_crs'], always_xy=True)
    project = lambda g: check_geometry(transform(t.transform, g), 'projected')
    sites = {p: (project(g), attrs) for p,(g,attrs) in raw_sites.items()}
    district = project(raw_district)
    areas = [(f, project(check_geometry(shape(f['geometry']),f['id']))) for f in admins['features']]
    area_union = unary_union([g for _,g in areas])
    rows, features = [], []
    for policy,(site,attrs) in sorted(sites.items(), key=lambda x:tuple(map(int,x[0].split('.')))):
        intersections = []
        for f,area in areas:
            hit = relation(site,area,config)
            if hit is None: continue
            props=f['properties']
            intersections.append(dict(administrative_feature_id=f['id'], name=props['name'], code=props['code'], administrative_type=props['descriptio'], is_civil_parish=props['descriptio']=='Civil Parish or Community', **hit))
        positive=sum(h['intersection_sqm'] for h in intersections)
        covered=site.intersection(area_union).area
        row=dict(policy_id=policy,title=html.unescape(attrs['Policy nam']), source_policy_label=attrs['Policy'], raw_policy_r_1=attrs.get('Policy R_1'), geometry_status='VALID_ORIGINAL_NO_REPAIR', polygon_parts=len(raw_sites[policy][0].geoms) if raw_sites[policy][0].geom_type=='MultiPolygon' else 1, mapped_area_sqm=site.area, administrative_intersections=intersections, uncovered_by_administrative_layer_sqm=site.difference(area_union).area, outside_mapped_district_sqm=site.difference(district).area, administrative_overlap_excess_sqm=max(0,positive-covered), status='MECHANICAL_OVERLAY_NOT_LEGAL_BOUNDARY_OR_DEMAND_ALLOCATION')
        rows.append(row)
        features.append(dict(type='Feature',geometry=mapping(raw_sites[policy][0]),properties={k:v for k,v in row.items() if k!='administrative_intersections'}))
    overlaps=[]
    for (a,(ga,_)),(b,(gb,_)) in combinations(sites.items(),2):
        hit=relation(ga,gb,config)
        if hit:
            overlaps.append(dict(policy_a=a,policy_b=b,**hit,policy_b_area_fraction=hit['intersection_sqm']/gb.area))
    catalogue=json.loads((OUT/'current-policy-catalogue.json').read_text())
    numbered={n['policy_id'] for n in catalogue['nodes'] if n['kind']=='NUMBERED_AREA_POLICY'}
    if numbered-set(sites)!=set(config['missing_numbered_policy_geometries']) or set(sites)-numbered:
        raise ValueError('Geometry/catalogue policy mismatch')
    unlocated=[dict(node_id=n['node_id'],title=n['title'],status='GEOMETRY_NOT_IN_PUBLISHED_ALLOCATION_KMZ; NOT_ASSIGNED_FROM_NAME') for n in catalogue['nodes'] if n['node_id'] not in {'area-policy:'+p for p in sites}]
    review=[]
    for r in rows:
        if r['outside_mapped_district_sqm']>0 or r['uncovered_by_administrative_layer_sqm']>0 or r['administrative_overlap_excess_sqm']>1e-6 or any(h['relation']!='POSITIVE_AREA_INTERSECTION' for h in r['administrative_intersections']):
            review.append(r['policy_id'])
    result=dict(scope=config['scope'],sources=config['sources'],method=dict(source_crs=config['source_crs'],measurement_crs=config['measurement_crs'],axis_order='always_xy longitude/latitude',shapely_version=shapely.__version__,pyproj_version=pyproj.__version__,coordinate_operation=t.get_last_used_operation().description,coordinate_operation_accuracy_m=t.get_last_used_operation().accuracy,small_intersection_thresholds_are_review_flags_only=True,repair='NONE',demand_allocation_by_area=False), counts=dict(mapped_policies=len(rows),administrative_features=len(areas),unlocated_reference_nodes=len(unlocated)),policies=rows,policy_intersections=overlaps,unlocated_references=unlocated,geometry_review_queue=review,formal_representation_clearance=False)
    write_json(OUT/'published-site-parish-crosswalk.json',result)
    write_json(OUT/'published-site-boundaries.geojson',dict(type='FeatureCollection',features=features))
    parish_rows=[]
    for f,_ in areas:
        matches=[dict(policy_id=r['policy_id'],title=r['title'],**h) for r in rows for h in r['administrative_intersections'] if h['administrative_feature_id']==f['id']]
        parish_rows.append(dict(feature_id=f['id'],name=f['properties']['name'],administrative_type=f['properties']['descriptio'],policy_intersections=matches,scope='Published mapped numbered policies only; saved sites, unmapped policy 4.10 and alternatives remain incomplete. No allocation of demand or mandate.'))
    write_json(OUT/'parish-site-index.json',dict(areas=parish_rows))
    lines=['# Published site boundaries and parish crosswalk','','This is a reproducible overlay of the retained official map and council administrative boundaries, not a legal boundary determination. Bath is an unparished area. Land-area percentages do not allocate homes, demand, representation authority or infrastructure catchments.','','57 mapped policies are checked against all 52 administrative features. Policy 4.10 and the 67 saved/safeguarded references have no geometry in this allocation KMZ; they remain explicitly unlocated. The alternatives inventory is also incomplete.','','Every positive intersection is retained. Tiny intersections below 1 sqm or 0.01% of site area are flagged for review, not deleted. Source boundary precision and transformation accuracy limit interpretation. Multipart polygons remain within one policy record.','','| Policy | Site | Administrative areas (% of mapped land) | Uncovered sqm |','|---|---|---|---:|']
    for r in rows:
        hits='; '.join(h['name']+f" ({h['site_area_fraction']*100:.4f}%"+('; review tiny overlap' if h['relation'].startswith('SMALL') else '; boundary contact only' if h['relation'].startswith('BOUNDARY') else '')+')' for h in r['administrative_intersections'])
        lines.append(f"| {r['policy_id']} | {r['title']} | {hits or 'UNASSIGNED'} | {r['uncovered_by_administrative_layer_sqm']:.3f} |")
    lines += ['','## Limits and source trail','','Small exterior areas may reflect different boundary generalisation or coordinate precision; they are not proof of cross-boundary development. Review the exact source boundary and site diagram before assigning legal significance. Positive site-to-site overlaps are recorded separately and must not be double-counted.','','[Machine-readable crosswalk](published-site-parish-crosswalk.json), [parish index](parish-site-index.json), [retained-coordinate geometry](published-site-boundaries.geojson). Source URLs, hashes, operations, raw intersections and unresolved nodes are retained in the crosswalk.','','Saved-policy status and operative text are being reviewed separately. No complete all-site coverage or formal representation clearance follows from this overlay.','']
    (OUT/'published-site-parish-crosswalk.md').write_text('\n'.join(lines))
    print(json.dumps(dict(counts=result['counts'],review_queue=review,positive_policy_overlaps=[o for o in overlaps if o['intersection_sqm']>0],coordinate_operation=result['method']),indent=2))

if __name__=='__main__': main()
