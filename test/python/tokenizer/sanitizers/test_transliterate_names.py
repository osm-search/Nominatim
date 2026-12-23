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


def test_invalid_method(mk_sanitizer):
    with pytest.raises(UsageError, match='Invalid value for parameter method'):
        mk_sanitizer(method='this is not a method')


def test_method_icu(run_names):
    assert run_names({'name': '広島'}, method='icu') == \
        {('name', None, '広島'), ('name', 'Latn', 'guǎng dǎo')}


def test_method_pykakasi(run_names):
    pytest.importorskip('pykakasi')

    assert run_names({'name': '広島平和記念資料館'}, method='pykakasi') == \
        {('name', None, '広島平和記念資料館'),
         ('name', 'Latn', 'hiroshima heiwa kinen shiryoukan')}


def test_default_settings(run_names):
    assert run_names({'name': '広島平和記念資料館'}) == \
        {('name', None, '広島平和記念資料館'),
         ('name', 'Latn', 'guǎng dǎo píng hé jì niàn zī liào guǎn')}


def test_latin_name_present(run_names):
    names = {'name': '広島平和記念資料館', 'name:en': 'Hiroshima Peace Memorial Museum'}
    assert run_names(names) == \
        {('name', None, '広島平和記念資料館'),
         ('name', 'en', 'Hiroshima Peace Memorial Museum')}


def test_latin_name_of_other_kind(run_names):
    names = {'name': '広島', 'ref': 'R54'}
    assert run_names(names) == \
        {('name', None, '広島'), ('ref', None, 'R54'), ('name', 'Latn', 'guǎng dǎo')}


def test_name_with_suffix_not_transliterated(run_names):
    assert run_names({'name:ja': '広島'}) == {('name', 'ja', '広島')}


def test_filter_suffix(run_names):
    names = {'name': '広島', 'name:en': 'Hiroshima'}
    assert run_names(names, filter_suffix='ja-Latn') == \
        {('name', None, '広島'), ('name', 'en', 'Hiroshima'), ('name', 'Latn', 'guǎng dǎo')}
    assert run_names(names, filter_suffix='en') == \
        {('name', None, '広島'), ('name', 'en', 'Hiroshima')}


def test_non_han_script(run_names):
    assert run_names({'name': '서울특별시청'}, country='kr') == {('name', None, '서울특별시청')}


def test_han_followed_by_other_script(run_names):
    assert run_names({'name': '東京タワー'}) == \
        {('name', None, '東京タワー'), ('name', 'Latn', 'dōng jīng タワー')}


def test_multiple_kinds(run_names):
    names = {'name': '広島', 'name:ja': '広島', 'alt_name': '広島市'}
    assert run_names(names) == \
        {('name', None, '広島'), ('name', 'ja', '広島'), ('alt_name', None, '広島市'),
         ('name', 'Latn', 'guǎng dǎo'), ('alt_name', 'Latn', 'guǎng dǎo shì')}


def test_filter_kind(run_names):
    names = {'name': '広島', 'alt_name': '広島市'}
    assert run_names(names, filter_kind='name') == \
        {('name', None, '広島'), ('alt_name', None, '広島市'), ('name', 'Latn', 'guǎng dǎo')}


def test_filter_country(run_names):
    assert run_names({'name': '広島'}, country='jp', filter_country='cn') == \
        {('name', None, '広島')}


def test_custom_rules(run_names):
    assert run_names({'name': '広島'}, transliteration=':: Latin (); :: Ascii ();') == \
        {('name', None, '広島'), ('name', 'Latn', 'guang dao')}


def test_custom_suffix(run_names):
    assert run_names({'name': '広島'}, suffix='pinyin') == \
        {('name', None, '広島'), ('name', 'pinyin', 'guǎng dǎo')}


def test_address_not_affected_by_default(mk_sanitizer):
    san = mk_sanitizer()
    place = PlaceInfo({'name': {'name': 'Foo'}, 'address': {'city': '広島市'},
                       'country_code': 'jp', 'rank_address': 30})
    san.process_names(place)

    assert {(p.kind, p.name) for p in place.searchable_address} == {('city', '広島市')}
