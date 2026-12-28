-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

local long_distance = {
    ["ETS"] = true,
    ["ERT"] = true,
    ["SH"] = true,
}

function process_route(route)
    if route:get_route_type() == GTFS_TRAM then -- KTM Komuter
        route:set_route_type(SUBURBAN_RAILWAY_SERVICE)
    elseif route:get_route_type() == GTFS_RAIL and long_distance[route:get_short_name()] then
        route:set_route_type(LONG_DISTANCE_TRAINS_SERVICE)
    end
end
