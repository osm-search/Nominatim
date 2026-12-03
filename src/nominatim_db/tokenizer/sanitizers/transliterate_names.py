# SPDX-License-Identifier: GPL-3.0-or-later
#
# This file is part of Nominatim. (https://nominatim.org)
#
# Copyright (C) 2026 by the Nominatim developer community.
# For a full list of authors see the git log.
"""
This sanitizer adds a Latin transliteration as an additional name to
places that only have names in Han script (Chinese characters). Places
that already have a name in Latin script are left untouched.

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

    filter-suffix: Restrict sanitizer to names with certain 'suffix' properties.
                   Takes a string or list of strings where each
                   string is a regular expression. A tag is considered to be a
                   candidate if its 'suffix' property fully
                   matches any of the given regular expressions.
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

    transliteration: ICU transliteration rules used to create the Latin
                     name. (default: ':: Latin (); :: Ascii ();')

    suffix: Suffix to set on the newly created name. (default: 'Latn')
"""
from typing import Optional

from icu import Transliterator, UnicodeSet, ICUError

from ...errors import UsageError
from ...data.place_name import PlaceName, PlaceNames
from .base import ProcessInfo, SanitizerFunc
from .config import SanitizerConfig
from ._derived_name_sanitizer import DerivedNameSanitizer

DEFAULT_TRANSLITERATION = ':: Latin (); :: Ascii ();'

HAN_CHARACTERS = UnicodeSet('[:Han:]')
LATIN_CHARACTERS = UnicodeSet('[:Latin:]')


class _TransliterateNames(DerivedNameSanitizer):

    def __init__(self, config: SanitizerConfig) -> None:
        super().__init__(config)
        rules = config.get('transliteration', DEFAULT_TRANSLITERATION)
        try:
            self.transliterator = Transliterator.createFromRules('sanitizer_transliteration',
                                                                 rules)
        except ICUError as exc:
            raise UsageError(f"Invalid transliteration rules: {exc}") from exc
        self.suffix = config.get('suffix', 'Latn')
        self.added_names: set[str] = set()

    def __call__(self, obj: ProcessInfo) -> None:
        names = obj.names if self.type == 'name' else obj.address

        if names and not any(LATIN_CHARACTERS.containsSome(n.name) for n in names):
            self.added_names = set()
            super().__call__(obj)

    def compute_derived_names(self, name: PlaceName, obj: ProcessInfo) -> Optional[PlaceNames]:
        if not HAN_CHARACTERS.containsSome(name.name):
            return None

        trans = self.transliterator.transliterate(name.name).strip()
        if not trans or trans == name.name or trans in self.added_names:
            return None

        self.added_names.add(trans)
        return [name.clone(name=trans, suffix=self.suffix)]


def create(config: SanitizerConfig) -> SanitizerFunc:
    """ Create a function that adds transliterated names.
    """
    return _TransliterateNames(config)
