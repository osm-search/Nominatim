Feature: Updating of search terms
    Tests that the search_name table is updated correctly

    #4265
    Scenario: Search name gets deleted when a housenumber with custom address is deleted
        Given the 0.0001 grid
            | 10 |   | 11 |
            |    | 1 |    |
            | 13 |   | 12 |
        Given the places
            | osm | class | type  | housenr | addr+place |
            | N1  | place | house | 3       | Foo        |
        And the places
            | osm | class | type   | name | geometry         |
            | R2  | place | hamlet | City | (10,11,12,13,10) |
        When importing
        Then search_name contains exactly
            | object |
            | N1     |
            | R2     |
        When marking for delete N1
        And updating
        Then search_name contains exactly
            | object |
            | R2     |
