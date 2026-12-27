-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

function process_route(route)
    if route:get_route_type() == GTFS_RAIL then
        route:set_route_type(HIGH_SPEED_RAIL_SERVICE)
    end
end
