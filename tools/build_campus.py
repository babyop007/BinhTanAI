"""Convert an OSM XML extract into the local map. See CAMPUS.md for provenance."""
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BBOX = '106.6019,10.7630,106.60465,10.7659'
LAT, LON = 10.76445, 106.60323
LAT_R = math.radians(LAT)
E2 = 0.00669437999014
K = 1 - E2 * math.sin(LAT_R)**2
EAST = 6378137 * math.cos(LAT_R) / math.sqrt(K)
NORTH = 6378137 * (1 - E2) / K**1.5


def xy(node):
    # Local tangent plane at the hospital, x east, z south, y up.
    return [round(math.radians(float(node.get('lon')) - LON) * EAST, 2),
            round(math.radians(LAT - float(node.get('lat'))) * NORTH, 2)]


def extract(source):
    root = ET.parse(source).getroot()
    nodes = {n.get('id'): n for n in root.findall('node')}
    ways = {w.get('id'): w for w in root.findall('way')}
    building = next(r for r in root.findall('relation') if r.get('id') == '14479604')
    used = {}

    def tags(element):
        return {t.get('k'): t.get('v') for t in element.findall('tag')}

    def way(i):
        w = ways[str(i)]
        used[str(i)] = int(w.get('version'))
        return [p.get('ref') for p in w.findall('nd')]

    def outline(i):
        refs = way(i)
        if refs[0] != refs[-1]:
            raise ValueError(f'Unclosed ring {i}')
        return [xy(nodes[r]) for r in refs[:-1]]

    def rings(role):
        return [outline(p.get('ref')) for p in building.findall('member') if p.get('role') == role]

    shell, = rings('outer')
    paths, junctions, gates, closed = [], {}, [], []
    for i in (609105345, 609105346, 609105347, 609105348, 609105349, 609111987, 609111988, 717601461):
        refs = way(i)
        if tags(ways[str(i)]).get('highway') != 'service':
            raise ValueError('Check classification of road ' + str(i))
        paths.append(refs)
        for ref in refs:
            junctions[ref] = xy(nodes[ref])
            t = tags(nodes[ref])
            if t.get('barrier') == 'gate':
                gates.append(ref)
            if t.get('access') in ('private', 'no') or t.get('foot') == 'no':
                closed.append(ref)
        if any(tags(ways[str(i)]).get(k) in ('no', 'private') for k in ('access', 'foot')):
            raise ValueError('Review access restrictions on ' + str(i))

    def line(*ids):
        refs = []
        for i in ids:
            part = way(i)
            if refs and refs[-1] != part[0]:
                raise ValueError('Street no longer continuous')
            refs += part[1:] if refs else part
        return [xy(nodes[r]) for r in refs]

    return dict(attribution='© OpenStreetMap contributors', license='ODbL 1.0',
                copyright='https://www.openstreetmap.org/copyright',
                source='https://api.openstreetmap.org/api/0.6/map?bbox=' + BBOX,
                origin=dict(lat=LAT, lon=LON), units='metres', axes=['east', 'south'],
                site=outline(458857428), main=shell, courts=rings('inner'),
                annexes=[outline(i) for i in (1087729695, 1087729696, 612797634, 612797636)],
                streets=[line(1255213549,717247680,717247679),line(717247681,609094682)[:11]],
                gates=sorted(set(gates)), closed=sorted(set(closed)), paths=paths, points=junctions,
                relation={'14479604': int(building.get('version'))}, wayVersions=used)


if __name__ == '__main__':
    data = extract(sys.argv[1])
    target = Path(__file__).resolve().parents[1] / 'static' / 'campus-osm.json'
    target.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf8')
