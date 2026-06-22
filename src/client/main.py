from lds02client_mapper import LDS02ClientMapper

def main():
    try:
        client_mapper = LDS02ClientMapper(
            host='192.168.0.31',  # IP Raspberry Pi
            port=9999               # Порт сервера
        )
        client_mapper.run()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()