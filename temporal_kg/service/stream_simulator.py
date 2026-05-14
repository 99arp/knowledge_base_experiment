from __future__ import annotations


class StreamSimulator:
    def __init__(self, batches: list[dict[str, float]] | None = None, start_time: float = 0.0):
        self.batches = batches or [
            {
                "distance_robot_human": 2.2,
                "speed_robot": 0.30,
                "distance_robot_obstacle": 1.20,
                "force_gripper": 12.0,
                "battery_robot": 0.55,
                "temperature_robot": 58.0,
                "emergency_stop": 0.0,
            },
            {
                "distance_robot_human": 1.4,
                "speed_robot": 0.35,
                "distance_robot_obstacle": 0.90,
                "force_gripper": 14.0,
                "battery_robot": 0.48,
                "temperature_robot": 62.0,
                "emergency_stop": 0.0,
            },
            {
                "distance_robot_human": 1.2,
                "speed_robot": 0.15,
                "distance_robot_obstacle": 0.70,
                "force_gripper": 18.0,
                "battery_robot": 0.22,
                "temperature_robot": 71.0,
                "emergency_stop": 0.0,
            },
            {
                "distance_robot_human": 2.0,
                "speed_robot": 0.10,
                "distance_robot_obstacle": 0.60,
                "force_gripper": 24.0,
                "battery_robot": 0.20,
                "temperature_robot": 74.0,
                "emergency_stop": 0.0,
            },
            {
                "distance_robot_human": 2.0,
                "speed_robot": 0.50,
                "distance_robot_obstacle": 0.65,
                "force_gripper": 19.0,
                "battery_robot": 0.19,
                "temperature_robot": 76.0,
                "emergency_stop": 0.0,
            },
            {
                "distance_robot_human": 2.1,
                "speed_robot": 0.30,
                "distance_robot_obstacle": 0.95,
                "force_gripper": 17.0,
                "battery_robot": 0.18,
                "temperature_robot": 68.0,
                "emergency_stop": 1.0,
            },
            {
                "distance_robot_human": 1.3,
                "speed_robot": 0.45,
                "distance_robot_obstacle": 1.10,
                "force_gripper": 16.0,
                "battery_robot": 0.27,
                "temperature_robot": 66.0,
                "emergency_stop": 0.0,
            },
            {
                "distance_robot_human": 1.2,
                "speed_robot": 0.15,
                "distance_robot_obstacle": 1.00,
                "force_gripper": 15.0,
                "battery_robot": 0.30,
                "temperature_robot": 65.0,
                "emergency_stop": 0.0,
            },
            {
                "distance_robot_human": 2.0,
                "speed_robot": 0.10,
                "distance_robot_obstacle": 1.20,
                "force_gripper": 14.0,
                "battery_robot": 0.32,
                "temperature_robot": 63.0,
                "emergency_stop": 0.0,
            },
            {
                "distance_robot_human": 2.2,
                "speed_robot": 0.25,
                "distance_robot_obstacle": 1.30,
                "force_gripper": 12.0,
                "battery_robot": 0.35,
                "temperature_robot": 60.0,
                "emergency_stop": 0.0,
            },
        ]
        self.start_time = start_time
        self.index = 0

    def next_batch(self) -> dict[str, tuple[float, float]]:
        if self.index < len(self.batches):
            values = self.batches[self.index]
        else:
            values = {
                "distance_robot_human": 2.0,
                "speed_robot": 0.3,
                "distance_robot_obstacle": 1.2,
                "force_gripper": 12.0,
                "battery_robot": 0.4,
                "temperature_robot": 58.0,
                "emergency_stop": 0.0,
            }

        timestamp = self.start_time + float(self.index)
        self.index += 1
        return {
            signal_name: (timestamp, float(value))
            for signal_name, value in values.items()
        }
