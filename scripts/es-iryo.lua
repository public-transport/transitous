-- SPDX-FileCopyrightText: Manuel de Prada Corral
-- SPDX-License-Identifier: AGPL-3.0-or-later

function process_route(route)
    route:set_route_type(101)
end

function process_trip(trip)
    trip:set_display_name('iryo ' .. trip:get_short_name())
end
