from pymodbus.client import ModbusTcpClient

client = ModbusTcpClient('192.168.95.2', port=502)
client.connect()

print('--- Reading input registers (unit 247) ---')
result = client.read_input_registers(address=0, count=10, device_id=247)
if result.isError():
    print('Error:', result)
else:
    print('Registers:', result.registers)

print('--- Reading holding registers (unit 247) ---')
result2 = client.read_holding_registers(address=0, count=10, device_id=247)
if result2.isError():
    print('Error:', result2)
else:
    print('Registers:', result2.registers)

client.close()
