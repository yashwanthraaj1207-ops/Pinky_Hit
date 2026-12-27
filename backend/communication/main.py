# =============================================
# PINKY HIT - MAIN APPLICATION
# WebSocket Backend Entry Point
# =============================================

import asyncio

from backend.communication.server import load_server_config, main as start_server


# =============================================
# APPLICATION ENTRY POINT
# =============================================

if __name__ == "__main__":

    try:

        config = load_server_config()

        print("\n")
        print("=" * 50)
        print("             WELCOME TO PINKY HIT")
        print("             HAND CRICKET AI")
        print("=" * 50)

        print("\nStarting Python backend...")
        print(f"Environment    : {config['environment']}")
        print(f"WebSocket Host : {config['host']}")
        print(f"WebSocket Port : {config['port']}")
        print(f"Camera Mode    : {config['camera_mode']}")
        print(
            "Allowed Origins: "
            + (
                ", ".join(config["allowed_origins"])
                if config["allowed_origins"]
                else ("(localhost dev defaults)" if config["environment"] != "production" else "(NONE CONFIGURED)")
            )
        )
        print("Health Endpoint: /health")

        asyncio.run(start_server())

    except KeyboardInterrupt:

        print("\n\nPinky Hit server interrupted.")

    except Exception as error:

        print("\nSERVER ERROR:")
        print(error)

        raise

    finally:

        print("\nPINKY HIT SERVER CLOSED.")
        print("=" * 50)
