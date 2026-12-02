Feature: Linking of places
    Tests for correctly determining linked places

    Scenario: Only address-describing places can be linked
        Given the grid
         | 1 |  |   |  | 2 |
         |   |  | 9 |  |   |
         | 4 |  |   |  | 3 |
        And the places
         | osm  | class   | type   | name  | geometry |
         | R13  | landuse | forest | Garbo | (1,2,3,4,1) |
         | N256 | natural | peak   | Garbo | 9 |
        When importing
        Then placex contains
         | object  | linked_place_id |
         | R13     | - |
         | N256    | - |

    # github #573
    Scenario: Boundaries should only be linked to places
        Given the 0.05 grid
         | 1 |   | 2 |
         |   | 9 |   |
         | 4 |   | 3 |
        Given the named places
         | osm | class    | type           | admin | geometry    |
         | R1  | boundary | administrative | 8     | (1,2,3,4,1) |
         | R2  | boundary | administrative | 8     | (1,2,3,4,1) |
        And the named places
         | osm | class    | type           |
         | N9  | natural  | island         |
         | N9  | place    | city           |
         | N10 | amenity  | city_hall      |
        And the relations
         | id | members  |
         | 1  | N9:label |
         | 2  | N10:label |
        When importing
        Then placex contains
         | object     | linked_place_id |
         | N9:natural | -               |
         | N9:place   | R1              |
         | N10        | -               |

    Scenario: Nodes with 'role' label are always linked
        Given the 0.05 grid
         | 1 |   | 2 |
         |   | 9 |   |
         | 4 |   | 3 |
        Given the places
         | osm  | class    | type           | admin | name  | geometry    |
         | R13  | boundary | administrative | 6     | Garbo | (1,2,3,4,1) |
         | N2   | place    | hamlet         | 15    | Vario | 9           |
        And the relations
         | id | members       | tags+type |
         | 13 | N2:label      | boundary |
        When importing
        Then placex contains
         | object  | linked_place_id |
         | N2      | R13 |
        And placex contains
         | object | centroid!wkt | name+name | extratags+linked_place |
         | R13    | 9            | Garbo     | hamlet |

    Scenario: Nodes are not linked when they are labels in two relations
        Given the 0.05 grid
         | 1 |   | 2 |
         |   | 9 |   |
         | 4 |   | 3 |
        Given the places
         | osm  | class    | type           | admin | name  | geometry    |
         | R13  | boundary | administrative | 6     | Garbo | (1,2,3,4,1) |
         | R14  | boundary | administrative | 6     | Garbo | (1,2,3,4,1) |
         | N2   | place    | hamlet         | 15    | Vario | 9           |
        And the relations
         | id | members       | tags+type |
         | 13 | N2:label      | boundary |
         | 14 | N2:label      | boundary |
        When importing
        Then placex contains
         | object  | linked_place_id |
         | N2      | - |

    Scenario: Boundaries with place tags are linked against places with same type
        Given the 0.01 grid
         | 1 |   | 2 |
         |   | 9 |   |
         | 4 |   | 3 |
        Given the places
         | osm  | class    | type           | admin | name   | extra+place | geometry    |
         | R13  | boundary | administrative | 4     | Berlin | city        | (1,2,3,4,1) |
        And the places
         | osm  | class    | type           | name   | geometry |
         | N2   | place    | city           | Berlin | 9 |
        When importing
        Then placex contains
         | object  | linked_place_id |
         | N2      | R13             |
        And placex contains
         | object | rank_address |
         | R13    | 16 |
        When geocoding ""
         | city |
         | Berlin |
        Then result 0 contains
          | object |
          | R13 |
        When geocoding ""
         | state |
         | Berlin |
        Then result 0 contains
          | object |
          | R13 |


    Scenario: Boundaries without place tags only link against same admin level
        Given the 0.05 grid
         | 1 |   | 2 |
         |   | 9 |   |
         | 4 |   | 3 |
        Given the places
         | osm  | class    | type           | admin | name   | geometry |
         | R13  | boundary | administrative | 4     | Berlin | (1,2,3,4,1) |
        And the places
         | osm  | class    | type           | name   | geometry |
         | N2   | place    | city           | Berlin | 9 |
        When importing
        Then placex contains
         | object  | linked_place_id |
         | N2      | -               |
        And placex contains
         | object | rank_address |
         | R13    | 8 |
        When geocoding ""
         | state |
         | Berlin |
        Then result 0 contains
          | object |
          | R13 |
        When geocoding ""
         | city |
         | Berlin |
        Then result 0 contains
          | object |
          | N2  |

    # github #1352
    Scenario: Do not use linked centroid when it is outside the area
        Given the 0.05 grid
         | 1 |   | 2 |   |
         |   |   |   | 9 |
         | 4 |   | 3 |   |
        Given the named places
         | osm  | class    | type           | admin | geometry |
         | R13  | boundary | administrative | 4     | (1,2,3,4,1) |
        And the named places
         | osm  | class    | type           | geometry |
         | N2   | place    | city           | 9 |
        And the relations
         | id | members       | tags+type |
         | 13 | N2:label      | boundary |
        When importing
        Then placex contains
         | object | linked_place_id |
         | N2     | R13             |
        And placex contains
         | object | centroid!in_box |
         | R13    | 0,0,0.1,0.1      |

    Scenario: Place nodes can only be linked once
        Given the 0.02 grid
         | 1 |   | 2 |   | 5 |
         |   | 9 |   |   |   |
         | 4 |   | 3 |   | 6 |
        Given the named places
         | osm  | class    | type | extra+wikidata | geometry |
         | N2   | place    | city | Q1234          | 9        |
        And the named places
         | osm  | class    | type           | extra+wikidata | admin | geometry        |
         | R1   | boundary | administrative | Q1234          | 8     | (1,2,5,6,3,4,1) |
         | R2   | boundary | administrative | Q1234          | 9     | (1,2,3,4,1)     |
        When importing
        Then placex contains
         | object | linked_place_id |
         | N2     | R1              |
        And placex contains
         | object | extratags!dict                |
         | R1     | 'linked_place' : 'city', 'wikidata': 'Q1234'  |
         | R2     | 'wikidata': 'Q1234'                     |


    Scenario: Boundaries without names inherit names from linked places
        Given the 0.05 grid
         | 1 |   | 2 |
         |   | 9 |   |
         | 4 |   | 3 |
        Given the places
         | osm | class    | type           | extra+wikidata | admin | geometry    |
         | R1  | boundary | administrative | 34             | 8     | (1,2,3,4,1) |
        And the places
         | osm | class    | type           | name+name  |
         | N9  | place    | city           | LabelPlace |
        And the relations
         | id | members  |
         | 1  | N9:label |
        When importing
        Then placex contains
         | object     | name+_place_name  |
         | R1         | LabelPlace |


    Scenario: Boundaries and places do not link by name when wikidata mismatches
        Given the 0.05 grid
         | 1 |   | 2 |
         |   | 9 |   |
         | 4 |   | 3 |
        Given the places
         | osm | class    | type           | extra+wikidata | name | admin | geometry    |
         | R1  | boundary | administrative | Q34            | Foo  | 8     | (1,2,3,4,1) |
        And the places
         | osm | class    | type           | extra+wikidata | name |
         | N9  | place    | city           | Q35            | Foo  |
        When importing
        Then placex contains
         | object     | linked_place_id |
         | N9         | - |


    Scenario: Boundaries and places link by name when wikidata matches
        Given the 0.05 grid
         | 1 |   | 2 |
         |   | 9 |   |
         | 4 |   | 3 |
        Given the places
         | osm | class    | type           | extra+wikidata | name | admin | geometry    |
         | R1  | boundary | administrative | Q34            | Foo  | 8     | (1,2,3,4,1) |
        And the places
         | osm | class    | type           | extra+wikidata | name |
         | N9  | place    | city           | Q34            | Foo  |
        When importing
        Then placex contains
         | object     | linked_place_id |
         | N9         | R1 |


    @skip
    Scenario: Linked places expand default language names
        Given the grid
            | 1 |   | 2 |
            |   | 9 |   |
            | 4 |   | 3 |
        Given the places
            | osm | class    | type           | name+name                | geometry    |
            | N9  | place    | city           | Popayán                  | 9           |
        Given the places
            | osm | class    | type           | name+name                | geometry    | admin |
            | R1  | boundary | administrative | Perímetro Urbano Popayán | (1,2,3,4,1) | 8     |
        And the relations
            | id | members  |
            | 1  | N9:label |
        When importing
        Then placex contains
            | object      | linked_place_id |
            | N9:place    | R1              |
            | R1:boundary | -               |
        Then placex contains
            | object | name+_place_name | name+_place_name:es |
            | R1     | Popayán          | Popayán             |


    Scenario: Linked boundary inherits the place category of the linkee
        Given the 0.1 grid
         | 10 |   | 11 |
         |    | 1 |    |
         | 13 |   | 12 |
        Given the places
         | osm | class | type | name |
         | N1  | place | city | foo  |
        And the places
         | osm | class    | type           | name | admin | geometry         |
         | R1  | boundary | administrative | foo  | 8     | (10,11,12,13,10) |
        When importing
        Then placex contains
         | object | linked_place_id |
         | N1     | R1              |
        And placex contains
         | object | categories                                   |
         | R1     | osm.boundary.administrative, osm.place.city |
