from .utils import *
from collections import defaultdict
import random

class Node:
    def __init__(self, val):
        self.val = val
        self.children = {}
        self.column_ref = []

class Processor:
    def __init__(self, headers, date_cols, excel):
        self.value_headers = headers['value']
        self.cat_headers = headers['category']
        self.date_columns = sorted(headers['date'])
        self.relevant_value_headers = []
        self.date_col = date_cols
        self.date_half = None
        self.excel = excel
        self.root = Node('$')

        # Find two columns for sankey chart, to add flow
        for row in self.excel.data:
            for col_name, col_val in zip(self.excel.column_names, row):
                self.insert(self.root, col_val, col_name)
        
        for col_pos, col_name in enumerate(self.excel.column_names):
            found, not_found = set(), set()
            for row in self.excel.data:
                col_names = self.find(self.root, row[col_pos])
                if (len(col_names) == 2):
                    found.add(row[col_pos])
                elif len(col_names) == 1:
                    not_found.add(row[col_pos])
            f, nf = len(found), len(not_found)
            # it's incomplete.. if there are no category columns for sankey charts, the columns identified this code should be used. 

    def find(self, root, value):
        cnode = root
        for ch in value:
            if ch not in cnode.children:
                return []
            cnode = cnode.children[ch]
        return cnode.column_ref
    
    def insert(self, root, value, column_ref):
        cnode = root
        for ch in value:
            if ch not in cnode.children:
                cnode.children[ch] = Node(ch)
            cnode = cnode.children[ch]
        cnode.column_ref.append(column_ref)

    def process_kpi(self, score, rel_headers):
        if not self.date_columns:
            return 

        for header in rel_headers:
            if header['value'] in self.value_headers:
                curr, prev = process_date_col_for_kpi(self, header['value'], self.date_columns[0])
                return {
                    "type": "kpi",
                    "title": header['value'],
                    "another_value_title": "vs Prev",
                    "another_value": str(prev),
                    "current_value": str(curr),
                    "percentage_change": ((curr - prev) / prev) * 100,
                    "subtype": "normal",
                    'score': score
                }
    
    def process_column_chart(self, score, rel_headers):
        cat_header = val_header = None
        for header in rel_headers:
            if (not cat_header):
                if header['value'] in self.cat_headers:
                    cat_header = header['value']
                    continue
            if (not val_header):
                if header['value'] in self.value_headers:
                    val_header = header['value']
                    break
        
        if cat_header and val_header:
            cat_pos = self.excel.header_loc[cat_header]
            val_pos = self.excel.header_loc[val_header]

            categories = defaultdict(int)
            for row in self.excel.data:
                categories[row[cat_pos]] += int(row[val_pos])

            return {
                "type": "columnchart",
                "title": f"{cat_header} vs {val_header}",
                "x_axis": list(categories.keys()),
                "x_axis_title": cat_header,
                "y_axis": [list(categories.values())],
                "y_axis_title": val_header,
                "legends": [val_header],
                "secondary_y_axis": [], 
                "secondary_y_axis_title": "Label for the secondary y-axis",
            }

    def process_herarichy_table(self, score, rel_columns):
        """
            rel_headers: it's a map of title to column_names of the csv/excel file
        """
        return 
        if self.value_headers:
            val_header = self.value_headers[0]
        else:
            pass                        
    
    def process_filter_table(self, score, relevant_columns):
        filters = []
        for detail in relevant_columns:
            col_name = detail['value']
            flt = set()
            try:
                pos = self.excel.header_loc[col_name]
                for row in self.excel.data:
                    flt.add(row[pos])
                filter.append({
                    'type': 'list_filter',
                    'title': "Filter by " + col_name,
                    'values': list(flt),
                    'subtype': 'dropdown',
                    'score': score
                })
            except Exception as e:
                print("ERROR in [process_filter_table] ", e)
                
        return filters

    def process_combo_chart(self, score, relevant_columns):
        charts = []
        # Combo chart requires two value columns, so we will fist check if there are two value columns in the reveland_columns
        cnt_check = 2
        val_header_1 = val_header_2 = None
        for det in relevant_columns:
            if (det['value'] in self.value_headers):
                if (cnt_check == 2):
                    val_pos_1 = self.excel.header_loc[det['value']]
                    val_header1 = det['value']
                else:
                    val_pos_2 = self.excel.header_loc[det['value']]
                    val_header2 = det['value']
                cnt_check -= 1
            if (cnt_check == 0):
                break
        
        if cnt_check:
            return []

        for det in relevant_columns:
            if (det['value'] in self.cat_headers):
                cat_pos = self.excel.header_loc[det['value']]
                cat_header = det['value']
                data = {}
                for row in self.excel.data:
                    if (row[cat_pos] in data):
                        data[row[cat_pos]][0] += row[val_pos_1]
                        data[row[cat_pos]][1] += row[val_pos_2]
                    else:
                        data[row[cat_pos]] =[row[val_pos_1], row[val_pos_2]]
                charts.append({
                    "type": "combochart",
                    "title": f"{cat_header} vs {val_header1} & {val_header2}",
                    "x_axis": list(data.keys()),
                    "x_axis_title": cat_header,
                    "y_axis": [[val[0] for val in data.values()], [val[1] for val in data.values()]],
                    "y_axis_title": {val_header1} & {val_header2},
                    "legends": [val_header1, val_header2],
                    "secondary_y_axis": [], 
                    "secondary_y_axis_title": "Label for the secondary y-axis",
                    "score": score
                })
                break

        return charts

    def process_simple_table(self, score, relevant_columns):
        headers = [det['value'] for det in relevant_columns]
        pos = [self.excel.header_loc[header] for header in headers]
        data = []
        for row in self.excel.data:
            data.append([row[p] for p in pos])
        
        return {
            'type': 'table',
            'title': 'Simple table',
            'headers': headers,
            'rows': data
        }

    def process_pie_donut_funnel_chart(self, score, relevant_columns, element_type):
        cat_header = val_header = None
        for det in relevant_columns:
            if (not cat_header or not val_header):
                if (not cat_header) and (det['value'] in self.cat_headers):
                    cat_header = det['value']
                if (not val_header) and (det['value'] in self.value_headers):
                    val_header = det['value']

                if (cat_header and val_header):
                    break
            
            if (cat_header and val_header):
                break
        if (not cat_header or not val_header):
            return []

        cat_pos, val_pos = self.excel.header_loc[cat_header], self.excel.header_loc[val_header]
        data = defaultdict(int)

        for row in self.excel.data:
            data[row[cat_pos]] += row[val_pos]
        if (element_type == "Funnel chart"):
            element_type = "funnelchart"
        elif (element_type == "Pie chart"):
            element_type = "piechart"
        else:
            element_type = "donutchart"

        return {
            "type": element_type,
            "title": f"{cat_header} vs {val_header}",
            "x_axis": list(data.keys()),
            "x_axis_tit[list()]le": cat_header,
            "y_axis": list(data.values()),
            "y_axis_title": val_header
        }

    def process_heatmap(self, score, relevant_columns):
        val_headers = []
        cat_header = None
        for det in relevant_columns:
            val_headers.append(det['value'])
            if (not cat_header) and det['value'] in self.cat_headers:
                cat_header = det['value']
        
        cat_pos = self.excel.header_loc[cat_header]
        val_pos = [self.excel.header_loc[val] for val in val_headers]
        data = []
        for row in self.excel.data:
            r = [row[cat_pos]]
            for pos in val_pos:
                r.append(row[pos])
        
        return {
            "type": "heatmap",
            "title": cat_header + " frequncies",
            "headers": val_headers,
            "data": data
        }

    def process_guage_chart(self, score, relevant_columns):
        val_header = None
        for det in relevant_columns:
            if (det['value'] in self.value_headers):
                val_header = det['value']
                break
        
        if (not val_header):
            return
        
        val_pos = self.excel.header_loc[val_header]
        tot = 0
        for row in self.excel.data:
            tot += row[val_pos]
        min_range = int('1' + ('0'*(len(str(tot))-1)))
        return {
            "type": "gaugechart",
            "title": "Title of the gaugechart visual",
            "min_range": min_range,
            "max_range": tot + (min_range*5),
            "value" : tot,
            "unit": "",
            "target": tot + (min_range*2),
            "score": score
        }

    def process_scatterplot(self, score, relevant_columns):
        """
            This element is static with random data, so will return a fixed static data.
        """

        return {

        }
    
    def process_bubblechart(self, score, relevant_columns):
        """
            This element is static with random data, so will return a fixed static data.
        """

        return {

        }

    def process_watefallchart(self, score, relevant_columns):
        """
            This element requires a value column, as well as date column. If not then it's not evalauted.
        """
        if not self.date_col:
            return 
        
        date_type, date_col_name, date_col_pos = self.date_columns[-1]

        val_header = None
        for det in relevant_columns:
            if (det['value'] in self.value_headers):
                val_header = det['value']
                break
        
        if (not val_header):
            return
        val_pos = self.excel.header_loc[val_header]

        categories = defaultdict(int)
        for row in self.excel.data:
            categories[row[date_col_pos]] += row[val_pos]
        
        return {
            "type": "waterfallchart",
            "title": "Title of the waterfall visual",
            "x_axis_title": "Time series",
            "y_axis_title": val_header,
            "x_axis_values": list(categories.keys()),
            "y_axis_values": [list(categories.values())],
            "legend": [val_header],
            "score": score       
        }
    
    def process_sankey_chart(self, score, relevant_columns):
        val_header = None
        cat1_header = cat2_header = cat3_header = cat4_header = None
        for det in relevant_columns:
            if (det['value'] in self.value_headers and not val_header):
                val_header = det['value']
            else:
                if (not cat1_header):
                    cat1_header = det['value']
                elif (not cat2_header):
                    cat2_header = det['value']
                elif (not cat3_header):
                    cat3_header = det['value']
                else:
                    break
        if not cat2_header:
            return
        elif not val_header:
            if not self.relevant_value_headers:
                return
            else:
                val_header = self.relevant_value_headers[0][1]

        val_pos = self.excel.header_loc[val_header]
        
        p1, p2 = self.excel.header_loc[cat1_header], self.excel.header_loc[cat2_header]
        p3 = p4 = None
        if (cat3_header):
            p3 = self.excel.header_loc[cat3_header]
        if (cat4_header):
            p4 = self.excel.header_loc[cat4_header]

        data = []
        for row in self.excel.data:
            data.append({
                "from": row[p1],
                "to": row[p2],
                "flow": row[val_pos]
            })
            if (p3):
                data.append({
                    "from": row[p2],
                    "to": row[p3],
                    "flow": row[val_pos]
                })
            if (p4):
                data.append({
                    "from": row[p3],
                    "to": row[p4],
                    "flow": row[val_pos]
                })

        # Generating title using random pattern
        if (not p3):
            title = f"Flow of {val_header} from {cat1_header} to {cat2_header}"
        else:
            pattern_id = random.randint(1, 4)
            if (pattern_id == 1):
                title = f"{val_header} by {cat1_header}, {cat2_header}"
                if cat3_header:
                    title += f' ,{cat3_header}'
                if cat4_header:
                    title += f" ,{cat4_header}"
            elif (pattern_id == 2):
                title = f"{val_header} Analysis"
            elif (pattern_id == 3):
                title = f"{val_header} Flow"
            else:
                title = f"End-to-End Flow of {val_header}"
        
        return {
            "type": "sankeychart",
            "title": title,
            "data_link_labels": p4 != None,
            "data": data,
            "score": score
        }
    

    def run(self, title_to_element_map: dict, title_to_csv_map: dict):
        history =set()
        for topic, descriptors in title_to_csv_map.items():
            for desc in descriptors:
                if desc['value'] in self.value_headers and desc['value'] not in history:
                    self.relevant_value_headers.append((desc['score'], desc['value']))
                    history.add(desc['value'])
        self.relevant_value_headers.sort(reverse=True)
        history.clear()
        
        kpis, filters, visuals = [], [], []
        for topic, descriptors in title_to_element_map.items():
            for desc in descriptors:
                if (desc['value'] == 'KPI'):
                    ele = self.process_kpi(desc['score'], title_to_csv_map[topic])
                    if ele:
                        kpis.append(ele)
                elif (desc['value'] in ("Column chart", "Line chart", "Bar chart", "Area chart")):
                    ele = self.process_column_chart(desc['score'], title_to_csv_map[topic])
                    if ele:
                        visuals.append(ele)
                elif (desc['value'] == "Hierarchy table"):
                    ele = self.process_herarichy_table(desc['score'], title_to_csv_map[topic])
                    if ele:
                        visuals.append(ele)
                elif (desc['value'] == "Filter"):
                    eles = self.process_filter_table(desc['score'], title_to_csv_map[topic])
                    for e in eles:
                        filters.append(e)
                elif (desc['value'] == "Simple table"):
                    ele = self.process_simple_table(desc['score'], title_to_csv_map[topic])
                    if ele:
                        visuals.append(ele)
                elif (desc['value'] in ('Pie chart', 'Donut chart')):
                    ele = self.process_pie_donut_funnel_chart(desc['score'], title_to_csv_map[topic], desc['value'])
                    if ele:
                        visuals.append(ele)
                elif (desc['value'] == 'Geomap'):
                    pass
                elif (desc['value'] == "Heat map"):
                    ele = self.process_heatmap(desc['score'], title_to_csv_map[topic])
                    if ele:
                        visuals.append(ele)
                elif (desc['value'] == "Gauge chart"):
                    ele = self.process_guage_chart(desc['score'], title_to_csv_map[topic])
                    if (ele):
                        visuals.append(ele)
                elif (desc['value'] == "Waterfall chart"):
                    ele = self.process_watefallchart(desc['score'], title_to_csv_map[topic])
                    if ele:
                        visuals.append(ele)
                elif (desc['value'] == 'Sankey chart'):
                    ele = self.process_sankey_chart(desc['score'], title_to_csv_map[topic])
                    if (ele):
                        visuals.append(ele)
        
        for v in visuals:
            print(v)

            print()