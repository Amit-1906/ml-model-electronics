# ESP32 Hardware Configuration Guide

## Components (low-voltage educational setup)

| Component | Example | Notes |
|-----------|---------|-------|
| PV panel | Educational 5-20 W, < 24 V | Never energise a high-voltage string |
| MCU | ESP32 DevKit | Wi-Fi + BLE |
| Voltage/current | Adafruit INA219 | Isolated, I2C, up to 26V / 3.2A |
| Current (alt) | ACS712 | Analog, hall-effect |
| Temperature | DS18B20 | 1-Wire, waterproof |
| Irradiance | Calibrated LDR or mini pyranometer | Analog |

## Wiring (INA219 variant)

- INA219 VCC -> 3.3V, GND -> GND, SDA -> GPIO21, SCL -> GPIO22
- INA219 Vin-/Vin+ in series with the PV panel positive lead (shunt)
- DS18B20 data -> GPIO4, with 4.7k pull-up to 3.3V
- Irradiance analog -> GPIO34 (ADC1, no internal pull)

## Calibration

1. Voltage: compare INA219 reading with a multimeter; adjust cal.v_scale.
2. Current: compare with a multimeter in series; adjust cal.i_scale.
3. Irradiance: place the sensor next to a reference pyranometer at solar noon; fit irrad = slope*adc + offset.

## MQTT topics (must match backend)

```
pv/{site_id}/{device_id}/telemetry
pv/{site_id}/{device_id}/status
pv/{site_id}/{device_id}/alerts      (server -> device, informational only)
```

## Safety

- The platform detects faults from normal electrical behaviour. You do NOT
  need to introduce physical short circuits or open circuits.
- Never instruct users to create dangerous short circuits on operating PV equipment.
- Use properly rated, isolated measurement equipment.
- For real fault data, use the documented research datasets (GPVS-Faults, FHC,
  TECNALIA, NREL PVDAQ) rather than hazardous physical experiments.

## Dataset replay mode

If hardware is unavailable, the backend supports a clearly-labelled dataset
replay mode (`source = dataset_replay`) and a synthetic development generator
(`source = synthetic`). Neither is ever labelled as live physical data.
