# SPDX-License-Identifier: GPL-3.0-or-later
#
# This file is part of Nominatim. (https://nominatim.org)
#
# Copyright (C) 2026 by the Nominatim developer community.
# For a full list of authors see the git log.
"""
This sanitizer adds a Latin transliteration as an additional name.
The transliteration rules define which scripts are transliterated.
By default, only Han script (Chinese characters) is transliterated.

Only names without a suffix are transliterated. A name is left untouched
when the place already has a name of the same kind in Latin script.

Arguments:
    type: Define which type of names should be considered:
          proper names of the object ('name') or names defining the address
          ('address'). (default: 'name')

    filter-kind: Define which 'kind' of names are affected.
                 Takes a string or list of strings where each
                 string is a regular expression. A name is considered
                 to be a candidate if its 'kind' property
                 fully matches any of the given regular expressions.
                 (default: no filter)

    filter-suffix: Define which names prevent a transliteration.
                   A name is not transliterated when the place has
                   another name of the same kind that is written in
                   Latin script. With this parameter only names with
                   certain 'suffix' properties are taken into account.
                   Takes a string or list of strings where each
                   string is a regular expression that must fully match
                   the 'suffix' property.
                   (default: no filter)

    filter-country: Restrict sanitizer to given countries. Takes a string or
                    list of strings where each string is a two-letter
                    lower-case country code.
                    (default: no filter)

    filter-rank: Define the address rank of places whose names should be
                 considered. Takes a string or list of strings
                 where each string is a number or range of number or the
                 form <from>-<to>.
                 See https://nominatim.org/release-docs/latest/customize/Ranking/#address-rank
                 to learn more about address rank.
                 (default: no filter)

    method: Defines how the transliteration is created. May be one of:
            _icu_ uses ICU transliteration rules.
            _pykakasi_ creates a Hepburn romanization for Japanese names.
            It requires the pykakasi library to be installed.
            (default: icu)

    transliteration: ICU transliteration rules used to create the Latin
                     name. Only used with method _icu_.
                     (default: "[:Han:] { } [:alnum:] > ' '; :: [:Han:] Latin ();")

    suffix: Suffix to set on the newly created name. (default: 'Latn')
"""
from typing import Callable

from icu import Transliterator, UnicodeSet, ICUError

from ...errors import UsageError
from ...data.place_name import PlaceName, PlaceNames
from .base import ProcessInfo, SanitizerFunc
from .config import SanitizerConfig
from ._derived_name_sanitizer import _make_rank_set

DEFAULT_TRANSLITERATION = "[:Han:] { } [:alnum:] > ' '; :: [:Han:] Latin ();"

LATIN_CHARACTERS = UnicodeSet('[:Latin:]')


class Method:
    ICU = 1
    """ Use ICU transliteration rules.
    """
    PYKAKASI = 2
    """ Use pykakasi to create a Hepburn romanization.
    """


class _TransliterateNames:

    def __init__(self, config: SanitizerConfig) -> None:
        self.type = config.get('type', 'name')
        self.filter_kind = config.get_filter('filter-kind')
        self.filter_suffix = config.get_filter('filter-suffix')
        self.country_codes = config.get_string_list('filter-country') \
            if 'filter-country' in config else None
        self.allowed_ranks = _make_rank_set(config.get_string_list('filter-rank', ["0-30"]))
        self.method = config.get_choice('method', Method, Method.ICU)
        if self.method == Method.PYKAKASI:
            self.transliterate = self._make_pykakasi_transliterator()
        else:
            self.transliterate = self._make_icu_transliterator(
                config.get('transliteration', DEFAULT_TRANSLITERATION))
        self.suffix = config.get('suffix', 'Latn')

    def _is_candidate_place(self, obj: ProcessInfo, names: PlaceNames) -> bool:
        return bool(names) \
            and obj.place.rank_address in self.allowed_ranks \
            and (self.country_codes is None
                 or obj.place.country_code in self.country_codes)

    def _is_candidate_name(self, name: PlaceName, latin_kinds: set[str]) -> bool:
        return not name.suffix \
            and self.filter_kind(name.kind) \
            and name.kind not in latin_kinds \
            and not LATIN_CHARACTERS.containsSome(name.name)

    @staticmethod
    def _make_icu_transliterator(rules: str) -> Callable[[str], str]:
        try:
            trans = Transliterator.createFromRules('sanitizer_transliteration', rules)
        except ICUError as exc:
            raise UsageError(f"Invalid transliteration rules: {exc}") from exc

        return lambda name: str(trans.transliterate(name))

    @staticmethod
    def _make_pykakasi_transliterator() -> Callable[[str], str]:
        try:
            import pykakasi
        except ModuleNotFoundError as exc:
            raise UsageError("Method 'pykakasi' needs the pykakasi library.") from exc

        kakasi = pykakasi.kakasi()

        def _transliterate(name: str) -> str:
            words = (item['hepburn'].strip() for item in kakasi.convert(name))
            return ' '.join(w for w in words if w)

        return _transliterate

    def __call__(self, obj: ProcessInfo) -> None:
        names = obj.names if self.type == 'name' else obj.address
        if not self._is_candidate_place(obj, names):
            return

        latin_kinds = {
            n.kind for n in names
            if self.filter_suffix(n.suffix or '') and LATIN_CHARACTERS.containsSome(n.name)
        }

        new_names: PlaceNames = []
        for name in names:
            if self._is_candidate_name(name, latin_kinds):
                trans = self.transliterate(name.name).strip()
                if trans and trans != name.name:
                    new_names.append(name.clone(name=trans, suffix=self.suffix))
            new_names.append(name)

        if self.type == 'name':
            obj.names = new_names
        else:
            obj.address = new_names


def create(config: SanitizerConfig) -> SanitizerFunc:
    """ Create a function that adds transliterated names.
    """
    return _TransliterateNames(config)
