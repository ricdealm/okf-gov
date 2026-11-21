(module
  ;; OKF-Gov v0.2 Hermetic WebAssembly Policy Bounds Validator (wasm32-wasi)
  ;; Pure zero-import sandbox: no filesystem, no network, no environment variables, NaN-safe bounds.
  ;; Return codes:
  ;;   0 = All attested policy bounds verified
  ;;   1 = min_liquidity_ratio violates corporate bounds [1.0, 3.0]
  ;;   2 = max_credit_usd violates policy ceiling (0.0, 5_000_000.0]
  ;;   3 = min_dscr below minimum safety threshold 1.0
  (func (export "validate_bounds")
    (param $has_liq i32) (param $min_liq f64)
    (param $has_credit i32) (param $max_credit f64)
    (param $has_dscr i32) (param $min_dscr f64)
    (result i32)

    ;; Check 1: if has_liq != 0, require 1.0 <= min_liq <= 3.0 (rejects NaN/Inf fail-closed)
    (if (local.get $has_liq)
      (then
        (if (i32.eqz
              (i32.and
                (f64.ge (local.get $min_liq) (f64.const 1.0))
                (f64.le (local.get $min_liq) (f64.const 3.0))))
          (then (return (i32.const 1)))
        )
      )
    )

    ;; Check 2: if has_credit != 0, require 0.0 < max_credit <= 5_000_000.0 (rejects NaN/Inf)
    (if (local.get $has_credit)
      (then
        (if (i32.eqz
              (i32.and
                (f64.gt (local.get $max_credit) (f64.const 0.0))
                (f64.le (local.get $max_credit) (f64.const 5000000.0))))
          (then (return (i32.const 2)))
        )
      )
    )

    ;; Check 3: if has_dscr != 0, require min_dscr >= 1.0 (rejects NaN)
    (if (local.get $has_dscr)
      (then
        (if (i32.eqz (f64.ge (local.get $min_dscr) (f64.const 1.0)))
          (then (return (i32.const 3)))
        )
      )
    )

    (i32.const 0)
  )
)
