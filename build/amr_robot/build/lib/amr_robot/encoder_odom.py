import rclpy
from rclpy.node import Node

from geometry_msgs.msg import Twist, Quaternion, TransformStamped
from nav_msgs.msg import Odometry
from tf2_ros import TransformBroadcaster

import serial
import math
import tf_transformations
import csv

# ===== ROBOT PARAM =====
WHEEL_RADIUS = 0.0475
WHEEL_BASE = 0.285
TICKS_PER_REV = 8400


class RobotNode(Node):

    def __init__(self):
        super().__init__('robot_node')

        # ===== PARAM =====
        self.declare_parameter('port', '/dev/esp32')   # 🔥 dùng symlink
        self.declare_parameter('baud', 115200)

        port = self.get_parameter('port').value
        baud = self.get_parameter('baud').value

        self.ser = serial.Serial(port, baud, timeout=0.05)
        self.get_logger().info(f"Connected {port}")

        # ===== ROS =====
        self.create_subscription(Twist, '/cmd_vel', self.cmd_callback, 10)
        self.odom_pub = self.create_publisher(Odometry, '/odom', 10)
        self.tf_broadcaster = TransformBroadcaster(self)

        # ===== STATE =====
        self.prev_left = None
        self.prev_right = None

        self.x = 0.0
        self.y = 0.0
        self.theta = 0.0

        self.last_time = self.get_clock().now()
        self.last_cmd_time = self.get_clock().now()

        # ===== LOG =====
        self.is_logging = False
        self.csv_file = None
        self.csv_writer = None
        self.file_index = 0

        self.total_time = 0.0
        self.total_distance = 0.0

        # ===== STOP DETECT =====
        self.stop_counter = 0
        self.STOP_THRESHOLD = 0.01
        self.STOP_COUNT_MAX = 10

        # ===== TIMER =====
        self.create_timer(0.02, self.loop)  # 50Hz

    # =========================
    # CMD_VEL → MOTOR
    # =========================
    def cmd_callback(self, msg):
        self.last_cmd_time = self.get_clock().now()

        v = msg.linear.x
        w = msg.angular.z

        # diff drive
        v_left  = v - (w * WHEEL_BASE / 2.0)
        v_right = v + (w * WHEEL_BASE / 2.0)

        # m/s → rad/s
        w_left  = v_left / WHEEL_RADIUS
        w_right = v_right / WHEEL_RADIUS

        # rad/s → ticks/s
        ticks_per_rad = TICKS_PER_REV / (2 * math.pi)

        left_ticks  = int(w_left  * ticks_per_rad)
        right_ticks = int(w_right * ticks_per_rad)

        cmd = f"m {left_ticks} {right_ticks}\r"

        try:
            self.ser.write(cmd.encode())
        except Exception as e:
            self.get_logger().error(f"Write error: {e}")

    # =========================
    # MAIN LOOP
    # =========================
    def loop(self):

        now = self.get_clock().now()

        # ===== WATCHDOG =====
        dt_cmd = (now - self.last_cmd_time).nanoseconds / 1e9
        if dt_cmd > 0.5:
            self.ser.write(b"m 0 0\r")

        # ===== REQUEST ENCODER =====
        self.ser.write(b"e\r")

        try:
            line = self.ser.readline().decode().strip()
        except:
            return

        if not line:
            return

        parts = line.split()
        if len(parts) != 2:
            return

        try:
            left = int(parts[0])
            right = int(parts[1])
        except:
            return

        # ===== INIT =====
        if self.prev_left is None:
            self.prev_left = left
            self.prev_right = right
            self.last_time = now
            return

        # ===== DELTA =====
        d_left = left - self.prev_left
        d_right = right - self.prev_right

        self.prev_left = left
        self.prev_right = right

        # ===== TIME =====
        dt = (now - self.last_time).nanoseconds / 1e9
        self.last_time = now

        if dt <= 0.0 or dt > 0.1:
            return

        self.total_time += dt

        # ===== DISTANCE =====
        dist_left  = (2 * math.pi * WHEEL_RADIUS) * (d_left / TICKS_PER_REV)
        dist_right = (2 * math.pi * WHEEL_RADIUS) * (d_right / TICKS_PER_REV)

        d_center = (dist_left + dist_right) / 2.0
        d_theta  = (dist_right - dist_left) / WHEEL_BASE

        self.total_distance += d_center

        # ===== POSE UPDATE =====
        dx = d_center * math.cos(self.theta + d_theta / 2.0)
        dy = d_center * math.sin(self.theta + d_theta / 2.0)

        self.x += dx
        self.y += dy
        self.theta += d_theta
        self.theta = math.atan2(math.sin(self.theta), math.cos(self.theta))

        # ===== VELOCITY =====
        vx = d_center / dt
        vth = d_theta / dt

        # ===== LOG DETECT =====
        if abs(vx) > self.STOP_THRESHOLD:
            self.stop_counter = 0
            if not self.is_logging:
                self.start_logging()
        else:
            self.stop_counter += 1
            if self.stop_counter > self.STOP_COUNT_MAX:
                if self.is_logging:
                    self.stop_logging()

        # ===== CSV LOG =====
        if self.is_logging:
            self.csv_writer.writerow([
                round(self.total_time, 4),
                round(dt, 4),
                round(self.x, 4),
                round(self.y, 4),
                round(self.theta, 4),
                round(vx, 4),
                round(self.total_distance, 4)
            ])

        # ===== ODOM =====
        odom = Odometry()
        odom.header.stamp = now.to_msg()
        odom.header.frame_id = "odom"
        odom.child_frame_id = "base_link"

        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y

        q = tf_transformations.quaternion_from_euler(0, 0, self.theta)

        odom.pose.pose.orientation = Quaternion(
            x=q[0], y=q[1], z=q[2], w=q[3]
        )

        odom.twist.twist.linear.x = vx
        odom.twist.twist.angular.z = vth

        self.odom_pub.publish(odom)

        # ===== TF =====
        t = TransformStamped()
        t.header.stamp = now.to_msg()
        t.header.frame_id = "odom"
        t.child_frame_id = "base_link"

        t.transform.translation.x = self.x
        t.transform.translation.y = self.y
        t.transform.translation.z = 0.0

        t.transform.rotation = Quaternion(
            x=q[0], y=q[1], z=q[2], w=q[3]
        )

        self.tf_broadcaster.sendTransform(t)

    # =========================
    # LOG
    # =========================
    def start_logging(self):
        self.file_index += 1
        filename = f"odom_run_{self.file_index}.csv"

        self.csv_file = open(filename, "w", newline="")
        self.csv_writer = csv.writer(self.csv_file)

        self.csv_writer.writerow(["time", "dt", "x", "y", "theta", "vx", "distance"])

        self.total_time = 0.0
        self.total_distance = 0.0

        self.is_logging = True
        self.get_logger().info(f"[LOG START] {filename}")

    def stop_logging(self):
        if self.csv_file:
            self.csv_file.close()
            self.csv_file = None

        self.is_logging = False
        self.get_logger().info("[LOG STOP]")

    def destroy_node(self):
        if self.csv_file:
            self.csv_file.close()
        super().destroy_node()


def main():
    rclpy.init()
    node = RobotNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()