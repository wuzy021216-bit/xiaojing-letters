import gc, sys, machine
import standby
standby.boot_gate()

wifi_result=None
quiet=False
try:
    import wifi_worker
    wifi_result=wifi_worker.run_pending()
    if wifi_result is None:
        import scheduled
        quiet=scheduled.refresh()
except Exception as exc:
    sys.print_exception(exc)
gc.collect()

try:
    import handheld
    handheld.run(wifi_result,quiet)
except Exception as exc:
    sys.print_exception(exc)
    with open('/last_error.txt','w') as log: sys.print_exception(exc,log)
    raise
