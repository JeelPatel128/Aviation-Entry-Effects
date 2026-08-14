{#
  Carrier dimension (build plan's model list). One row per distinct
  tk_carrier observed in the landed, single-carrier-filtered DB1B Market
  data (the same 90-code list verified against real data for the
  tk_carrier accepted_values test, schema.yml) -- not re-queried here,
  reused from stg_db1b_market directly so the two can never drift apart.
#}

{% set entrants = ['WN', 'NK', 'F9', 'G4', 'SY', 'MX', 'B6'] %}
{% set legacy_big3 = ['AA', 'DL', 'UA'] %}

select
    tk_carrier as carrier,
    tk_carrier in ({{ "'" + "','".join(entrants) + "'" }}) as is_designated_entrant,
    tk_carrier in ({{ "'" + "','".join(legacy_big3) + "'" }}) as is_legacy_big3
from {{ ref('stg_db1b_market') }}
group by tk_carrier
