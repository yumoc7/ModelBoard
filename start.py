from scrapy.crawler import CrawlerProcess,Crawler
from scrapy.utils.project import get_project_settings
from modelboard.charts import make_scatter_chart,make_input_barh_chart,make_output_barh_chart,make_cache_ratio_barh_chart
from modelboard.export import export_csv
from modelboard.writer import SQLiteWriter
from datetime import datetime

SPIDERS_NAMES=('tencentyun','qianwenaiplatform','kimi','deepseek')

def crawl_all():
    writer=SQLiteWriter()
    try:
        snapshot_date=datetime.now().strftime('%Y-%m-%d')        
        setattr(writer,'process_succeeded',True)
        setattr(writer, "snapshot_date", snapshot_date)
        settings=get_project_settings()
        settings.set("LOG_LEVEL", "INFO", priority="cmdline")
        process=CrawlerProcess(settings=settings)
        crawlers:list[Crawler]= []
        for spider_name in SPIDERS_NAMES:
            crawler=process.create_crawler(spider_name)
            setattr(crawler, "writer", writer)
            setattr(crawler, 'snapshot_date',snapshot_date)
            process.crawl(crawler)
            crawlers.append(crawler)   
        writer.start()
        process.start()
        for spider_name, crawler in zip(SPIDERS_NAMES, crawlers):
            stats = crawler.stats
            spider_err = stats.get_value("spider_exceptions/count", 0)
            dl_err = stats.get_value("downloader/exception_count", 0)
            error_logs = stats.get_value("log_count/ERROR", 0)
            if spider_err or dl_err or error_logs:
                setattr(writer,'process_succeeded',False)
    finally:
        writer.stop()
    if not getattr(writer,'process_succeeded'):
        raise RuntimeError("采集 stats 有错误，本轮快照未发布")
    if not writer.writer_succeeded:
        raise RuntimeError("writer 线程异常，见上方 traceback")

if __name__=='__main__':
    crawl_all()
    export_csv()
    make_scatter_chart()
    make_input_barh_chart()
    make_input_barh_chart(order='desc')
    make_input_barh_chart(n=30)
    make_input_barh_chart(None,30,'desc')
    make_output_barh_chart()
    make_output_barh_chart(order='desc')
    make_output_barh_chart(n=30)
    make_output_barh_chart(None,30,'desc')
    make_cache_ratio_barh_chart()
    make_cache_ratio_barh_chart(order='desc')
    make_cache_ratio_barh_chart(n=30)
    make_cache_ratio_barh_chart(None,30,'desc')