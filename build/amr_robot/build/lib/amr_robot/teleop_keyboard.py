import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
import sys, select, termios, tty


class TeleopKeyboard(Node):

    def __init__(self):
        super().__init__('teleop_keyboard')

        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.settings = termios.tcgetattr(sys.stdin)

        self.get_logger().info("""
Điều khiển robot:
---------------------------
w: tiến
s: lùi
a: quay trái
d: quay phải
space: dừng
q: thoát
---------------------------
""")

    def get_key(self):
        tty.setraw(sys.stdin.fileno())
        rlist, _, _ = select.select([sys.stdin], [], [], 0.1)
        key = sys.stdin.read(1) if rlist else ''
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, self.settings)
        return key

    def run(self):
        try:
            while rclpy.ok():
                key = self.get_key()
                msg = Twist()

                if key == 'w':
                    msg.linear.x = 0.1
                elif key == 's':
                    msg.linear.x = -0.1
                elif key == 'a':
                    msg.angular.z = 0.3   # 🔥 tăng lên cho dễ quay
                elif key == 'd':
                    msg.angular.z = -0.3
                elif key == ' ':
                    msg.linear.x = 0.0
                    msg.angular.z = 0.0
                elif key == 'q':
                    break

                self.pub.publish(msg)

        except Exception as e:
            self.get_logger().error(str(e))

        finally:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, self.settings)


def main():
    rclpy.init()
    node = TeleopKeyboard()

    # 🔥 chạy vòng điều khiển
    node.run()

    node.destroy_node()
    rclpy.shutdown()