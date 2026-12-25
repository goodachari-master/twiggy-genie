"""Container entry point; one worker preserves chat locks and the simulator."""
import uvicorn


def main():
    uvicorn.run('backend.app:app', host='0.0.0.0', port=8000,
                proxy_headers=True, forwarded_allow_ips='*')


if __name__ == '__main__':
    main()
