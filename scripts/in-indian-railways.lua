-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

-- first digit of the train number: 0 specials, 1/2 express, 8 Tejas
-- MEMU, DEMU, EMU and DMU trains are local even with these numbers
function process_route(route)
    if route:get_route_type() == GTFS_RAIL and route:get_short_name():match("^[0128]")
        and not route:get_long_name():upper():find("%f[%w][MD]?E?MU%f[%W]") then
        route:set_route_type(LONG_DISTANCE_TRAINS_SERVICE)
    end
end
