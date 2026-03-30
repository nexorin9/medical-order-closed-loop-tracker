"""
HTML可视化报告生成器

使用ECharts生成交互式HTML断点地图报告，支持Sankey图、科室断点率柱状图、医嘱类型断点分布饼图。
"""
from typing import List, Dict, Any, Optional
import json
import os
import sys

# 添加src路径以支持导入
_src_path = os.path.join(os.path.dirname(__file__), '..')
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

from models.order_types import OrderType, BreakpointType
from models.order_event import OrderEvent
from models.breakpoint_event import BreakpointEvent

from analysis.department_analyzer import DepartmentBreakpointAnalyzer
from analysis.order_type_analyzer import OrderTypeAnalyzer
from visualization.sankey_generator import SankeyDataGenerator


class HTMLReportGenerator:
    """
    HTML可视化报告生成器

    生成包含Sankey图、科室断点率柱状图、医嘱类型断点分布饼图的交互式HTML报告。
    """

    def __init__(
        self,
        order_events: Optional[List[OrderEvent]] = None,
        breakpoints: Optional[List[BreakpointEvent]] = None,
        sankey_data: Optional[Dict[str, Any]] = None
    ):
        """
        初始化HTML报告生成器

        Args:
            order_events: 医嘱事件列表
            breakpoints: 断点事件列表
            sankey_data: 预计算的Sankey数据（可选）
        """
        self.order_events = order_events or []
        self.breakpoints = breakpoints or []
        self.sankey_data = sankey_data

        # 初始化分析器
        self.department_analyzer = DepartmentBreakpointAnalyzer(order_events, breakpoints)
        self.order_type_analyzer = OrderTypeAnalyzer(order_events, breakpoints)
        self.sankey_generator = SankeyDataGenerator(order_events, breakpoints)

        # 模板目录
        self.template_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'templates')

    def _load_template(self) -> str:
        """加载HTML模板"""
        template_path = os.path.join(self.template_dir, 'report_template.html')
        if os.path.exists(template_path):
            with open(template_path, 'r', encoding='utf-8') as f:
                return f.read()
        # 如果模板不存在，返回内联模板
        return self._get_inline_template()

    def embed_sankey_chart(self, container_id: str = "sankey-chart") -> str:
        """
        生成Sankey图表的JavaScript配置

        Args:
            container_id: 图表容器ID

        Returns:
            ECharts配置代码字符串
        """
        if self.sankey_data is None:
            self.sankey_data = self.sankey_generator.generate_sankey_json()

        nodes = self.sankey_data.get("nodes", [])
        links = self.sankey_data.get("links", [])
        meta = self.sankey_data.get("meta", {})

        # 准备Sankey节点数据
        sankey_nodes = []
        node_map = {}
        for i, node in enumerate(nodes):
            name = node.get("name", "")
            sankey_nodes.append({
                "name": name,
            })
            node_map[name] = i

        # 准备Sankey链接数据
        sankey_links = []
        for link in links:
            source = link.get("source", "")
            target = link.get("target", "")
            value = link.get("value", 0)
            breakpoint_rate = link.get("breakpoint_rate", 0)

            sankey_links.append({
                "source": source,
                "target": target,
                "value": max(value, 1),  # 确保至少为1，避免ECharts报错
                "breakpointRate": breakpoint_rate,
            })

        # 按医嘱类型分类节点
        medication_nodes = [n for n in nodes if n.get("order_type") == OrderType.MEDICATION.value]
        lab_nodes = [n for n in nodes if n.get("order_type") == OrderType.LAB.value]
        imaging_nodes = [n for n in nodes if n.get("order_type") == OrderType.IMAGING.value]

        # 颜色配置
        colors = {
            "MEDICATION": "#5470c6",  # 蓝色
            "LAB": "#91cc75",         # 绿色
            "IMAGING": "#ee6666",     # 红色
            "BREAKPOINT": "#ff0000", # 红色标记断点
        }

        config = f"""
        // Sankey图表配置
        var sankeyChart = echarts.init(document.getElementById('{container_id}'));
        var sankeyOption = {{
            title: {{
                text: '医嘱闭环断点流转图',
                subtext: '总医嘱数: {meta.get("total_orders", 0)} | 总断点数: {meta.get("total_breakpoints", 0)}',
                left: 'center'
            }},
            tooltip: {{
                trigger: 'item',
                triggerOn: 'mousemove',
                formatter: function(params) {{
                    if (params.dataType === 'edge') {{
                        return params.data.source + ' → ' + params.data.target +
                               '<br/>流转数量: ' + params.data.value +
                               '<br/>断点率: ' + (params.data.breakpointRate * 100).toFixed(1) + '%';
                    }} else {{
                        return params.name + '<br/>医嘱数: ' + params.value +
                               '<br/>断点数: ' + (params.data.breakpointCount || 0);
                    }}
                }}
            }},
            legend: {{
                data: ['药品', '检验', '检查'],
                top: 40
            }},
            series: [{{
                name: '医嘱流转',
                type: 'sankey',
                layout: 'none',
                emphasis: {{ focus: 'adjacency' }},
                nodeAlign: 'left',
                nodeGap: 12,
                nodeWidth: 20,
                lineStyle: {{
                    color: 'gradient',
                    curveness: 0.5,
                    opacity: 0.6
                }},
                itemStyle: {{
                    borderWidth: 0
                }},
                data: {json.dumps(sankey_nodes, ensure_ascii=False)},
                links: {json.dumps(sankey_links, ensure_ascii=False)},
                label: {{
                    position: 'right',
                    fontSize: 11
                }},
                levels: [
                    {{ depth: 0, itemStyle: {{ color: '{colors["MEDICATION"]}' }}, lineStyle: {{ color: '{colors["MEDICATION"]}' }} }},
                    {{ depth: 1, itemStyle: {{ color: '{colors["LAB"]}' }}, lineStyle: {{ color: '{colors["LAB"]}' }} }},
                    {{ depth: 2, itemStyle: {{ color: '{colors["IMAGING"]}' }}, lineStyle: {{ color: '{colors["IMAGING"]}' }} }}
                ]
            }}]
        }};
        sankeyChart.setOption(sankeyOption);
        window.addEventListener('resize', function() {{
            sankeyChart.resize();
        }});
        """
        return config

    def embed_department_chart(self, container_id: str = "department-chart") -> str:
        """
        生成科室断点率柱状图的JavaScript配置

        Args:
            container_id: 图表容器ID

        Returns:
            ECharts配置代码字符串
        """
        dept_rates = self.department_analyzer.calculate_department_breakpoint_rates()
        top_depts = dept_rates[:15]  # 取前15个科室

        departments = [d["department"] for d in top_depts]
        breakpoint_rates = [d["breakpoint_rate_percent"] for d in top_depts]
        total_orders = [d["total_orders"] for d in top_depts]

        config = f"""
        // 科室断点率柱状图配置
        var departmentChart = echarts.init(document.getElementById('{container_id}'));
        var departmentOption = {{
            title: {{
                text: '科室断点率排名',
                subtext: 'TOP 15科室 | 整体断点率: {self.department_analyzer.get_department_summary().get("overall_breakpoint_rate_percent", 0):.1f}%',
                left: 'center'
            }},
            tooltip: {{
                trigger: 'axis',
                axisPointer: {{ type: 'shadow' }},
                formatter: function(params) {{
                    var dept = params[0].name;
                    var rate = params[0].value.toFixed(1);
                    var orders = {json.dumps(total_orders, ensure_ascii=False)}[params[0].dataIndex];
                    return '科室: ' + dept + '<br/>断点率: ' + rate + '%<br/>医嘱数: ' + orders;
                }}
            }},
            grid: {{
                left: '3%',
                right: '4%',
                bottom: '15%',
                top: '80px',
                containLabel: true
            }},
            xAxis: {{
                type: 'category',
                data: {json.dumps(departments, ensure_ascii=False)},
                axisLabel: {{
                    rotate: 45,
                    fontSize: 10
                }},
                nameLocation: 'middle',
                nameGap: 30
            }},
            yAxis: {{
                type: 'value',
                name: '断点率 (%)',
                max: 100,
                axisLabel: {{
                    formatter: '{{value}}%'
                }}
            }},
            series: [{{
                name: '断点率',
                type: 'bar',
                data: {json.dumps(breakpoint_rates, ensure_ascii=False)},
                itemStyle: {{
                    color: function(params) {{
                        var rate = params.value;
                        if (rate >= 80) return '#d73027';
                        if (rate >= 50) return '#fc8d59';
                        if (rate >= 20) return '#fee090';
                        return '#91cc75';
                    }},
                    borderRadius: [5, 5, 0, 0]
                }},
                barWidth: '60%',
                label: {{
                    show: true,
                    position: 'top',
                    formatter: '{{c}}%',
                    fontSize: 9
                }}
            }}]
        }};
        departmentChart.setOption(departmentOption);
        window.addEventListener('resize', function() {{
            departmentChart.resize();
        }});
        """
        return config

    def embed_type_pie_chart(self, container_id: str = "type-pie-chart") -> str:
        """
        生成医嘱类型断点分布饼图的JavaScript配置

        Args:
            container_id: 图表容器ID

        Returns:
            ECharts配置代码字符串
        """
        type_rates = self.order_type_analyzer.calculate_type_breakpoint_rates()

        # 准备饼图数据 - 各类型断点数量分布
        pie_data = []
        type_name_map = {
            OrderType.MEDICATION.value: "药品",
            OrderType.LAB.value: "检验",
            OrderType.IMAGING.value: "检查",
        }

        for tr in type_rates:
            order_type = tr["order_type"]
            type_name = type_name_map.get(order_type, order_type)
            pie_data.append({
                "name": type_name,
                "value": tr["total_breakpoints"],
            })

        # 准备断点类型分布数据
        bp_type_data = []
        type_breakdown_totals = {
            "TIMEOUT": {"name": "超时", "value": 0},
            "MISSING_STATE": {"name": "缺失", "value": 0},
            "REVERSE_FLOW": {"name": "逆流", "value": 0},
        }

        for tr in type_rates:
            breakdown = tr.get("type_breakdown", {})
            for bp_type, data in breakdown.items():
                if bp_type in type_breakdown_totals:
                    type_breakdown_totals[bp_type]["value"] += data.get("count", 0)

        bp_type_pie = list(type_breakdown_totals.values())

        config = f"""
        // 医嘱类型断点分布饼图配置
        var typePieChart = echarts.init(document.getElementById('{container_id}'));
        var typePieOption = {{
            title: [
                {{
                    text: '各类型医嘱断点分布',
                    left: '35%',
                    top: 10,
                    textAlign: 'center'
                }},
                {{
                    text: '各类型断点分布',
                    left: '75%',
                    top: 10,
                    textAlign: 'center'
                }}
            ],
            tooltip: {{
                trigger: 'item',
                formatter: '{{a}} <br/>{{b}}: {{c}} ({{d}}%)'
            }},
            legend: {{
                orient: 'vertical',
                left: 'left',
                top: 'middle'
            }},
            series: [
                {{
                    name: '医嘱类型',
                    type: 'pie',
                    radius: ['30%', '50%'],
                    center: ['35%', '55%'],
                    avoidLabelOverlap: false,
                    itemStyle: {{
                        borderRadius: 5,
                        borderColor: '#fff',
                        borderWidth: 2
                    }},
                    label: {{
                        show: true,
                        formatter: '{{b}}: {{c}}'
                    }},
                    emphasis: {{
                        label: {{
                            show: true,
                            fontSize: 14,
                            fontWeight: 'bold'
                        }}
                    }},
                    data: {json.dumps(pie_data, ensure_ascii=False)},
                    color: ['#5470c6', '#91cc75', '#ee6666']
                }},
                {{
                    name: '断点类型',
                    type: 'pie',
                    radius: ['30%', '50%'],
                    center: ['75%', '55%'],
                    avoidLabelOverlap: false,
                    itemStyle: {{
                        borderRadius: 5,
                        borderColor: '#fff',
                        borderWidth: 2
                    }},
                    label: {{
                        show: true,
                        formatter: '{{b}}: {{c}}'
                    }},
                    emphasis: {{
                        label: {{
                            show: true,
                            fontSize: 14,
                            fontWeight: 'bold'
                        }}
                    }},
                    data: {json.dumps(bp_type_pie, ensure_ascii=False)},
                    color: ['#d73027', '#fc8d59', '#4575b4']
                }}
            ]
        }};
        typePieChart.setOption(typePieOption);
        window.addEventListener('resize', function() {{
            typePieChart.resize();
        }});
        """
        return config

    def generate_html_report(
        self,
        output_path: str = "outputs/report.html",
        title: str = "医嘱闭环断点地图报告"
    ) -> str:
        """
        生成完整的HTML报告

        Args:
            output_path: 输出文件路径
            title: 报告标题

        Returns:
            生成的HTML文件路径
        """
        # 确保输出目录存在
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # 如果没有Sankey数据，先生成
        if self.sankey_data is None:
            self.sankey_data = self.sankey_generator.generate_sankey_json()

        # 获取汇总信息
        dept_summary = self.department_analyzer.get_department_summary()
        type_summary = self.order_type_analyzer.get_type_summary()

        # 生成各图表的JavaScript配置
        sankey_config = self.embed_sankey_chart("sankey-chart")
        dept_config = self.embed_department_chart("department-chart")
        type_pie_config = self.embed_type_pie_chart("type-pie-chart")

        # 完整的JavaScript代码
        charts_js = f"""
        // 页面加载完成后初始化图表
        document.addEventListener('DOMContentLoaded', function() {{
            {sankey_config}
            {dept_config}
            {type_pie_config}
        }});
        """

        # HTML模板
        html_content = self._get_inline_template()

        # 替换标题和内容
        html_content = html_content.replace("{{TITLE}}", title)
        html_content = html_content.replace("{{TOTAL_ORDERS}}", str(dept_summary.get("total_orders", 0)))
        html_content = html_content.replace("{{TOTAL_BREAKPOINTS}}", str(dept_summary.get("total_breakpoints", 0)))
        html_content = html_content.replace("{{OVERALL_RATE}}", f"{dept_summary.get('overall_breakpoint_rate_percent', 0):.1f}")
        html_content = html_content.replace("{{TOTAL_DEPARTMENTS}}", str(dept_summary.get("total_departments", 0)))
        html_content = html_content.replace("{{DEPARTMENTS_WITH_BP}}", str(dept_summary.get("departments_with_breakpoints", 0)))
        html_content = html_content.replace("{{CHARTS_JS}}", charts_js)

        # 写入文件
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return output_path

    def _get_inline_template(self) -> str:
        """获取内联HTML模板（当模板文件不存在时使用）"""
        return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{TITLE}}</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", "SimSun", sans-serif;
            background-color: #f5f7fa;
            color: #333;
            line-height: 1.6;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }
        header {
            background: linear-gradient(135deg, #1a5276 0%, #2980b9 100%);
            color: white;
            padding: 30px 20px;
            border-radius: 10px;
            margin-bottom: 30px;
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        }
        header h1 {
            font-size: 28px;
            margin-bottom: 10px;
        }
        header .subtitle {
            font-size: 14px;
            opacity: 0.9;
        }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-bottom: 30px;
        }
        .stat-card {
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.05);
            text-align: center;
        }
        .stat-card .value {
            font-size: 32px;
            font-weight: bold;
            color: #1a5276;
        }
        .stat-card .label {
            font-size: 14px;
            color: #666;
            margin-top: 5px;
        }
        .stat-card.alert .value {
            color: #d73027;
        }
        .chart-section {
            background: white;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 30px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.05);
        }
        .chart-section h2 {
            font-size: 18px;
            color: #1a5276;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 2px solid #eee;
        }
        .chart-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
            gap: 20px;
        }
        .chart-container {
            height: 400px;
            min-height: 350px;
        }
        .full-width {
            grid-column: 1 / -1;
        }
        .chart-container.sankey {
            height: 500px;
        }
        .info-box {
            background: #e8f4fd;
            border-left: 4px solid #2980b9;
            padding: 15px;
            margin-bottom: 20px;
            border-radius: 0 8px 8px 0;
        }
        .info-box h3 {
            color: #1a5276;
            font-size: 16px;
            margin-bottom: 8px;
        }
        .info-box p {
            font-size: 14px;
            color: #555;
        }
        footer {
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 12px;
        }
        @media (max-width: 768px) {
            .chart-grid {
                grid-template-columns: 1fr;
            }
            .chart-container {
                height: 300px;
            }
            header h1 {
                font-size: 22px;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>{{TITLE}}</h1>
            <div class="subtitle">生成时间: """ + self._get_current_time() + """</div>
        </header>

        <div class="stats-grid">
            <div class="stat-card">
                <div class="value">{{TOTAL_ORDERS}}</div>
                <div class="label">医嘱总数</div>
            </div>
            <div class="stat-card alert">
                <div class="value">{{TOTAL_BREAKPOINTS}}</div>
                <div class="label">断点总数</div>
            </div>
            <div class="stat-card alert">
                <div class="value">{{OVERALL_RATE}}%</div>
                <div class="label">整体断点率</div>
            </div>
            <div class="stat-card">
                <div class="value">{{TOTAL_DEPARTMENTS}}</div>
                <div class="label">涉及科室数</div>
            </div>
            <div class="stat-card alert">
                <div class="value">{{DEPARTMENTS_WITH_BP}}</div>
                <div class="label">有断点科室数</div>
            </div>
        </div>

        <div class="chart-section">
            <h2>医嘱闭环流转图（Sankey图）</h2>
            <div class="info-box">
                <h3>如何阅读此图</h3>
                <p>节点代表医嘱在各状态阶段的数量，节点越大表示该状态处理的医嘱越多。链接的粗细表示流转量，颜色表示医嘱类型。鼠标悬停可查看详细信息。</p>
            </div>
            <div id="sankey-chart" class="chart-container sankey full-width"></div>
        </div>

        <div class="chart-section">
            <h2>断点分析</h2>
            <div class="chart-grid">
                <div>
                    <h3 style="font-size: 14px; color: #666; margin-bottom: 10px;">科室断点率排名 TOP 15</h3>
                    <div id="department-chart" class="chart-container"></div>
                </div>
                <div>
                    <h3 style="font-size: 14px; color: #666; margin-bottom: 10px;">医嘱类型断点分布</h3>
                    <div id="type-pie-chart" class="chart-container"></div>
                </div>
            </div>
        </div>

        <footer>
            <p>医嘱闭环断点地图 - 由自动化分析工具生成</p>
        </footer>
    </div>

    <script>
        {{CHARTS_JS}}
    </script>
</body>
</html>"""

    def _get_current_time(self) -> str:
        """获取当前时间字符串"""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def generate_html_report(
    order_events: List[OrderEvent],
    breakpoints: List[BreakpointEvent],
    output_path: str = "outputs/report.html"
) -> str:
    """
    便捷函数：生成HTML报告

    Args:
        order_events: 医嘱事件列表
        breakpoints: 断点事件列表
        output_path: 输出文件路径

    Returns:
        生成的HTML文件路径
    """
    generator = HTMLReportGenerator(order_events, breakpoints)
    return generator.generate_html_report(output_path)


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

    from data.sample_data_generator import generate_all_orders
    from detection.breakpoint_detector import BreakpointDetector

    # 生成测试数据
    orders, breakpoints = generate_all_orders()

    # 生成报告
    generator = HTMLReportGenerator(orders, breakpoints)
    output_path = generator.generate_html_report()
    print(f"HTML报告已生成: {output_path}")
