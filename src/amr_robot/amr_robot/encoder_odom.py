import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist, Quaternion, TransformStamped
from nav_msgs.msg import Odometry
from tf2_ros import TransformBroadcaster

import serial
import math
import time
import tf_transformations


class RobotNode(Node):

    def __init__(self): 
        super().__init__('robot_node')

        # ===== PARAM =====
        self.declare_parameter('port', '/dev/ttyUSB0')
        self.declare_parameter('baudrate', 57600)

        port = self.get_parameter('port').value
        baud = self.get_parameter('baudrate').value

        self.ser = serial.Serial(port, baud, timeout=0.1)

        # ===== ROBOT PARAM =====
        self.wheel_radius = 0.05
        self.wheel_base = 0.30
        self.ticks_per_rev = 1000

        # ===== STATE =====
        self.prev_left = None
        self.prev_right = None

        self.x = 0.0
        self.y = 0.0
        self.theta = 0.0

        self.last_time = self.get_clock().now()

        # ===== ROS =====
        self.create_subscription(Twist, '/cmd_vel', self.cmd_callback, 10)
        self.odom_pub = self.create_publisher(Odometry, '/odom', 10)
        self.tf_broadcaster = TransformBroadcaster(self)

        self.timer = self.create_timer(0.02, self.update)  # 50Hz

    # ===== CMD_VEL → MOTOR =====
    def cmd_callback(self, msg):
        v = msg.linear.x
        w = msg.angular.z

        v_left = v - (w * self.wheel_base / 2.0)
        v_right = v + (w * self.wheel_base / 2.0)

        # PWM mode (khuyên dùng)
        scale = 255
        left = int(max(min(v_left * scale, 255), -255))
        right = int(max(min(v_right * scale, 255), -255))

        cmd = f"o {left} {right}\r"

        try:
            self.ser.write(cmd.encode())
        except Exception as e:
            self.get_logger().error(f"Serial write error: {e}")

    # ===== REQUEST ENCODER =====
    def request_encoder(self):
        try:
            self.ser.write(b'e\r')
        except:
            pass

    # ===== READ ENCODER =====
    def read_encoder(self):
        try:
            line = self.ser.readline().decode('utf-8', errors='ignore').strip()

            if not line:
                return None, None

            parts = line.split()
            if len(parts) != 2:
                return None, None

            return int(parts[0]), int(parts[1])

        except:
            return None, None

    # ===== MAIN LOOP =====
    def update(self):

        # request encoder
        self.request_encoder()
        time.sleep(0.002)

        left, right = self.read_encoder()
        if left is None:
            return

        now = self.get_clock().now()
        dt = (now - self.last_time).nanoseconds / 1e9
        self.last_time = now

        if dt <= 0:
            return

        # init
        if self.prev_left is None:
            self.prev_left = left
            self.prev_right = right
            return

        # delta ticks
        d_left = left - self.prev_left
        d_right = right - self.prev_right

        self.prev_left = left
        self.prev_right = right

        # filter lỗi encoder
        if abs(d_left) > 1000 or abs(d_right) > 1000:
            return

        # distance
        dist_per_tick = 2 * math.pi * self.wheel_radius / self.ticks_per_rev

        dL = d_left * dist_per_tick
        dR = d_right * dist_per_tick

        # velocity
        v = (dR + dL) / 2.0 / dt
        w = (dR - dL) / self.wheel_base / dt

        # pose update
        self.theta += w * dt
        self.theta = math.atan2(math.sin(self.theta), math.cos(self.theta))

        self.x += v * math.cos(self.theta) * dt
        self.y += v * math.sin(self.theta) * dt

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

        odom.twist.twist.linear.x = v
        odom.twist.twist.angular.z = w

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


def main():
    rclpy.init()
    node = RobotNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()
