"""
Utility to upload data to Google Cloud Storage.
"""
import os
import argparse
from datetime import datetime
from google.cloud import storage


def upload_to_gcs(local_path, bucket_name, gcs_path=None, make_public=False):
    """
    Upload a file to Google Cloud Storage.
    
    Args:
        local_path: Path to local file
        bucket_name: Name of GCS bucket
        gcs_path: Destination path in GCS (if None, uses local filename)
        make_public: Whether to make the file publicly accessible
    
    Returns:
        GCS URI of uploaded file
    """
    # Initialize GCS client
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    
    # Determine GCS path
    if gcs_path is None:
        gcs_path = f"data/{datetime.now().strftime('%Y%m%d')}/{os.path.basename(local_path)}"
    
    # Upload file
    blob = bucket.blob(gcs_path)
    blob.upload_from_filename(local_path)
    
    # Make public if requested
    if make_public:
        blob.make_public()
    
    gcs_uri = f"gs://{bucket_name}/{gcs_path}"
    print(f"Uploaded {local_path} to {gcs_uri}")
    
    return gcs_uri


def download_from_gcs(gcs_uri, local_path):
    """
    Download a file from Google Cloud Storage.
    
    Args:
        gcs_uri: GCS URI (gs://bucket/path/to/file)
        local_path: Local path to save file
    
    Returns:
        Local path to downloaded file
    """
    # Parse GCS URI
    if not gcs_uri.startswith('gs://'):
        raise ValueError(f"Invalid GCS URI: {gcs_uri}")
    
    path_parts = gcs_uri[5:].split('/', 1)
    bucket_name = path_parts[0]
    gcs_path = path_parts[1] if len(path_parts) > 1 else ''
    
    # Initialize GCS client
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(gcs_path)
    
    # Create directory if needed
    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    
    # Download file
    blob.download_to_filename(local_path)
    print(f"Downloaded {gcs_uri} to {local_path}")
    
    return local_path


def list_gcs_files(bucket_name, prefix=None):
    """
    List files in a GCS bucket.
    
    Args:
        bucket_name: Name of GCS bucket
        prefix: Prefix to filter files (e.g., 'data/')
    
    Returns:
        List of blob names
    """
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    
    blobs = bucket.list_blobs(prefix=prefix)
    file_list = [blob.name for blob in blobs]
    
    print(f"Found {len(file_list)} files in gs://{bucket_name}/{prefix or ''}")
    return file_list


def get_latest_file(bucket_name, prefix=None):
    """
    Get the most recently uploaded file in a GCS bucket.
    
    Args:
        bucket_name: Name of GCS bucket
        prefix: Prefix to filter files
    
    Returns:
        GCS URI of latest file
    """
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    
    blobs = list(bucket.list_blobs(prefix=prefix))
    
    if not blobs:
        return None
    
    # Sort by update time
    latest_blob = max(blobs, key=lambda b: b.updated)
    
    gcs_uri = f"gs://{bucket_name}/{latest_blob.name}"
    print(f"Latest file: {gcs_uri} (updated: {latest_blob.updated})")
    
    return gcs_uri


def main():
    parser = argparse.ArgumentParser(description='Upload/download files to/from GCS')
    parser.add_argument('action', choices=['upload', 'download', 'list', 'latest'],
                        help='Action to perform')
    parser.add_argument('--local-path', type=str,
                        help='Local file path')
    parser.add_argument('--gcs-uri', type=str,
                        help='GCS URI (gs://bucket/path)')
    parser.add_argument('--bucket', type=str,
                        help='GCS bucket name')
    parser.add_argument('--gcs-path', type=str,
                        help='Path within GCS bucket')
    parser.add_argument('--prefix', type=str,
                        help='Prefix for listing files')
    parser.add_argument('--make-public', action='store_true',
                        help='Make uploaded file public')
    
    args = parser.parse_args()
    
    if args.action == 'upload':
        if not args.local_path or not args.bucket:
            parser.error('upload requires --local-path and --bucket')
        upload_to_gcs(args.local_path, args.bucket, args.gcs_path, args.make_public)
    
    elif args.action == 'download':
        if not args.gcs_uri or not args.local_path:
            parser.error('download requires --gcs-uri and --local-path')
        download_from_gcs(args.gcs_uri, args.local_path)
    
    elif args.action == 'list':
        if not args.bucket:
            parser.error('list requires --bucket')
        files = list_gcs_files(args.bucket, args.prefix)
        for f in files:
            print(f"  {f}")
    
    elif args.action == 'latest':
        if not args.bucket:
            parser.error('latest requires --bucket')
        get_latest_file(args.bucket, args.prefix)


if __name__ == '__main__':
    main()

