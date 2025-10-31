import threading
import queue
import time
import random
import statistics
from datetime import datetime, timedelta

class Trade:
    def __init__(self, symbol, price, volume, side, timestamp=None):
        self.symbol = symbol
        self.price = price
        self.volume = volume
        self.side = side
        self.timestamp = timestamp or datetime.now()

    def __repr__(self):
        return f"<Trade {self.side.upper()} {self.symbol} {self.volume}@{self.price:.2f}>"

class MarketData:
    def __init__(self, symbol):
        self.symbol = symbol
        self.prices = []
        self.timestamps = []

    def add_price(self, price):
        self.prices.append(price)
        self.timestamps.append(datetime.now())

    def moving_average(self, window=5):
        if len(self.prices) < window:
            return None
        return statistics.mean(self.prices[-window:])

    def volatility(self, window=10):
        if len(self.prices) < window:
            return 0
        return statistics.pstdev(self.prices[-window:])

class Portfolio:
    def __init__(self):
        self.positions = {}
        self.cash = 100000.0

    def update_position(self, trade):
        pos = self.positions.get(trade.symbol, {"volume": 0, "avg_price": 0.0})
        if trade.side == "buy":
            total_cost = pos["avg_price"] * pos["volume"] + trade.price * trade.volume
            pos["volume"] += trade.volume
            pos["avg_price"] = total_cost / pos["volume"]
            self.cash -= trade.price * trade.volume
        else:
            pos["volume"] -= trade.volume
            self.cash += trade.price * trade.volume
        if pos["volume"] <= 0:
            self.positions.pop(trade.symbol, None)
        else:
            self.positions[trade.symbol] = pos

    def net_worth(self, market_prices):
        total = self.cash
        for sym, pos in self.positions.items():
            total += pos["volume"] * market_prices.get(sym, pos["avg_price"])
        return total

class Strategy:
    def __init__(self, symbol):
        self.symbol = symbol
        self.last_signal = None

    def generate_signal(self, data):
        ma_short = data.moving_average(5)
        ma_long = data.moving_average(15)
        if not ma_short or not ma_long:
            return None
        if ma_short > ma_long and self.last_signal != "buy":
            self.last_signal = "buy"
            return "buy"
        elif ma_short < ma_long and self.last_signal != "sell":
            self.last_signal = "sell"
            return "sell"
        return None

class Broker:
    def __init__(self, portfolio):
        self.portfolio = portfolio
        self.execution_delay = 0.1

    def execute(self, symbol, side, price, volume):
        time.sleep(self.execution_delay)
        trade = Trade(symbol, price, volume, side)
        self.portfolio.update_position(trade)
        return trade

class MarketSimulator(threading.Thread):
    def __init__(self, symbol, output_queue):
        super().__init__(daemon=True)
        self.symbol = symbol
        self.output_queue = output_queue
        self.running = True
        self.price = 100.0

    def run(self):
        while self.running:
            change = random.uniform(-1, 1)
            self.price = max(1, self.price + change)
            self.output_queue.put((self.symbol, self.price))
            time.sleep(random.uniform(0.1, 0.4))

    def stop(self):
        self.running = False

class TradingEngine(threading.Thread):
    def __init__(self, symbol, data_queue, broker, portfolio):
        super().__init__(daemon=True)
        self.symbol = symbol
        self.data_queue = data_queue
        self.market_data = MarketData(symbol)
        self.strategy = Strategy(symbol)
        self.broker = broker
        self.portfolio = portfolio
        self.trades = []
        self.running = True

    def run(self):
        while self.running:
            try:
                symbol, price = self.data_queue.get(timeout=1)
                self.market_data.add_price(price)
                signal = self.strategy.generate_signal(self.market_data)
                if signal == "buy":
                    trade = self.broker.execute(symbol, "buy", price, 10)
                    self.trades.append(trade)
                elif signal == "sell":
                    if symbol in self.portfolio.positions:
                        trade = self.broker.execute(symbol, "sell", price, 10)
                        self.trades.append(trade)
            except queue.Empty:
                continue

    def stop(self):
        self.running = False

class PerformanceMonitor(threading.Thread):
    def __init__(self, portfolio, symbols, price_sources):
        super().__init__(daemon=True)
        self.portfolio = portfolio
        self.symbols = symbols
        self.price_sources = price_sources
        self.running = True
        self.history = []

    def run(self):
        while self.running:
            prices = {s: self.price_sources[s].price for s in self.symbols}
            value = self.portfolio.net_worth(prices)
            self.history.append((datetime.now(), value))
            time.sleep(1)

    def stop(self):
        self.running = False

class DataLogger(threading.Thread):
    def __init__(self, data_sources):
        super().__init__(daemon=True)
        self.data_sources = data_sources
        self.running = True
        self.log = []

    def run(self):
        while self.running:
            snapshot = {}
            for s, sim in self.data_sources.items():
                snapshot[s] = sim.price
            self.log.append((datetime.now(), snapshot))
            time.sleep(0.5)

    def stop(self):
        self.running = False

class RiskManager:
    def __init__(self, portfolio):
        self.portfolio = portfolio
        self.max_position = 1000

    def check_limits(self):
        for sym, pos in self.portfolio.positions.items():
            if abs(pos["volume"]) > self.max_position:
                raise RuntimeError(f"Position limit exceeded for {sym}")

class ReportGenerator:
    def __init__(self, monitor):
        self.monitor = monitor

    def generate(self):
        values = [v for _, v in self.monitor.history]
        if not values:
            return "No data yet."
        change = (values[-1] - values[0]) / values[0] * 100 if values[0] else 0
        avg = statistics.mean(values)
        stdev = statistics.pstdev(values)
        return (
            f"Net Worth Change: {change:.2f}%\n"
            f"Average Value: {avg:.2f}\n"
            f"Volatility: {stdev:.2f}"
        )

def main():
    q = queue.Queue()
    portfolio = Portfolio()
    broker = Broker(portfolio)
    symbols = ["AAPL", "TSLA", "AMZN"]
    simulators = {s: MarketSimulator(s, q) for s in symbols}
    for s in simulators.values():
        s.start()
    engines = [TradingEngine(s, q, broker, portfolio) for s in symbols]
    for e in engines:
        e.start()
    monitor = PerformanceMonitor(portfolio, symbols, simulators)
    logger = DataLogger(simulators)
    monitor.start()
    logger.start()
    risk = RiskManager(portfolio)

    start_time = datetime.now()
    while (datetime.now() - start_time) < timedelta(seconds=20):
        try:
            risk.check_limits()
            time.sleep(1)
        except RuntimeError as e:
            print("Risk breach:", e)
            break

    for sim in simulators.values():
        sim.stop()
    for e in engines:
        e.stop()
    monitor.stop()
    logger.stop()
    time.sleep(1)
    report = ReportGenerator(monitor)
    print(report.generate())
    print("Final Portfolio Value:", portfolio.net_worth({s: simulators[s].price for s in symbols}))
    print("Open Positions:", portfolio.positions)
    print("Cash:", portfolio.cash)

if __name__ == "__main__":
    main()
