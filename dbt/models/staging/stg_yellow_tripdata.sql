with source as (
    select * from {{ source('raw_nyc_taxi', 'raw_yellow_tripdata') }}
),

deduplicated as (
    select
        VendorID as vendor_id,
        tpep_pickup_datetime as pickup_datetime,
        tpep_dropoff_datetime as dropoff_datetime,
        coalesce(passenger_count, 0) as passenger_count,
        trip_distance,
        RatecodeID as rate_code_id,
        PULocationID as pickup_location_id,
        DOLocationID as dropoff_location_id,
        payment_type as payment_type_id,
        fare_amount,
        extra,
        mta_tax,
        tip_amount,
        tolls_amount,
        improvement_surcharge,
        total_amount,
        congestion_surcharge,
        airport_fee
    from source
    where tpep_pickup_datetime >= timestamp '2024-01-01'
      and tpep_pickup_datetime < timestamp '2024-02-01'
      and tpep_dropoff_datetime >= tpep_pickup_datetime
      and fare_amount >= 0
      and total_amount >= 0
      and trip_distance >= 0
    qualify row_number() over (
        partition by
            VendorID,
            tpep_pickup_datetime,
            tpep_dropoff_datetime,
            PULocationID,
            DOLocationID,
            trip_distance,
            total_amount
        order by tpep_pickup_datetime
    ) = 1
)

select
    md5(concat_ws('|',
        coalesce(cast(vendor_id as varchar), 'NA'),
        coalesce(cast(pickup_datetime as varchar), 'NA'),
        coalesce(cast(dropoff_datetime as varchar), 'NA'),
        coalesce(cast(pickup_location_id as varchar), 'NA'),
        coalesce(cast(dropoff_location_id as varchar), 'NA'),
        coalesce(cast(trip_distance as varchar), 'NA'),
        coalesce(cast(total_amount as varchar), 'NA')
    )) as trip_id,
    *
from deduplicated