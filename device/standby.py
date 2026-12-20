"""Keep the RTC powered while the original Passport sleeps."""
import esp32
import machine
import time

MARK=b"XJ:DOUBLE-UP"

def arm():
    key=machine.Pin(0,machine.Pin.IN,machine.Pin.PULL_UP)
    if not key.value():return False
    esp32.wake_on_gpio(pins=(key,),level=esp32.WAKEUP_ALL_LOW)
    return True

def double_up(read,ticks,diff,sleep):
    # The hardware detected the first edge. A held or bouncing key is one press.
    start=ticks();since=start;previous=None;released=False
    while diff(ticks(),start)<1300:
        value=read();now=ticks()
        if value!=previous:previous=value;since=now
        elif diff(now,since)>=25:
            if value==0:released=True
            elif value==1 and released:return True
            elif value==2:return False
        sleep(6)
    return False

def boot_gate():
    rtc=machine.RTC()
    if rtc.memory()!=MARK:return
    if machine.reset_cause()!=machine.DEEPSLEEP_RESET:
        rtc.memory(b"");return
    machine.Pin(21,machine.Pin.OUT,value=0)
    adc=machine.ADC(machine.Pin(0));adc.atten(machine.ADC.ATTN_11DB)
    def read():
        mv=adc.read_uv()//1000
        return 1 if mv<150 else 0 if mv>=1900 else 2
    if double_up(read,time.ticks_ms,time.ticks_diff,time.sleep_ms):
        rtc.memory(b"");return
    # Wait for release before rearming an active-low wake source.
    while read()!=0:time.sleep_ms(45)
    while not arm():time.sleep_ms(35)
    machine.deepsleep()

def enter(action,screen,speaker):
    if action=="restart":
        speaker.sleep(True)
        machine.reset()
        return
    # The UP key takes the shared ADC ladder to ground. Arm it only after release.
    if not arm():return False
    speaker.sleep(True)
    import wifi_profiles
    wifi_profiles.stop_station()
    screen.lcd.bl.value(0)
    screen.lcd.sleep()
    rtc=machine.RTC();rtc.memory(MARK)
    try:machine.deepsleep()
    finally:rtc.memory(b"")
