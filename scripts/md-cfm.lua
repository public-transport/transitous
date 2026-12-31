-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

-- 3-digit train numbers are the international trains to Bucharest, Iasi and Kyiv
function process_route(route)
    if route:get_route_type() ~= GTFS_RAIL then
        return
    end
    local name = route:get_short_name()
    if name:match("^%d%d%d$") or name:match("^%d%d%d%D") then
        route:set_route_type(LONG_DISTANCE_TRAINS_SERVICE)
    end
end
