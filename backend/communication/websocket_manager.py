import json
import websockets

from websockets.exceptions import ConnectionClosed


class WebSocketManager:

    def __init__(self):

        self.clients = set()
        self.server = None
        self.on_message = None
        self.on_disconnect = None

    # -----------------------------------------
    # REGISTER CLIENT
    # -----------------------------------------

    async def register_client(self, websocket):

        self.clients.add(websocket)

        print(f"Client connected. Total clients: {len(self.clients)}")

    # -----------------------------------------
    # UNREGISTER CLIENT
    # -----------------------------------------

    async def unregister_client(self, websocket):

        if websocket in self.clients:
            self.clients.discard(websocket)
            print(f"Client disconnected. Total clients: {len(self.clients)}")

    # -----------------------------------------
    # SEND MESSAGE
    # -----------------------------------------

    async def send_to_client(self, websocket, message):

        try:
            await websocket.send(json.dumps(message))
        except ConnectionClosed:
            await self.unregister_client(websocket)

    # -----------------------------------------
    # BROADCAST MESSAGE
    # -----------------------------------------

    async def broadcast(self, message):

        if not self.clients:
            return

        disconnected = set()
        encoded_message = json.dumps(message)

        for client in list(self.clients):
            try:
                await client.send(encoded_message)
            except ConnectionClosed:
                disconnected.add(client)

        self.clients.difference_update(disconnected)

    # -----------------------------------------
    # HANDLE CLIENT
    # -----------------------------------------

    async def handle_client(self, websocket):

        await self.register_client(websocket)

        try:

            async for message in websocket:

                if not isinstance(message, str):
                    await self.send_to_client(
                        websocket,
                        {
                            "type": "error",
                            "message": "Messages must be JSON text."
                        }
                    )
                    continue

                try:

                    data = json.loads(message)

                    if not isinstance(data, dict):
                        raise ValueError("Message must be a JSON object.")

                    msg_type = data.get("type", "<missing>")
                    if msg_type not in ("camera_frame", "calibration_frame"):
                        print(f"Received message type: {msg_type}")

                    if self.on_message is not None:
                        await self.on_message(websocket, data)

                except json.JSONDecodeError:

                    await self.send_to_client(
                        websocket,
                        {
                            "type": "error",
                            "message": "Invalid JSON."
                        }
                    )

                except ValueError as error:

                    await self.send_to_client(
                        websocket,
                        {
                            "type": "error",
                            "message": str(error)
                        }
                    )

                except Exception as error:

                    print("Client message error:", repr(error))

                    await self.send_to_client(
                        websocket,
                        {
                            "type": "error",
                            "message": "An internal server error occurred."
                        }
                    )

        except ConnectionClosed:

            pass

        finally:

            if self.on_disconnect is not None:
                try:
                    await self.on_disconnect(websocket)
                except Exception as error:
                    print("Disconnect handler error:", repr(error))

            await self.unregister_client(websocket)

    # -----------------------------------------
    # START SERVER
    # -----------------------------------------

    async def start_server(
        self,
        host="0.0.0.0",
        port=8765,
        on_message=None,
        on_disconnect=None,
        process_request=None,
        create_connection=None,
        max_size=2 * 1024 * 1024,
        ping_interval=20,
        ping_timeout=20
    ):

        self.on_message = on_message
        self.on_disconnect = on_disconnect

        serve_kwargs = {
            "max_size": max_size,
            "ping_interval": ping_interval,
            "ping_timeout": ping_timeout
        }
        if process_request is not None:
            serve_kwargs["process_request"] = process_request
        if create_connection is not None:
            serve_kwargs["create_connection"] = create_connection

        self.server = await websockets.serve(
            self.handle_client,
            host,
            port,
            **serve_kwargs
        )

        print(f"WebSocket server running at ws://{host}:{port}")

        await self.server.wait_closed()

    # -----------------------------------------
    # STOP SERVER
    # -----------------------------------------

    async def stop_server(self):

        if self.server is not None:

            server = self.server
            self.server = None

            server.close()
            await server.wait_closed()

            print("WebSocket server stopped.")
