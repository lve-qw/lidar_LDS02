from lds02client import LDS02Client
from mapper import Mapper

class LDS02ClientMapper:
    def __init__(self, host, port):
        self.client = LDS02Client(host, port)
        self.mapper = Mapper()
        
        # Связываем клиент и маппер
        self.client.set_data_callback(self.mapper.process_scan_data)

    def run(self):
        """Запуск клиента и маппера"""
        try:
            self.client.start()
            self.mapper.run()
        except KeyboardInterrupt:
            print("Interrupted by user")
        finally:
            self.client.stop()