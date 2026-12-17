Feature: Update parenting of objects

    Scenario: POI inside building inherits addr:street change
        Given the grid
         | 10 |  |   |  |   |   |   | 11 |
         |    |  | 5 |  |   | 6 |   |    |
         |    |  |   |  |   |   |   |    |
         |    |  |   |  | 1 |   |   |    |
         | 12 |  | 8 |  |   | 7 |   |    |
        And the named places
         | osm | class   | type  |
         | N1  | amenity | bank  |
        And the places
         | osm | class    | type | street  | housenr | geometry |
         | W1  | building | yes  | nowhere | 3       | (5,6,7,8,5) |
        And the places
         | osm | class    | type        | name | geometry |
         | W2  | highway  | primary     | bar  | 10,11 |
         | W3  | highway  | residential | foo  | 10,12 |
        When importing
        Then placex contains
         | object | parent_place_id | housenumber |
         | W1     | W2              | 3 |
         | N1     | W2              | 3 |

        Given the place updates
         | osm | class    | type | street | addr_place | housenr | geometry    |
         | W1  | building | yes  | foo    | nowhere    | 3       | (5,6,7,8,5) |
        And the place updates
         | osm | class   | type | name |
         | N1  | amenity | bank | well |
        When updating
        Then placex contains
         | object | parent_place_id | housenumber |
         | W1     | W3              | 3 |
         | N1     | W3              | 3 |

    Scenario: Address is updated when POI inside building is moved away
        Given the grid
         | 1 |   | 2 |   |    |
         |   | 9 |   |   |    |
         | 4 |   | 3 |   |    |
         | 11|   |   |   | 12 |
         |   | 99|   |   |    |
        And the places
         | osm | class   | type        | name        | geometry |
         | W1  | highway | residential | Garden Lane | 11,12    |
        And the places
         | osm | class    | type | housenr | street      | geometry    |
         | W10 | building | yes  | 34      | Garden Lane | (1,2,3,4,1) |
        And the places
         | osm | class   | type       |
         | N9  | amenity | restaurant |
        When importing
        Then placex contains
         | object | housenumber |
         | N9     | 34          |

        Given the place updates
         | osm | class   | type       | geometry |
         | N9  | amenity | restaurant | 99       |
        When updating
        Then placex contains
         | object | housenumber |
         | N9     | -           |

    Scenario: Address is updated when POI inside building is moved inside
        Given the grid
         | 1 |   | 2 |   |    |
         |   | 9 |   |   |    |
         | 4 |   | 3 |   |    |
         | 11|   |   |   | 12 |
         |   | 99|   |   |    |
        And the places
         | osm | class   | type        | name        | geometry |
         | W1  | highway | residential | Garden Lane | 11,12    |
        And the places
         | osm | class    | type | housenr | street      | geometry    |
         | W10 | building | yes  | 34      | Garden Lane | (1,2,3,4,1) |
        And the places
         | osm | class   | type       | geometry |
         | N9  | amenity | restaurant | 99       |
        When importing
        Then placex contains
         | object | housenumber |
         | N9     | -           |

        Given the place updates
         | osm | class   | type       | geometry |
         | N9  | amenity | restaurant | 9        |
        When updating
        Then placex contains
         | object | housenumber |
         | N9     | 34          |

    Scenario: Housenumber is reparented when street gets name matching addr:street
        Given the grid
         | 1 |    |   | 2 |
         |   | 10 |   |   |
         |   |    |   |   |
         | 3 |    |   | 4 |
        And the places
         | osm | class   | type        | name     | geometry |
         | W1  | highway | residential | A street | 1,2      |
         | W2  | highway | residential | B street | 3,4      |
        And the places
         | osm | class    | type | housenr | street   | geometry |
         | N1  | building | yes  | 3       | X street | 10       |
        When importing
        Then placex contains
         | object | parent_place_id |
         | N1     | W1              |

        Given the place updates
         | osm | class   | type        | name     | geometry |
         | W2  | highway | residential | X street | 3,4      |
        When updating
        Then placex contains
         | object | parent_place_id |
         | N1     | W2              |


    Scenario: Housenumber is reparented when street looses name matching addr:street
        Given the grid
         | 1 |    |   | 2 |
         |   | 10 |   |   |
         |   |    |   |   |
         | 3 |    |   | 4 |
        And the places
         | osm | class   | type        | name     | geometry |
         | W1  | highway | residential | A street | 1,2      |
         | W2  | highway | residential | X street | 3,4      |
        And the places
         | osm | class    | type | housenr | street   | geometry |
         | N1  | building | yes  | 3       | X street | 10       |
        When importing
        Then placex contains
         | object | parent_place_id |
         | N1     | W2              |

        Given the place updates
         | osm | class   | type        | name     | geometry |
         | W2  | highway | residential | B street | 3,4      |
        When updating
        Then placex contains
         | object | parent_place_id |
         | N1     | W1              |


    Scenario: Housenumber is reparented when street gets name matching addr:street
        Given the grid
         | 1 |    |   | 2 |
         |   | 10 |   |   |
         |   |    |   |   |
         | 3 |    |   | 4 |
        And the places
         | osm | class   | type        | name     | geometry |
         | W1  | highway | residential | A street | 1,2      |
         | W2  | highway | residential | B street | 3,4      |
        And the places
         | osm | class    | type | housenr | street   | geometry |
         | N1  | building | yes  | 3       | X street | 10       |
        When importing
        Then placex contains
         | object | parent_place_id |
         | N1     | W1              |

        Given the place updates
         | osm | class   | type        | name     | geometry |
         | W2  | highway | residential | X street | 3,4      |
        When updating
        Then placex contains
         | object | parent_place_id |
         | N1     | W2              |


    Scenario: Housenumber is reparented when place is renamed to matching addr:place
        Given the grid
         | 1 |    |   | 2 |
         |   | 10 | 4 |   |
         |   |    |   |   |
         |   |    | 5 |   |
        And the places
         | osm | class   | type        | name     | geometry |
         | W1  | highway | residential | A street | 1,2      |
         | N5  | place   | village     | Bdorf    | 5        |
         | N4  | place   | village     | Other    | 4        |
        And the places
         | osm | class    | type | housenr | addr_place | geometry |
         | N1  | building | yes  | 3       | Cdorf      | 10       |
        When importing
        Then placex contains
         | object | parent_place_id |
         | N1     | N4              |

        Given the place updates
         | osm | class   | type        | name     | geometry |
         | N5  | place   | village     | Cdorf    | 5        |
        When updating
        Then placex contains
         | object | parent_place_id |
         | N1     | N5              |


    Scenario: Housenumber is reparented when it looses a matching addr:place
        Given the grid
         | 1 |    |   | 2 |
         |   | 10 | 4 |   |
         |   |    |   |   |
         |   |    | 5 |   |
        And the places
         | osm | class   | type        | name     | geometry |
         | W1  | highway | residential | A street | 1,2      |
         | N5  | place   | village     | Bdorf    | 5        |
         | N4  | place   | village     | Other    | 4        |
        And the places
         | osm | class    | type | housenr | addr_place | geometry |
         | N1  | building | yes  | 3       | Bdorf      | 10       |
        When importing
        Then placex contains
         | object | parent_place_id |
         | N1     | N5              |

        Given the place updates
         | osm | class   | type        | name     | geometry |
         | N5  | place   | village     | Cdorf    | 5        |
        When updating
        Then placex contains
         | object | parent_place_id |
         | N1     | N4              |


    Scenario: House re-parented when added to an associatedStreet relation
        Given the grid
         | 10 |   |   |   |   | 11 |
         |    | 1 |   |   |   |    |
         |    |   |   |   |   |    |
         | 12 |   |   |   |   |    |
        And the places
         | osm | class | type  |
         | N1  | place | house |
        And the places
         | osm | class   | type        | name | geometry |
         | W1  | highway | residential | foo  | 10,11    |
         | W2  | highway | residential | bar  | 10,12    |
        And the relations
         | id | members   | tags+type        |
         | 1  | W1:street | associatedStreet |
        When importing
        Then placex contains
         | object | parent_place_id |
         | N1     | W1              |

        Given the relation updates
         | id | members             | tags+type        |
         | 1  | W2:street,N1:house  | associatedStreet |
        When updating
        Then placex contains
         | object | parent_place_id |
         | N1     | W2              |


    Scenario: House reverts to nearest street when removed from associatedStreet relation
        Given the grid
         | 10 |   |   |   |   | 11 |
         |    |   |   |   |   |    |
         |    |   |   |   |   |    |
         |    |   |   |   |   |    |
         | 12 | 1 |   |   |   |    |
        And the places
         | osm | class | type  |
         | N1  | place | house |
        And the places
         | osm | class   | type        | name | geometry |
         | W1  | highway | residential | foo  | 10,11    |
         | W2  | highway | residential | bar  | 10,12    |
        And the relations
         | id | members             | tags+type        |
         | 1  | W1:street,N1:house  | associatedStreet |
        When importing
        Then placex contains
         | object | parent_place_id |
         | N1     | W1              |

        Given the relation updates
         | id | members   | tags+type        |
         | 1  | W1:street | associatedStreet |
        When updating
        Then placex contains
         | object | parent_place_id |
         | N1     | W2              |


    Scenario: Houses re-parented when street member of relation changes
        Given the grid
         | 10 |   |   |   |   | 11 |
         |    | 1 |   |   |   |    |
         |    |   |   |   |   |    |
         | 12 |   |   |   |   |    |
        And the places
         | osm | class | type  |
         | N1  | place | house |
        And the places
         | osm | class   | type        | name | geometry |
         | W1  | highway | residential | foo  | 10,11    |
         | W2  | highway | residential | bar  | 10,12    |
        And the relations
         | id | members             | tags+type        |
         | 1  | W1:street,N1:house  | associatedStreet |
        When importing
        Then placex contains
         | object | parent_place_id |
         | N1     | W1              |

        Given the relation updates
         | id | members             | tags+type        |
         | 1  | W2:street,N1:house  | associatedStreet |
        When updating
        Then placex contains
         | object | parent_place_id |
         | N1     | W2              |

