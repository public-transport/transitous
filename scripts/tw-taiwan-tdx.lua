-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

-- TRA route ids end in the TDX train type id: 110x Tze-Chiang (incl. Taroko, Puyuma), 111x Chu-Kuang
function process_route(route)
    if route:get_route_type() ~= GTFS_RAIL then
        return
    end
    local agency = route:get_agency():get_id()
    if agency == "THSR" then
        route:set_route_type(HIGH_SPEED_RAIL_SERVICE)
    elseif agency == "TRA" and route:get_id():match("_11[01]%w$") then
        route:set_route_type(LONG_DISTANCE_TRAINS_SERVICE)
    end
end
