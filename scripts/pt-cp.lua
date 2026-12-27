-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

local route_type_map = {
    ["AP"] = 101, -- Alfa Pendular
    ["IC"] = 102, -- Intercidades
}

function process_route(route)
    local route_type = route_type_map[route:get_short_name()]
    if route_type and route:get_route_type() == GTFS_RAIL then
        route:set_route_type(route_type)
    end
end

function process_trip(trip)
    if route_type_map[trip:get_route():get_short_name()] then
        trip:set_compulsory_reservation(true)
    end
end
