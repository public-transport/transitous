-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

function process_route(route)
    if route:get_agency():get_name() == "UAGL-Grande Ligne" and route:get_route_type() == GTFS_RAIL then
        route:set_route_type(LONG_DISTANCE_TRAINS_SERVICE)
    end
end
