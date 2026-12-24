import re,sys
sys.path.insert(0,'.')
import news,money
from news import clean
urls=[('https://www.federalreserve.gov/monetarypolicy/openmarket.htm','federalreserve.gov',r'2026',1200),
('https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm','federalreserve.gov',r'fomcprojtabl',0),
('https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20261209.htm','federalreserve.gov',r'Federal funds rate',900),
('https://www.businessworld.in/article/fpis-pump-record-rs-1-56-lakh-crore-into-equities-in-nov-639744','businessworld.in',r'1,56,489|35,861',400),
('https://www.millenniumpost.in/business/fpis-pull-out-rs-34843-cr-from-equities-in-oct-681757','millenniumpost.in',r'29,631',400),
('https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins-86','investor.gov',r'(?i)prices of fixed.rate bonds fall|bond prices',500),
('https://www.bis.org/publ/work1081.htm','bis.org',r'(?i)capital outflows|US term premium',900),
('https://www.imf.org/en/blogs/articles/2021/04/05/how-rising-interest-rates-could-affect-emerging-markets','imf.org',r'(?i)portfolio capital outflows|outflows',600),
('https://www.gold.org/goldhub/research/investment-update-rates-pose-risks-also-unlock-opportunities-gold','gold.org',r'(?i)opportunity cost|headwind|does not always',500),
('https://www.fpi.nsdl.co.in/web/Reports/Yearwise.aspx?RptType=6','nsdl.co.in',r'December|November',700),
('https://www.cdslindia.com/Publications/FIIDailyData.aspx','cdslindia.com',r'(?i)equity',500),
('https://www.rbi.org.in/scripts/PublicationsView.aspx?id=24131','rbi.org.in',r'(?i)exchange rate',500)]
for u,d,pat,n in urls:
    print('##',u)
    try:
        print('allowed',news.allowed(u,d))
        if not news.allowed(u,d): continue
        url,body,cs=news.get(u,d,'text/html'); h=body.decode('utf-8','replace')
        if n==0: print(sorted(set(re.findall(r'fomcprojtabl\d{8}\.htm',h)))[-4:]); continue
        t=clean(h.replace('</td>',' | ').replace('</th>',' | ').replace('</tr>',' // ')); hits=[m.start() for m in re.finditer(pat,t)][:3]
        print(len(t),news.page_text(h)[1],hits)
        for i in hits[:2]: print('   >>',t[max(0,i-200):i+n])
    except Exception as e: print('ERR',type(e).__name__,str(e)[:150])
