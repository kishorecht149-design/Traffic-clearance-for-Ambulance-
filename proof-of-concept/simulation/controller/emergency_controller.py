import os
import traci

SUMO_CONFIG = "simulation/configs/emergency_intersection.sumocfg"

TLS_ID = "J1"
EMERGENCY_ID = "ambulance_01"

EMERGENCY_DISTANCE = 30.0
EMERGENCY_PHASE = 2
PRIORITY_TIMEOUT = 35.0

# Once the ambulance has travelled this far onto E1,
# the intersection has been successfully cleared.
EXIT_CLEAR_DISTANCE = 12.0


def activate_emergency_priority():
    """Give the ambulance approach immediate signal priority."""
    traci.trafficlight.setPhase(TLS_ID, EMERGENCY_PHASE)
    traci.trafficlight.setPhaseDuration(
        TLS_ID,
        PRIORITY_TIMEOUT
    )

    print("🟢 NORTH-SOUTH GREEN PRIORITY GIVEN")


def restore_normal_operation():
    """Return the traffic light to its normal program."""
    try:
        traci.trafficlight.setProgram(TLS_ID, "0")
    except traci.TraCIException:
        pass


traci.start([
    "sumo",
    "-c",
    SUMO_CONFIG,
    "--seed",
    os.environ.get("SUMO_SEED", "42")
])

print()
print("=" * 64)
print("              EMERGENCY MOBILITY CONTROLLER")
print("=" * 64)
print()

priority_active = False
priority_start_time = None
intersection_cleared = False

try:

    while traci.simulation.getMinExpectedNumber() > 0:

        traci.simulationStep()

        vehicles = traci.vehicle.getIDList()

        if EMERGENCY_ID not in vehicles:
            continue

        road_id = traci.vehicle.getRoadID(EMERGENCY_ID)
        lane_id = traci.vehicle.getLaneID(EMERGENCY_ID)
        lane_position = traci.vehicle.getLanePosition(
            EMERGENCY_ID
        )
        speed = traci.vehicle.getSpeed(
            EMERGENCY_ID
        )

        current_time = traci.simulation.getTime()

        # =========================================================
        # AMBULANCE APPROACHING INTERSECTION
        # =========================================================

        if road_id == "E2":

            lane_length = traci.lane.getLength(lane_id)

            distance = max(
                0.0,
                lane_length - lane_position
            )

            print(
                f"[{current_time:06.1f}s] "
                f"Ambulance | E2 | "
                f"Distance: {distance:.2f} m | "
                f"Speed: {speed:.2f} m/s"
            )

            # -----------------------------------------------------
            # ACTIVATE EMERGENCY PRIORITY
            # -----------------------------------------------------

            if (
                distance <= EMERGENCY_DISTANCE
                and not priority_active
            ):

                priority_active = True
                priority_start_time = current_time

                print()
                print("🚨 EMERGENCY PRIORITY ACTIVATED")
                print(
                    f"Ambulance is {distance:.2f} m "
                    f"from intersection"
                )

                activate_emergency_priority()

                print("🚦 EMERGENCY CORRIDOR ACTIVE")
                print()

        # =========================================================
        # AMBULANCE HAS ENTERED EXIT EDGE
        # =========================================================

        elif road_id == "E1":

            print(
                f"[{current_time:06.1f}s] "
                f"Ambulance | E1 | "
                f"Position: {lane_position:.2f} m | "
                f"Speed: {speed:.2f} m/s"
            )

            # Keep emergency vehicle moving normally through
            # the short exit edge.
            try:
                traci.vehicle.setSpeedMode(
                    EMERGENCY_ID,
                    31
                )

                traci.vehicle.setSpeed(
                    EMERGENCY_ID,
                    traci.vehicle.getMaxSpeed(EMERGENCY_ID)
                )
            except traci.TraCIException:
                pass

            # -----------------------------------------------------
            # INTERSECTION SUCCESSFULLY CLEARED
            # -----------------------------------------------------

            if (
                priority_active
                and not intersection_cleared
                and lane_position >= EXIT_CLEAR_DISTANCE
            ):

                intersection_cleared = True

                print()
                print("✅ AMBULANCE PASSED INTERSECTION")
                print("🚑 EMERGENCY CORRIDOR CLEARED")
                print("🔄 RETURNING TO NORMAL OPERATION")
                print()

                priority_active = False

                restore_normal_operation()

                # Remove the ambulance after it has physically
                # cleared the intersection. This prevents the
                # dead-end E1 edge from creating an artificial
                # post-intersection waiting state.
                try:
                    traci.vehicle.remove(
                        EMERGENCY_ID,
                        reason=traci.constants.REMOVE_ARRIVED
                    )
                except traci.TraCIException:
                    try:
                        traci.vehicle.remove(
                            EMERGENCY_ID
                        )
                    except traci.TraCIException:
                        pass

                print("🚑 Ambulance removed after successful clearance")

        # =========================================================
        # SAFETY TIMEOUT
        # =========================================================

        if (
            priority_active
            and priority_start_time is not None
            and (
                current_time - priority_start_time
                > PRIORITY_TIMEOUT
            )
        ):

            print()
            print("⚠️ EMERGENCY PRIORITY TIMEOUT")
            print("🔄 RETURNING TO NORMAL OPERATION")
            print()

            priority_active = False
            restore_normal_operation()

finally:

    print()
    print("=" * 64)
    print("              SIMULATION FINISHED")
    print("=" * 64)
    print()

    try:
        traci.close()
    except Exception:
        pass
