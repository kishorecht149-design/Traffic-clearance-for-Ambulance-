import os
import traci

CONFIG = "simulation/configs/emergency_intersection.sumocfg"
AMBULANCE = "ambulance_01"

traci.start([
    "sumo",
    "-c", CONFIG,
    "--seed", os.environ.get("SUMO_SEED", "42")
])

print()
print("=" * 60)
print("        BASELINE — NO EMERGENCY PRIORITY")
print("=" * 60)
print()

start_time = None
passed_time = None
last_edge = None

try:
    while traci.simulation.getMinExpectedNumber() > 0:

        traci.simulationStep()

        if AMBULANCE not in traci.vehicle.getIDList():
            continue

        t = traci.simulation.getTime()
        edge = traci.vehicle.getRoadID(AMBULANCE)
        speed = traci.vehicle.getSpeed(AMBULANCE)

        if start_time is None:
            start_time = t
            print(f"[{t:.1f}s] Ambulance entered simulation")

        if edge != last_edge:
            print(
                f"[{t:.1f}s] Ambulance edge={edge} "
                f"speed={speed:.2f} m/s"
            )
            last_edge = edge

        if edge == "E1" and passed_time is None:
            passed_time = t

            print()
            print("🚑 AMBULANCE REACHED EXIT EDGE")
            print(f"⏱ Baseline travel time: {t - start_time:.2f} s")
            print()

finally:
    print()
    print("=" * 60)
    print("              BASELINE FINISHED")
    print("=" * 60)
    print()

    traci.close()
