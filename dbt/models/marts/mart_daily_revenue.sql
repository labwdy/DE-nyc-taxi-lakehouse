select
    pickup_date,
    payment_type_name,
    count(*) as total_trips,
    round(sum(trip_distance), 2) as total_distance_miles,
    round(avg(trip_duration_minutes), 1) as avg_trip_duration_min,
    round(sum(fare_amount), 2) as total_fare_usd,
    round(sum(tip_amount), 2) as total_tip_usd,
    round(sum(total_amount), 2) as total_revenue_usd
from {{ ref('fct_trips') }}
group by 1, 2
order by 1, 2