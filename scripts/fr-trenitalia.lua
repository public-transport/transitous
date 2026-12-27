-- SPDX-FileCopyrightText: Traines <git@traines.eu>
-- SPDX-License-Identifier: AGPL-3.0-or-later

function process_route(route)
        route:set_route_type(102)
end

function process_trip(trip)
        trip:set_compulsory_reservation(true)
        -- the route id is the train number
        trip:set_short_name(trip:get_route():get_id())
        trip:set_display_name('FR ' .. trip:get_route():get_id())
end
