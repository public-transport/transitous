-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

-- misses seasonal long distance trains with 4-digit numbers, e.g. 1820/1821 Zagreb - Split
function process_route(route)
    if route:get_route_type() ~= GTFS_RAIL then
        return
    end
    local number = tonumber(route:get_short_name():match("^(%d%d?%d?)$"))
    if number and number < 900 then
        route:set_route_type(LONG_DISTANCE_TRAINS_SERVICE)
    end
end
