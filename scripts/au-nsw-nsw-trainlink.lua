-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

-- XPT and Xplorer
function process_route(route)
    if route:get_agency():get_name() == "NSW TrainLink" and route:get_route_type() == REGIONAL_RAIL_SERVICE then
        route:set_route_type(LONG_DISTANCE_TRAINS_SERVICE)
    end
end
