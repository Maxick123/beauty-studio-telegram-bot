from datetime import date, time, datetime, timedelta

def generate_time_slots(start: time, end: time, duration: int) -> list[time]:
    """Generates a list of available time slots with a given duration."""
    slots = []
    current = datetime.combine(date.today(), start)
    end_dt = datetime.combine(date.today(), end)
    
    while current + timedelta(minutes=duration) <= end_dt:
        slots.append(current.time())
        # Let's say slots are every 30 minutes for flexibility
        current += timedelta(minutes=30)
    
    return slots

def filter_available_slots(slots: list[time], appointments: list, duration: int) -> list[time]:
    """Filters out slots that overlap with existing appointments."""
    available = []
    for slot in slots:
        slot_dt = datetime.combine(date.today(), slot)
        slot_end_dt = slot_dt + timedelta(minutes=duration)
        
        is_free = True
        for appt in appointments:
            appt_start = datetime.combine(date.today(), appt.start_time)
            appt_end = datetime.combine(date.today(), appt.end_time)
            
            # Check for overlap
            if max(slot_dt, appt_start) < min(slot_end_dt, appt_end):
                is_free = False
                break
        
        if is_free:
            available.append(slot)
            
    return available

def get_upcoming_dates(days: int = 7) -> list[date]:
    today = date.today()
    return [today + timedelta(days=i) for i in range(days)]
