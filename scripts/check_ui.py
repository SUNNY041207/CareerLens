"""Real browser smoke test. Uses a disposable member database and never touches accounts."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]


def check(url):
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge')
        page=browser.new_page(viewport={'width':1320,'height':900})
        errors=[]
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.set_default_timeout(15000)
        page.goto(url)
        def click(label):
            page.get_by_role('button',name=label,exact=True).first.click()
        page.locator('.pick-main').first.wait_for()
        page.locator('.numbered button').first.wait_for()
        page.screenshot(path=str(ROOT/'data/processed/home.png'))
        click('切换深色')
        page.screenshot(path=str(ROOT/'data/processed/dark.png'),animations='disabled')
        for width in [360,390,768,1024,1320]:
            page.set_viewport_size({'width':width,'height':900})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),width
            if width==390:
                page.screenshot(path=str(ROOT/'data/processed/phone.png'),animations='disabled')
        click('切换浅色')
        page.locator('.numbered button').first.click()
        page.wait_for_function("document.querySelector('.tools strong')?.textContent==='47,774'")
        page.go_back()
        page.locator('.pick-main').first.wait_for()
        click('市场洞察')
        page.get_by_label('分布城市').select_option('深圳')
        page.get_by_label('分布类型').select_option('intern')
        page.get_by_label('提及技能').select_option('Python')
        page.locator('.plots .ranking button').first.wait_for()
        page.screenshot(path=str(ROOT/'data/processed/insights.png'))
        number=page.locator('.overview .stats b').first.inner_text()
        with page.expect_download() as csv:
            click('导出 CSV')
        assert 'Python' in csv.value.path().read_text(encoding='utf-8-sig')
        page.locator('.plots section').nth(1).locator('button').nth(1).click()
        page.locator('.result').first.wait_for()
        assert page.locator('.tools strong').inner_text()=='295'
        page.go_back()
        click('查看岗位')
        page.locator('.result').first.wait_for()
        assert page.locator('.tools strong').inner_text()==number
        page.go_back()
        click('城市对比')
        page.get_by_label('对比技能').select_option('Python')
        page.locator('.city-metrics').first.wait_for()
        assert page.locator('.city-metrics b').first.inner_text()==number
        page.screenshot(path=str(ROOT/'data/processed/compare.png'),animations='disabled')
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({'width':1320,'height':900})
        click('技能聚类')
        page.locator('.bucket').first.wait_for(timeout=45000)
        page.screenshot(path=str(ROOT/'data/processed/analysis-v0.png'),full_page=True,animations='disabled')
        assert page.locator('.scores button').count()==7
        page.locator('.scores button').last.click()
        assert page.locator('.bucket').count()==8
        page.locator('.bucket').last.click()
        click('随机核对')
        assert page.locator('.clusters .example').count()==5
        with page.expect_download() as sheet:
            click('核对表 · K=8')
        assert '证据与备注' in sheet.value.path().read_text(encoding='utf-8-sig')
        page.set_viewport_size({'width':360,'height':844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({'width':1320,'height':900})
        click('薪资分析')
        page.locator('.market .stats b').first.wait_for()
        with page.expect_download() as csv:
            click('导出 CSV')
        assert '中位数' in csv.value.path().read_text(encoding='utf-8-sig')
        click('首页')
        page.get_by_label('首页工作城市').select_option('深圳')
        page.get_by_label('搜索岗位或公司').fill('Agent')
        click('搜索岗位')
        page.locator('.result').first.wait_for()
        click('技能分析')
        page.locator('.report summary').first.click()
        assert page.locator('.report .evidence').first.is_visible()
        click('关闭技能分析')
        click('求职中心')
        click('没有账号？免费注册')
        page.get_by_label('用户名').fill('test-user')
        page.get_by_label('密码').fill('temporary-integration-test')
        click('注册并登录')
        click('数据更新')
        page.get_by_label('来源名称').fill('校企就业中心 · 测试文件')
        page.get_by_label('观测日期').fill('2026-12-21')
        sample='岗位编号,岗位名称,公司名称,工作城市,招聘类型,任职要求\n'
        sample+='J1,湖仓开发实习生,虚构测试企业,深圳市,实习,Python SQL\n'
        sample+='J1,湖仓开发实习生,虚构测试企业,深圳市,实习,Python SQL\n'
        sample+='J2,大模型研究助理,虚构测试企业,广州,校招,LLM\n'
        sample+='J3,测试岗位,,深圳,实习,Java\n'
        page.get_by_label('岗位文件').set_input_files({'name':'示例岗位.csv','mimeType':'text/csv','buffer':sample.encode('utf-8-sig')})
        click('校验并预览')
        page.locator('.summary-grid').wait_for()
        assert page.locator('.summary-grid b').all_text_contents()==['4','2','0','0','1','1']
        page.screenshot(path=str(ROOT/'data/processed/updates.png'),animations='disabled',full_page=True)
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.set_viewport_size({'width':1320,'height':900})
        page.on('dialog',lambda d:d.accept())
        click('确认发布')
        page.get_by_text('已发布 V1',exact=False).wait_for()
        click('首页')
        page.get_by_text('301,548',exact=True).wait_for()
        page.get_by_label('搜索岗位或公司').fill('湖仓开发实习生')
        click('搜索岗位')
        page.locator('.seen').get_by_text('校企就业中心',exact=False).wait_for()
        click('求职中心')
        click('版本历史')
        click('切换至 V0')
        page.get_by_text('当前数据已切换至 V0',exact=False).wait_for()
        click('自动导入')
        page.get_by_label('收件箱来源').fill('校企就业中心')
        click('启用自动导入')
        click('暂停自动导入')
        page.get_by_text('已暂停自动导入',exact=True).wait_for()
        click('在线快照')
        if page.get_by_role('button',name='比较变化').count():
            click('比较变化')
            page.get_by_role('button',name='发布此快照').wait_for()
            page.screenshot(path=str(ROOT/'data/processed/radar.png'),full_page=True,animations='disabled')
            click('发布此快照')
            page.get_by_text('已发布 V2',exact=False).wait_for()
            click('切换至 V0')
            page.get_by_text('当前数据已切换至 V0',exact=False).wait_for()
        click('个人简历')
        page.get_by_label('简历内容').fill('使用 Python 和 LangChain 开发大模型 RAG 智能体，负责搭建检索和评估服务。')
        page.get_by_label('岗位方向').fill('Agent')
        page.get_by_label('意向城市').select_option('深圳')
        page.locator('.desk select').last.select_option('intern')
        click('保存简历与意向')
        page.get_by_text('简历及求职意向已保存到本机。').wait_for()
        page.screenshot(path=str(ROOT/'data/processed/member.png'))
        click('生成推荐报告')
        page.locator('.results details').first.wait_for(timeout=40000)
        page.locator('.results summary').first.click()
        click('收藏')
        page.get_by_text('已加入投递进度').wait_for()
        page.screenshot(path=str(ROOT/'data/processed/report.png'))
        click('查看进度')
        click('更新进度')
        page.get_by_label('投递阶段').select_option('面试')
        page.get_by_placeholder('填写投递渠道、面试安排或复盘').fill('周三面试')
        click('保存进度')
        page.get_by_text('已更新进度').wait_for()
        page.reload()
        page.locator('.avatar').get_by_text('t',exact=True).wait_for()
        click('求职中心')
        assert 'Python' in page.get_by_label('简历内容').input_value()
        click('投递进度')
        page.get_by_text('周三面试').wait_for()
        assert page.locator('.timeline span').count()==2
        click('推荐报告')
        page.locator('button.history').first.click()
        page.locator('.results details').first.wait_for()
        page.set_viewport_size({'width':390,'height':844})
        for label in ['个人简历','推荐报告','投递进度']:
            click(label)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),label
        click('查看岗位')
        page.locator('.detail .big h2').wait_for()
        click('求职中心')
        click('test-user · 退出')
        page.get_by_label('密码').wait_for()
        assert not errors,errors
        page.close()
        browser.close()
        print('Browser flow passed')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as home:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=sock.getsockname()[1]
        url=f'http://127.0.0.1:{port}/'
        proc=subprocess.Popen([sys.executable,'-m','uvicorn','api:app','--port',str(port),'--no-access-log'],
            cwd=ROOT,env={**os.environ,'CAREERLENS_HOME':home})
        try:
            for _ in range(40):
                try:
                    with urllib.request.urlopen(url,timeout=2):
                        break
                except OSError:
                    time.sleep(.25)
            check(url)
        finally:
            proc.terminate()
            proc.wait(timeout=10)

