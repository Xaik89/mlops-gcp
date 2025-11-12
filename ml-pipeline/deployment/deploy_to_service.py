"""
Script to trigger ML service to reload model from MLFlow registry.
"""
import argparse
import requests
import time


def trigger_model_reload(service_url: str, timeout: int = 30) -> bool:
    """
    Trigger ML service to reload model.
    
    Args:
        service_url: URL of ML service
        timeout: Request timeout in seconds
    
    Returns:
        True if reload successful
    """
    try:
        print(f"Triggering model reload at {service_url}...")
        
        response = requests.post(
            f"{service_url}/model/reload",
            timeout=timeout
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✓ Model reloaded successfully")
            print(f"  Model info: {result.get('model_info', {})}")
            return True
        else:
            print(f"✗ Failed to reload model: {response.status_code}")
            print(f"  Response: {response.text}")
            return False
    
    except requests.exceptions.Timeout:
        print(f"✗ Request timed out after {timeout} seconds")
        return False
    except requests.exceptions.ConnectionError:
        print(f"✗ Could not connect to service at {service_url}")
        return False
    except Exception as e:
        print(f"✗ Error triggering reload: {e}")
        return False


def check_service_health(service_url: str) -> bool:
    """
    Check if ML service is healthy.
    
    Args:
        service_url: URL of ML service
    
    Returns:
        True if service is healthy
    """
    try:
        response = requests.get(f"{service_url}/health", timeout=10)
        
        if response.status_code == 200:
            health = response.json()
            print(f"Service health: {health}")
            return health.get('status') == 'ok'
        else:
            print(f"Health check failed: {response.status_code}")
            return False
    
    except Exception as e:
        print(f"Health check error: {e}")
        return False


def wait_for_service(service_url: str, max_retries: int = 5, delay: int = 5) -> bool:
    """
    Wait for ML service to be available.
    
    Args:
        service_url: URL of ML service
        max_retries: Maximum number of retries
        delay: Delay between retries in seconds
    
    Returns:
        True if service became available
    """
    print(f"Waiting for service to be available at {service_url}...")
    
    for i in range(max_retries):
        if check_service_health(service_url):
            print("✓ Service is available")
            return True
        
        if i < max_retries - 1:
            print(f"Service not ready, retrying in {delay} seconds... ({i+1}/{max_retries})")
            time.sleep(delay)
    
    print("✗ Service did not become available")
    return False


def main():
    parser = argparse.ArgumentParser(description='Deploy model to ML service')
    parser.add_argument('--service-url', type=str, default='http://localhost:8080',
                        help='ML service URL')
    parser.add_argument('--wait', action='store_true',
                        help='Wait for service to be available')
    parser.add_argument('--max-retries', type=int, default=5,
                        help='Maximum number of retries when waiting')
    parser.add_argument('--delay', type=int, default=5,
                        help='Delay between retries in seconds')
    
    args = parser.parse_args()
    
    print("="*60)
    print("MODEL DEPLOYMENT TO SERVICE")
    print("="*60)
    
    # Wait for service if requested
    if args.wait:
        if not wait_for_service(args.service_url, args.max_retries, args.delay):
            print("\n✗ Deployment failed: service not available")
            exit(1)
    else:
        # Just check health once
        if not check_service_health(args.service_url):
            print("\n✗ Deployment failed: service not healthy")
            exit(1)
    
    # Trigger reload
    print()
    if trigger_model_reload(args.service_url):
        print("\n✓ Deployment completed successfully")
    else:
        print("\n✗ Deployment failed")
        exit(1)


if __name__ == '__main__':
    main()

