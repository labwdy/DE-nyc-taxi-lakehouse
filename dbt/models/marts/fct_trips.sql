select
    t.trip_id,
    t.vendor_id,
    t.pickup_datetime,
    t.dropoff_datetime,
    cast(t.pickup_datetime as date) as pickup_date,
    datediff('minute', t.pickup_datetime, t.dropoff_datetime) as trip_duration_minutes,
    t.passenger_count,
    t.trip_distance,
    t.pickup_location_id,
    t.dropoff_location_id,
    t.payment_type_id,
    coalesce(p.payment_type_name, 'Unknown') as payment_type_name,
    t.fare_amount,
    t.tip_amount,
    t.tolls_amount,
    t.total_amount
from {{ ref('stg_yellow_tripdata') }} t
left join {{ ref('dim_payment_types') }} p
    on t.payment_type_id = p.payment_type_id