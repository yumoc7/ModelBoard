from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from modelboard.charts import make_scatter_chart,make_input_barh_chart,make_output_barh_chart,make_cache_ratio_barh_chart
from modelboard.export import export_csv

SPIDERS_NAMES=('tencentyun','qianwenaiplatform','kimi','deepseek')

def crawl_all():
    settings=get_project_settings()
    settings.set("LOG_LEVEL", "INFO", priority="cmdline")
    process=CrawlerProcess(settings=settings)
    for spider_name in SPIDERS_NAMES:
        process.crawl(spider_name)
    process.start()

if __name__=='__main__':
    crawl_all()
    export_csv()
    make_scatter_chart()
    make_input_barh_chart()
    make_input_barh_chart(order='desc')
    make_input_barh_chart(30)
    make_input_barh_chart(30,'desc')
    make_output_barh_chart()
    make_output_barh_chart(order='desc')
    make_output_barh_chart(30)
    make_output_barh_chart(30,'desc')
    make_cache_ratio_barh_chart()
    make_cache_ratio_barh_chart(order='desc')
    make_cache_ratio_barh_chart(30)
    make_cache_ratio_barh_chart(30,'desc')