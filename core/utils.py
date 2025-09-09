import os, datetime

def reformate_date(date_col):
    """
        This function will convert the given date in 'dd/mm/yyyy' format
    """
    if date_col[0].count('/') == 2:
        date_col = [date.split('/') for date in date_col]
    else:
        date_col = [date.split('-') for date in date_col]
    
    maxa = maxb = maxc = 0
    for date in date_col:
        maxa = max(int(date[0]), maxa)
        maxb = max(int(date[1]), maxb)
        maxc = max(int(date[2]), maxc)
    d = m = y = 0
    vals = [maxa, maxb, maxc]
    # Identifying year
    for i in range(3):
        if vals[i] > 31:
            y = i
            vals[i] = float('-inf')
            break
    
    # Identifying day
    for i in range(3):
        if vals[i] > 12:
            d = i
            vals[i] = float('-inf')
            break

    # Identifying month
    for i in range(3):
        if vals[i] > 1:
            m = i
            break
    for i in range(len(date_col)):
        date_col[i] = (int(date_col[i][d]), int(date_col[i][m]), int(date_col[i][y]))
    return date_col

def split_in_two(date_col):
    uniqs = [set(), set(), set()]
    for date in date_col:
        uniqs[0].add(date[0])
        uniqs[1].add(date[1])
        uniqs[2].add(date[2])
    
    years = sorted(uniqs[2])
    if (len(years) >= 2):
        mid_pos = len(years) // 2
        if (len(years) & 1):
            return (31, 6, years[mid_pos])
        else:
            return (31, 12, years[mid_pos-1])

    months = sorted(uniqs[1])
    if (len(months) >= 2):
        mid_pos = len(months) // 2
        if (len(months) & 1):
            return (31, months[mid_pos], years[0])
        else:
            return (31, months[mid_pos-1], years[0])
    
    days = sorted(uniqs[0])
    if (len(days) >= 2):
        mid_pos = len(days) // 2
        if (len(days) & 1):
            return (days[mid_pos], months[0], years[0])
        else:
            return (days[mid_pos-1], months[0], years[0])

def process_date_col_for_kpi(self, kpi_col_name, date_details):
    if date_details[0] == 1:
        if (not self.date_half):
            self.date_col[0] = reformate_date(self.date_col[0])
            self.date_half = split_in_two(self.date_col[0])

        try:
            pos = self.excel.header_loc[kpi_col_name]
            previous = current = 0
            d, m, y  = self.date_half
            for irow, row in enumerate(self.excel.data):
                d1, m1, y1 = self.date_col[0][irow]
                if (d1 <= d and m1 <= m and y1 <= y):
                    previous += int(row[pos])
                else:
                    current += int(row[pos])
            return current, previous

        except Exception as e:
            print(">>>> [process_date_col_for_kpi] Failed to get headers location", e)
            return 0, 0



def is_date(s: str, only_date_check: bool=False)-> tuple:
    """
        It takes a value in string format and and returns value in different format for differnt value types
        - Date:
            - For date it will return tuple consisting the return type and array of three value, the date format is not identified in this function
            - Returns 1, [int, int, int]
        - Month:
            - For month as value, it will return tuple consisting the return type and month value supported in the 'Ideal date table' in powerbi so that those can be used in the filters.
            - Returns 2, Month
        - Year:
            - For year as value, it will return tuple consisting the return type and year as value.
            - Returns 3, year
        - Quarter:
            - For quarter as value, it will return tuple consisting the return type and quarter as value.
            - Returns 4, quarter
        - Month year:
            - For this combination it will return tuple consisting the return type and array of month and the year
            - Returns 5, [month, year]
        - Quarter year:
            - For this combination is will return tuple consisting the return type and array of quarter and the year
            - Returns 6, [quarter, year]
        
        Returns -> (False)
    """
    s = s.strip().lower()
    try:
        if (s.count('/') == 2):
            s = s.split('/')
            return 1, [int(s[0]), int(s[1]), int(s[2])]
        if (s.count('-') == 2):
            s = s.split('-')
            return 1, [int(s[0]), int(s[1]), int(s[2])]
    except:
        return 0, ''
    
    if only_date_check: 
        return 0, ''

    # Checking for month presence
    months = {
        "january": 'Jan',
        "february": "Feb",
        "march": "Mar",
        "april": "Apr",
        "may": "May",
        "june": "Jun",
        "july": "Jul",
        "august": "Aug",
        "september": "Sep",
        "october": "Oct",
        "november": "Nov",
        "december": "Dec",
        "jan": 'Jan',
        "feb": "Feb",
        "mar": "Mar",
        "apr": "Apr",
        "may": "May",
        "jun": "Jun",
        "jul": "Jul",
        "aug": "Aug",
        "sep": "Sep",
        "oct": "Oct",
        "nov": "Nov",
        "dec": "Dec",
    }
    
    if (s in months):
        return 2, months.get(s)

    # Checking for year presence
    # FUTURE IDEA, TRY TO IDENTIFY FROM THE TITLE IF IT'S AN YEAR.
    if (s.isdigit() and len(s) == 4):
        if (1950 > int(s) < datetime.datetime.now().year):
            return 3, s
        return 0, ''

    # Checking for quarter presence
    if (s in ('q1', 'q2', 'q3', 'q4')):
        return 4, s.upper()

    # Checking for both month and year presence
    s = s.split()
    if (len(s) == 2):
        if (s[0] in months):
            return 5, [months.get(s[0]), s[1]]
        if (s[1] in months):
            return 5, [months.get(s[1]), s[0]]
    
    # Checking for both quarter and year presence
    if (len(s) == 2):
        if (s[0] in ('q1', 'q2', 'q3', 'q4')):
            return 6, [s[0].upper(), s[1]]
        if (s[1] in ('q1', 'q2', 'q3', 'q4')):
            return 6, [s[1].upper(), s[0]]
    
    return 0, ''