import traci

SUMO_CONFIG = "simulation/configs/emergency_intersection.sumocfg"

TLS_ID = "J1"
EMERGENCY_ID = "ambulance_01"

EMERGENCY_DISTANCE = 40.0
PRIORITY_TIMEOUT = 45.0
CLEARANCE_LOOKAHEAD = 100.0

# SUMO speed mode:
# 39 = allow emergency vehicle to pass red light
# even when the intersection is occupied.
EMERGENCY_SPEED_MODE = 39


def activate_emergency_vehicle():
    """Enable emergency vehicle priority behavior."""

    if EMERGENCY_ID not in traci.vehicle.getIDList():
        return

    # Allow the ambulance to ignore red-light/right-of-way
    # restrictions while retaining core movement behavior.
    traci.vehicle.setSpeedMode(
        EMERGENCY_ID,
        EMERGENCY_SPEED_MODE
    )

    # Make emergency vehicle behave as an emergency class.
    try:
        traci.vehicle.setVehicleClass(
            EMERGENCY_ID,
            "emergency"
        )
    except traci.TraCIException:
        pass

    # Emergency speed target.
    max_speed = traci.vehicle.getAllowedSpeed(
        EMERGENCY_ID
    )

    traci.vehicle.setSpeed(
        EMERGENCY_ID,
        max_speed
    )

    # Give the ambulance a blue emergency signal.
    try:
        traci.vehicle.setSignals(
            EMERGENCY_ID,
            1 << 11
        )
    except traci.TraCIException:
        pass

    print("🚑 EMERGENCY VEHICLE OVERRIDE ENABLED")
    print(f"   Speed mode: {EMERGENCY_SPEED_MODE}")
    print(f"   Target speed: {max_speed:.2f} m/s")


def set_emergency_priority():
    """Give the ambulance approach priority."""

    traci.trafficlight.setPhase(
        TLS_ID,
        0
    )

    traci.trafficlight.setPhaseDuration(
        TLS_ID,
        PRIORITY_TIMEOUT
    )

    print("🟢 NORTH-SOUTH GREEN PRIORITY GIVEN")


def clear_emergency_corridor():
    """
    Encourage vehicles ahead of the ambulance to move.
    SUMO safety behavior remains active for surrounding traffic.
    """

    if EMERGENCY_ID not in traci.vehicle.getIDList():
        return

    leader_info = traci.vehicle.getLeader(
        EMERGENCY_ID,
        CLEARANCE_LOOKAHEAD
    )

    if leader_info is None:
        return

    leader_id, gap = leader_info

    if leader_id not in traci.vehicle.getIDList():
        return

    leader_edge = traci.vehicle.getRoadID(
        leader_id
    )

    if leader_edge != "E2":
        return

    leader_max_speed = traci.vehicle.getMaxSpeed(
        leader_id
    )

    traci.vehicle.setSpeed(
        leader_id,
        leader_max_speed
    )


def restore_normal_operation():

    if EMERGENCY_ID in traci.vehicle.getIDList():

        # Restore normal SUMO behavior.
        traci.vehicle.setSpeedMode(
            EMERGENCY_ID,
            31
        )

        traci.vehicle.setSpeed(
            EMERGENCY_ID,
            -1
        )

        try:
            traci.vehicle.setSignals(
                EMERGENCY_ID,
                -1
            )
        except traci.TraCIException:
            pass

    traci.trafficlight.setProgram(
        TLS_ID,
        "0"
    )


traci.start([
    "sumo",
    "-c",
    SUMO_CONFIG
])

print()
print("=" * 65)
print("          EMERGENCY MOBILITY CONTROLLER")
print("=" * 65)
print()

priority_active = False
priority_start_time = None
clearance_message_shown = False

try:

    while traci.simulation.getMinExpectedNumber() > 0:

        traci.simulationStep()

        vehicles = traci.vehicle.getIDList()

        if EMERGENCY_ID not in vehicles:
            continue

        road_id = traci.vehicle.getRoadID(
            EMERGENCY_ID
        )

        lane_id = traci.vehicle.getLaneID(
            EMERGENCY_ID
        )

        lane_position = traci.vehicle.getLanePosition(
            EMERGENCY_ID
        )

        speed = traci.vehicle.getSpeed(
            EMERGENCY_ID
        )

        current_time = traci.simulation.getTime()

        # =========================================================
        # AMBULANCE APPROACHING FROM E2
        # =========================================================

        if road_id == "E2":

            lane_length = traci.lane.getLength(
                lane_id
            )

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
                clearance_message_shown = False

                print()
                print("🚨 EMERGENCY PRIORITY ACTIVATED")
                print(
                    f"Ambulance is "
                    f"{distance:.2f} m from intersection"
                )

                set_emergency_priority()
                activate_emergency_vehicle()

                print()
                print("🚦 EMERGENCY CORRIDOR CLEARANCE ACTIVE")
                print()

                clearance_message_shown = True

            # -----------------------------------------------------
            # KEEP EMERGENCY OVERRIDE ACTIVE
            # -----------------------------------------------------

            if priority_active:

                # Re-apply emergency speed mode continuously.
                traci.vehicle.setSpeedMode(
                    EMERGENCY_ID,
                    EMERGENCY_SPEED_MODE
                )

                allowed_speed = traci.vehicle.getAllowedSpeed(
                    EMERGENCY_ID
                )

                # Do not let the ambulance remain stopped.
                if speed < 0.5:

                    traci.vehicle.setSpeed(
                        EMERGENCY_ID,
                        allowed_speed
                    )

                    print(
                        "🚑 Ambulance stopped - "
                        "forcing emergency movement"
                    )

                clear_emergency_corridor()

        # =========================================================
        # AMBULANCE HAS PASSED THE INTERSECTION
        # =========================================================

        elif road_id == "E1":

            print(
                f"[{current_time:06.1f}s] "
                f"Ambulance on exit edge E1 | "
                f"Speed: {speed:.2f} m/s"
            )

            if priority_active:

                print()
                print("✅ AMBULANCE PASSED INTERSECTION")
                print("🔄 RETURNING TO NORMAL OPERATION")
                print()

                priority_active = False
                priority_start_time = None

                restore_normal_operation()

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
            priority_start_time = None

            restore_normal_operation()

finally:

    print()
    print("=" * 65)
    print("                 SIMULATION FINISHED")
    print("=" * 65)
    print()

    traci.close()
