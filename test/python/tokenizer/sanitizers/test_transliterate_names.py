# SPDX-License-Identifier: GPL-3.0-or-later
#
# This file is part of Nominatim. (https://nominatim.org)
#
# Copyright (C) 2026 by the Nominatim developer community.
# For a full list of authors see the git log.
"""
Tests for the sanitizer that adds Latin transliterations to Han-script names.
"""
import pytest

from nominatim_db.errors import UsageError
from nominatim_db.data.place_info import PlaceInfo
from nominatim_db.tokenizer.place_sanitizer import PlaceSanitizer


@pytest.fixture
def mk_sanitizer(def_config):
    def _f(**kwargs):
        args = {k.replace('_', '-'): v for k, v in kwargs.items()}
        return PlaceSanitizer([args | {'step': 'transliterate-names'}], def_config)

    return _f


@pytest.fixture
def run_names(mk_sanitizer):
    def _impl(names, country='jp', **kwargs):
        san = mk_sanitizer(**kwargs)
        place = PlaceInfo({'name': names, 'country_code': country, 'rank_address': 30})
        san.process_names(place)

        return {(p.kind, p.suffix, p.name) for p in place.searchable_names}
    return _impl


def test_invalid_rules(mk_sanitizer):
    with pytest.raises(UsageError, match='Invalid transliteration rules'):
        mk_sanitizer(transliteration='this is not a rule')


def test_default_settings(run_names):
    assert run_names({'name': '広島平和記念資料館'}) == \
        {('name', None, '広島平和記念資料館'),
         ('name', 'Latn', 'guang dao ping he ji nian zi liao guan')}


def test_latin_name_present(run_names):
    names = {'name': '広島平和記念資料館', 'name:en': 'Hiroshima Peace Memorial Museum'}
    assert run_names(names) == \
        {('name', None, '広島平和記念資料館'),
         ('name', 'en', 'Hiroshima Peace Memorial Museum')}


def test_non_han_script(run_names):
    assert run_names({'name': '서울특별시청'}, country='kr') == {('name', None, '서울특별시청')}


def test_duplicate_transliteration(run_names):
    names = {'name': '広島', 'name:ja': '広島', 'alt_name': '広島市'}
    assert run_names(names) == \
        {('name', None, '広島'), ('name', 'ja', '広島'), ('alt_name', None, '広島市'),
         ('name', 'Latn', 'guang dao'), ('alt_name', 'Latn', 'guang dao shi')}


def test_filter_kind(run_names):
    names = {'name': '広島', 'alt_name': '広島市'}
    assert run_names(names, filter_kind='name') == \
        {('name', None, '広島'), ('alt_name', None, '広島市'), ('name', 'Latn', 'guang dao')}


def test_filter_country(run_names):
    assert run_names({'name': '広島'}, country='jp', filter_country='cn') == \
        {('name', None, '広島')}


def test_custom_rules(run_names):
    assert run_names({'name': '広島'}, transliteration=':: Latin ();') == \
        {('name', None, '広島'), ('name', 'Latn', 'guǎng dǎo')}


def test_custom_suffix(run_names):
    assert run_names({'name': '広島'}, suffix='pinyin') == \
        {('name', None, '広島'), ('name', 'pinyin', 'guang dao')}


def test_address_not_affected_by_default(mk_sanitizer):
    san = mk_sanitizer()
    place = PlaceInfo({'name': {'name': 'Foo'}, 'address': {'city': '広島市'},
                       'country_code': 'jp', 'rank_address': 30})
    san.process_names(place)

    assert {(p.kind, p.name) for p in place.searchable_address} == {('city', '広島市')}
