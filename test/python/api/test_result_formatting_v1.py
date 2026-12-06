# SPDX-License-Identifier: GPL-3.0-or-later
#
# This file is part of Nominatim. (https://nominatim.org)
#
# Copyright (C) 2026 by the Nominatim developer community.
# For a full list of authors see the git log.
"""
Tests for formatting results for the V1 API.

These test only ensure that the Python code is correct.
For functional tests see BDD test suite.
"""
import datetime as dt
import json
import xml.etree.ElementTree as ET

import pytest

from nominatim_api.v1.format import dispatch as v1_format
from nominatim_api.server import content_types as ct
import nominatim_api as napi

STATUS_FORMATS = {'text', 'json'}

# StatusResult


def test_status_format_list():
    assert set(v1_format.list_formats(napi.StatusResult)) == STATUS_FORMATS


@pytest.mark.parametrize('fmt', sorted(STATUS_FORMATS))
def test_status_supported(fmt):
    assert v1_format.supports_format(napi.StatusResult, fmt)


def test_status_unsupported():
    assert not v1_format.supports_format(napi.StatusResult, 'gagaga')


def test_status_format_text():
    assert v1_format.format_result(napi.StatusResult(0, 'message here'), 'text', {}) \
        == 'OK'


def test_status_format_error_text():
    assert v1_format.format_result(napi.StatusResult(500, 'message here'), 'text', {}) \
        == 'ERROR: message here'


def test_status_format_json_minimal():
    status = napi.StatusResult(700, 'Bad format.')

    result = v1_format.format_result(status, 'json', {})

    assert json.loads(result) == {'status': 700,
                                  'message': 'Bad format.',
                                  'software_version': napi.__version__}


def test_status_format_json_full():
    status = napi.StatusResult(0, 'OK')
    status.data_updated = dt.datetime(2010, 2, 7, 20, 20, 3, 0, tzinfo=dt.timezone.utc)
    status.database_version = '5.6'

    result = v1_format.format_result(status, 'json', {})

    assert json.loads(result) == {'status': 0,
                                  'message': 'OK',
                                  'data_updated': '2010-02-07T20:20:03+00:00',
                                  'software_version': napi.__version__,
                                  'database_version': '5.6'}


# Error messages

# Messages may repeat values from the request, so they contain arbitrary text.
ERROR_MESSAGES = ['Too many object IDs.',
                  'Invalid postcode ID: Z","amenity":"cafe","x":"',
                  "Invalid category 'x\\y'.",
                  'Invalid exclude ID: </message><amenity>cafe</amenity><message>',
                  'a & b <c>',
                  'line\nbreak\tand tab']


@pytest.mark.parametrize('msg', ERROR_MESSAGES + ['a\x00b\x1fc'])
def test_error_format_json(msg):
    result = v1_format.format_error(ct.CONTENT_JSON, msg, 400)

    assert json.loads(result) == {'error': {'code': 400, 'message': msg}}


@pytest.mark.parametrize('msg', ERROR_MESSAGES)
def test_error_format_xml(msg):
    result = v1_format.format_error(ct.CONTENT_XML, msg, 400)

    root = ET.fromstring(result)
    assert root.tag == 'error'
    assert [child.tag for child in root] == ['code', 'message']
    assert root.find('code').text == '400'
    assert root.find('message').text == msg


def test_error_format_text():
    assert v1_format.format_error(ct.CONTENT_TEXT, 'a "message"', 404) \
        == 'ERROR 404: a "message"'


# DetailedResult

def test_search_details_minimal():
    search = napi.DetailedResult(napi.SourceTable.PLACEX,
                                 ('place', 'thing'),
                                 napi.Point(1.0, 2.0))

    result = v1_format.format_result(search, 'json', {})

    assert json.loads(result) == \
           {'category': 'place',
            'type': 'thing',
            'admin_level': 15,
            'names': {},
            'localname': '',
            'calculated_importance': pytest.approx(0.00001),
            'rank_address': 30,
            'rank_search': 30,
            'isarea': False,
            'addresstags': {},
            'extratags': {},
            'centroid': {'type': 'Point', 'coordinates': [1.0, 2.0]},
            'geometry': {'type': 'Point', 'coordinates': [1.0, 2.0]},
            }


def test_search_details_full():
    import_date = dt.datetime(2010, 2, 7, 20, 20, 3, 0, tzinfo=dt.timezone.utc)
    search = napi.DetailedResult(
                  source_table=napi.SourceTable.PLACEX,
                  category=('amenity', 'bank'),
                  centroid=napi.Point(56.947, -87.44),
                  place_id=37563,
                  parent_place_id=114,
                  linked_place_id=55693,
                  osm_object=('W', 442100),
                  admin_level=14,
                  names={'name': 'Bank', 'name:fr': 'Banque'},
                  address={'city': 'Niento', 'housenumber': '  3'},
                  extratags={'atm': 'yes'},
                  housenumber='3',
                  postcode='556 X23',
                  wikipedia='en:Bank',
                  rank_address=29,
                  rank_search=28,
                  importance=0.0443,
                  country_code='ll',
                  indexed_date=import_date
                  )
    napi.Locales().localize_results([search])

    result = v1_format.format_result(search, 'json', {})

    assert json.loads(result) == \
           {'place_id': 37563,
            'parent_place_id': 114,
            'osm_type': 'W',
            'osm_id': 442100,
            'category': 'amenity',
            'type': 'bank',
            'admin_level': 14,
            'localname': 'Bank',
            'names': {'name': 'Bank', 'name:fr': 'Banque'},
            'addresstags': {'city': 'Niento', 'housenumber': '  3'},
            'housenumber': '3',
            'calculated_postcode': '556 X23',
            'country_code': 'll',
            'indexed_date': '2010-02-07T20:20:03+00:00',
            'importance': pytest.approx(0.0443),
            'calculated_importance': pytest.approx(0.0443),
            'extratags': {'atm': 'yes'},
            'calculated_wikipedia': 'en:Bank',
            'rank_address': 29,
            'rank_search': 28,
            'isarea': False,
            'centroid': {'type': 'Point', 'coordinates': [56.947, -87.44]},
            'geometry': {'type': 'Point', 'coordinates': [56.947, -87.44]},
            }


@pytest.mark.parametrize('gtype,isarea', [('ST_Point', False),
                                          ('ST_LineString', False),
                                          ('ST_Polygon', True),
                                          ('ST_MultiPolygon', True)])
def test_search_details_no_geometry(gtype, isarea):
    search = napi.DetailedResult(napi.SourceTable.PLACEX,
                                 ('place', 'thing'),
                                 napi.Point(1.0, 2.0),
                                 geometry={'type': gtype})

    result = v1_format.format_result(search, 'json', {})
    js = json.loads(result)

    assert js['geometry'] == {'type': 'Point', 'coordinates': [1.0, 2.0]}
    assert js['isarea'] == isarea


def test_search_details_with_geometry():
    search = napi.DetailedResult(
        napi.SourceTable.PLACEX,
        ('place', 'thing'),
        napi.Point(1.0, 2.0),
        geometry={'geojson': '{"type":"Point","coordinates":[56.947,-87.44]}'})

    result = v1_format.format_result(search, 'json', {})
    js = json.loads(result)

    assert js['geometry'] == {'type': 'Point', 'coordinates': [56.947, -87.44]}
    assert js['isarea'] is False


def test_search_details_with_icon_available():
    search = napi.DetailedResult(napi.SourceTable.PLACEX,
                                 ('amenity', 'restaurant'),
                                 napi.Point(1.0, 2.0))

    result = v1_format.format_result(search, 'json', {'icon_base_url': 'foo'})
    js = json.loads(result)

    assert js['icon'] == 'foo/food_restaurant.p.20.png'


def test_search_details_with_icon_not_available():
    search = napi.DetailedResult(napi.SourceTable.PLACEX,
                                 ('amenity', 'tree'),
                                 napi.Point(1.0, 2.0))

    result = v1_format.format_result(search, 'json', {'icon_base_url': 'foo'})
    js = json.loads(result)

    assert 'icon' not in js


def test_search_details_with_address_minimal():
    search = napi.DetailedResult(napi.SourceTable.PLACEX,
                                 ('place', 'thing'),
                                 napi.Point(1.0, 2.0),
                                 address_rows=[
                                   napi.AddressLine(place_id=None,
                                                    osm_object=None,
                                                    category=('bnd', 'note'),
                                                    names={},
                                                    extratags=None,
                                                    admin_level=None,
                                                    fromarea=False,
                                                    isaddress=False,
                                                    rank_address=10,
                                                    distance=0.0)
                                 ])

    result = v1_format.format_result(search, 'json', {})
    js = json.loads(result)

    assert js['address'] == [{'localname': '',
                              'class': 'bnd',
                              'type': 'note',
                              'rank_address': 10,
                              'distance': 0.0,
                              'isaddress': False}]


@pytest.mark.parametrize('field,outfield', [('address_rows', 'address'),
                                            ('linked_rows', 'linked_places'),
                                            ('parented_rows', 'hierarchy')
                                            ])
def test_search_details_with_further_infos(field, outfield):
    search = napi.DetailedResult(napi.SourceTable.PLACEX,
                                 ('place', 'thing'),
                                 napi.Point(1.0, 2.0))

    setattr(search, field, [napi.AddressLine(place_id=3498,
                                             osm_object=('R', 442),
                                             category=('bnd', 'note'),
                                             names={'name': 'Trespass'},
                                             extratags={'access': 'no',
                                                        'place_type': 'spec'},
                                             admin_level=4,
                                             fromarea=True,
                                             isaddress=True,
                                             rank_address=10,
                                             distance=0.034)
                            ])

    result = v1_format.format_result(search, 'json', {})
    js = json.loads(result)

    assert js[outfield] == [{'localname': 'Trespass',
                             'place_id': 3498,
                             'osm_id': 442,
                             'osm_type': 'R',
                             'place_type': 'spec',
                             'class': 'bnd',
                             'type': 'note',
                             'admin_level': 4,
                             'rank_address': 10,
                             'distance': 0.034,
                             'isaddress': True}]


def test_search_details_grouped_hierarchy():
    search = napi.DetailedResult(napi.SourceTable.PLACEX,
                                 ('place', 'thing'),
                                 napi.Point(1.0, 2.0),
                                 parented_rows=[napi.AddressLine(
                                    place_id=3498,
                                    osm_object=('R', 442),
                                    category=('bnd', 'note'),
                                    names={'name': 'Trespass'},
                                    extratags={'access': 'no',
                                               'place_type': 'spec'},
                                    admin_level=4,
                                    fromarea=True,
                                    isaddress=True,
                                    rank_address=10,
                                    distance=0.034)])

    result = v1_format.format_result(search, 'json', {'group_hierarchy': True})
    js = json.loads(result)

    assert js['hierarchy'] == {'note': [{'localname': 'Trespass',
                                         'place_id': 3498,
                                         'osm_id': 442,
                                         'osm_type': 'R',
                                         'place_type': 'spec',
                                         'class': 'bnd',
                                         'type': 'note',
                                         'admin_level': 4,
                                         'rank_address': 10,
                                         'distance': 0.034,
                                         'isaddress': True}]}


def test_search_details_keywords_name():
    search = napi.DetailedResult(napi.SourceTable.PLACEX,
                                 ('place', 'thing'),
                                 napi.Point(1.0, 2.0),
                                 name_keywords=[
                                     napi.WordInfo(23, 'foo', 'mefoo'),
                                     napi.WordInfo(24, 'foo', 'bafoo')])

    result = v1_format.format_result(search, 'json', {'keywords': True})
    js = json.loads(result)

    assert js['keywords'] == {'name': [{'id': 23, 'token': 'foo'},
                                       {'id': 24, 'token': 'foo'}],
                              'address': []}


def test_search_details_keywords_address():
    search = napi.DetailedResult(napi.SourceTable.PLACEX,
                                 ('place', 'thing'),
                                 napi.Point(1.0, 2.0),
                                 address_keywords=[
                                     napi.WordInfo(23, 'foo', 'mefoo'),
                                     napi.WordInfo(24, 'foo', 'bafoo')])

    result = v1_format.format_result(search, 'json', {'keywords': True})
    js = json.loads(result)

    assert js['keywords'] == {'address': [{'id': 23, 'token': 'foo'},
                                          {'id': 24, 'token': 'foo'}],
                              'name': []}


# admin_level injection into extratags

SEARCH_FORMATS = ['json', 'jsonv2', 'geojson', 'geocodejson', 'xml']


@pytest.mark.parametrize('fmt', SEARCH_FORMATS)
def test_search_extratags_boundary_administrative_injects_admin_level(fmt):
    search = napi.SearchResult(napi.SourceTable.PLACEX,
                               ('boundary', 'administrative'),
                               napi.Point(1.0, 2.0),
                               admin_level=6,
                               extratags={'place': 'city'})

    raw = v1_format.format_result(napi.SearchResults([search]), fmt,
                                  {'extratags': True})

    if fmt == 'xml':
        root = ET.fromstring(raw)
        tags = {tag.attrib['key']: tag.attrib['value']
                for tag in root.find('.//extratags').findall('tag')}
        assert tags['admin_level'] == '6'
        assert tags['place'] == 'city'
    else:
        result = json.loads(raw)
        if fmt == 'geocodejson':
            extra = result['features'][0]['properties']['geocoding']['extra']
        elif fmt == 'geojson':
            extra = result['features'][0]['properties']['extratags']
        else:
            extra = result[0]['extratags']

        assert extra['admin_level'] == '6'
        assert extra['place'] == 'city'


@pytest.mark.parametrize('fmt', SEARCH_FORMATS)
def test_search_extratags_non_boundary_no_admin_level_injection(fmt):
    search = napi.SearchResult(napi.SourceTable.PLACEX,
                               ('place', 'city'),
                               napi.Point(1.0, 2.0),
                               admin_level=8,
                               extratags={'place': 'city'})

    raw = v1_format.format_result(napi.SearchResults([search]), fmt,
                                  {'extratags': True})

    if fmt == 'xml':
        root = ET.fromstring(raw)
        tags = {tag.attrib['key']: tag.attrib['value']
                for tag in root.find('.//extratags').findall('tag')}
        assert 'admin_level' not in tags
        assert tags['place'] == 'city'
    else:
        result = json.loads(raw)
        if fmt == 'geocodejson':
            extra = result['features'][0]['properties']['geocoding']['extra']
        elif fmt == 'geojson':
            extra = result['features'][0]['properties']['extratags']
        else:
            extra = result[0]['extratags']

        assert 'admin_level' not in extra
        assert extra['place'] == 'city'


@pytest.mark.parametrize('fmt', SEARCH_FORMATS)
def test_search_extratags_boundary_admin_level_15_no_injection(fmt):
    search = napi.SearchResult(napi.SourceTable.PLACEX,
                               ('boundary', 'administrative'),
                               napi.Point(1.0, 2.0),
                               admin_level=15,
                               extratags={'place': 'city'})

    raw = v1_format.format_result(napi.SearchResults([search]), fmt,
                                  {'extratags': True})

    if fmt == 'xml':
        root = ET.fromstring(raw)
        tags = {tag.attrib['key']: tag.attrib['value']
                for tag in root.find('.//extratags').findall('tag')}
        assert 'admin_level' not in tags
        assert tags['place'] == 'city'
    else:
        result = json.loads(raw)
        if fmt == 'geocodejson':
            extra = result['features'][0]['properties']['geocoding']['extra']
        elif fmt == 'geojson':
            extra = result['features'][0]['properties']['extratags']
        else:
            extra = result[0]['extratags']

        assert 'admin_level' not in extra
        assert extra['place'] == 'city'
