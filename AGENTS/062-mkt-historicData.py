'''
From IBKR Tutorial series on TWS API

#6 Downloading historical data



'''


from ibapi.client import *
from ibapi.wrapper import *

import time
import threading
import datetime



class TestApp(EClient, EWrapper):
    def __init__(self):
        EClient.__init__(self,self)

    def nextValidId(self, orderId):
        self.orderId = orderId
    
    def nextId(self):
        self.orderId += 1
        return self.orderId
    

    def error(self, reqId, errorCode, errorString, advancedOrderReject="", *args):
        print(f"reqID: {reqId}, errorCode: {errorCode}, errorString: {errorString}, orderReject: {advancedOrderReject}")

    def headTimestamp(self, reqId, headTimeStamp):
        print(headTimeStamp)
        print(datetime.datetime.fromtimestamp(int(headTimeStamp)))
        self.cancelHeadTimeStamp(reqId)
        
    def historicalData(self, reqId, bar):
        print(reqId, bar)

    def historicalDataEnd(self, reqId, start, end):
        print(f"Historical Data ended for {reqId}, {start}, {end}")
        self.cancelHistoricalData(reqId)
    

app = TestApp()
app.connect("127.0.0.1", 7497, 0) #localhost 7497 is tws paper
threading.Thread(target=app.run).start()
time.sleep(1)

mycontract = Contract()
#Stock
mycontract.symbol = "AAPL"
mycontract.secType = "STK"
mycontract.currency = "USD"
mycontract.exchange = "SMART"
mycontract.primaryExchange = "NASDAQ"



#app.reqHeadTimeStamp(app.nextId(), mycontract, "TRADES", 1, 2 )

# ID, contract, end date, how far back, bar size, "TRADES", ...
app.reqHistoricalData(app.nextId(), mycontract, "20240523 16:00:00 US/Eastern", "1 D", "5 mins", "TRADES", 1, 1, False, [])