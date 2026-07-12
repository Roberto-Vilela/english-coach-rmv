"""
Voice Interview Test Client

Tests the voice interview WebSocket endpoint.

Usage:
  # Record from microphone and interact (requires microphone)
  python test_voice_client.py --mic

  # Or orchestrate a full test flow:
  python test_voice_client.py
"""

import argparse
import asyncio
import io
import json
import struct
import wave

import httpx
import websockets

API_BASE = "http://127.0.0.1:17400"
WS_BASE = "ws://127.0.0.1:17400"
SAMPLE_RATE = 16000


async def test_text_flow():
    """Test the interview via text API first to verify backend works."""
    print("\n=== Testing Text Interview Flow ===")

    # Start session
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{API_BASE}/api/interview/start",
            json={
                "user_profile": "Software developer 3 years Python FastAPI AWS",
                "job_rules": "Senior Python Developer - FastAPI, PostgreSQL, cloud",
            },
        )
        data = resp.json()
        session_id = data["session_id"]
        print(f"Session: {session_id}")
        print(f"First question: {data['question'][:80]}...")

        # Answer a few questions
        answers = [
            "I build REST APIs with FastAPI and deploy on AWS ECS with Docker.",
            "I use PostgreSQL with asyncpg for connection pooling and performance.",
            "My strengths are clean code architecture and automated testing.",
            "I use pytest with async tests and GitHub Actions for CI/CD.",
        ]

        for i, answer in enumerate(answers):
            resp = await client.post(
                f"{API_BASE}/api/interview/respond",
                json={"session_id": session_id, "user_message": answer},
            )
            data = resp.json()
            print(f"\nTurn {i+2}:")
            print(f"  Response: {data['response'][:100]}...")
            print(f"  Status: {data['status']}")

        # End interview
        resp = await client.post(f"{API_BASE}/api/interview/{session_id}/end")
        data = resp.json()
        print(f"\nInterview ended: {data['total_turns']} turns")

        # Get report
        resp = await client.get(f"{API_BASE}/api/interview/{session_id}/report")
        data = resp.json()
        print(f"\n=== Report ===")
        print(f"Strengths: {data['strengths']}")
        print(f"Weaknesses: {data['weaknesses']}")
        print(f"Grammar: {data['grammar_score']}/10")
        print(f"Clarity: {data['clarity_score']}/10")
        print(f"Alignment: {data['alignment_score']}/10")
        print(f"Feedback: {data['overall_feedback'][:150]}...")

    return session_id


async def test_voice_connection():
    """Test the voice WebSocket endpoint by sending a simulated audio file."""
    print("\n=== Testing Voice WebSocket ===")

    # First create a text session
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{API_BASE}/api/interview/start",
            json={
                "user_profile": "Software developer 3 years Python FastAPI AWS",
                "job_rules": "Senior Python Developer - FastAPI, PostgreSQL, cloud",
            },
        )
        session_id = resp.json()["session_id"]
        print(f"Session: {session_id}")

    # Generate a synthetic audio tone (440Hz sine wave) as test audio
    audio_bytes = _generate_sine_wave(duration_secs=1.0, frequency=440)

    # Connect to voice WebSocket
    uri = f"{WS_BASE}/api/interview/voice/ws?session_id={session_id}"
    print(f"Connecting to {uri}...")

    async with websockets.connect(uri) as ws:
        # Receive session info
        msg = await ws.recv()
        info = json.loads(msg)
        print(f"Session started: {info['type']} - {info['session_id']}")

        # Send audio chunk
        print(f"Sending {len(audio_bytes)} bytes of audio...")
        await ws.send(audio_bytes * 5)  # Send 5 seconds

        # Wait for response
        print("Waiting for response...")
        try:
            while True:
                msg = await asyncio.wait_for(ws.recv(), timeout=15.0)
                if isinstance(msg, bytes):
                    print(f"Received audio: {len(msg)} bytes")
                else:
                    data = json.loads(msg)
                    print(f"Received: type={data.get('type')}, text={str(data.get('text', ''))[:80]}")

                    if data.get("type") == "status" and data.get("status") == "completed":
                        print("Interview completed!")
                        break
        except asyncio.TimeoutError:
            print("Timeout waiting for response")

    print("Voice test complete")


def _generate_sine_wave(duration_secs: float, frequency: float = 440) -> bytes:
    """Generate a test sine wave audio in PCM 16-bit 16kHz mono."""
    num_samples = int(SAMPLE_RATE * duration_secs)
    samples = []
    for i in range(num_samples):
        sample = int(16000 * 0.5 * (1 + struct.pack('>i', 0)))  # silence mostly
        # Actually generate sine
        import math
        sample = int(16000 * 0.3 * math.sin(2 * math.pi * frequency * i / SAMPLE_RATE))
        samples.append(struct.pack('<h', sample))
    return b''.join(samples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test voice interview client")
    parser.add_argument("--voice", action="store_true", help="Run voice WebSocket test")
    parser.add_argument("--text-only", action="store_true", help="Run text flow test only")
    args = parser.parse_args()

    if args.text_only:
        asyncio.run(test_text_flow())
    elif args.voice:
        asyncio.run(test_voice_connection())
    else:
        # Run both
        async def run_all():
            await test_text_flow()
            await test_voice_connection()

        asyncio.run(run_all())
