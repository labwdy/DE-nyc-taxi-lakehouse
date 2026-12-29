select *
from {{ ref('fct_trips') }}
where total_amount < 0
   or trip_distance < 0
   or trip_duration_minutes < 0