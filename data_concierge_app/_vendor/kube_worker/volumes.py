from __future__ import annotations

from dataclasses import dataclass

from kubernetes import client


@dataclass(frozen=True)
class PvcVolumeMount:
    claim_name: str
    mount_path: str
    volume_name: str = "pvc-data"
    read_only: bool = False


@dataclass(frozen=True)
class ConfigMapVolumeMount:
    config_map_name: str
    mount_path: str
    volume_name: str = "config-map"
    read_only: bool = True


@dataclass(frozen=True)
class ConfigAssetsInit:
    """Init container that copies config assets from an OCI image into emptyDir."""

    image: str
    mount_path: str
    copy_script: str
    volume_name: str = "config-assets"
    init_container_name: str = "config-assets-init"
    init_mount_path: str | None = None


@dataclass(frozen=True)
class FuseDeviceMount:
    enabled: bool = True
    volume_name: str = "dev-fuse"


def build_pod_volumes(
    *,
    pvc_mounts: list[PvcVolumeMount] | None = None,
    config_map_mounts: list[ConfigMapVolumeMount] | None = None,
    config_assets: ConfigAssetsInit | None = None,
    fuse: FuseDeviceMount | None = None,
) -> tuple[list[client.V1Volume], list[client.V1VolumeMount], list[client.V1Container]]:
    volumes: list[client.V1Volume] = []
    volume_mounts: list[client.V1VolumeMount] = []
    init_containers: list[client.V1Container] = []

    for index, pvc in enumerate(pvc_mounts or []):
        name = pvc.volume_name if len(pvc_mounts or []) == 1 else f"{pvc.volume_name}-{index}"
        volumes.append(
            client.V1Volume(
                name=name,
                persistent_volume_claim=client.V1PersistentVolumeClaimVolumeSource(claim_name=pvc.claim_name),
            )
        )
        volume_mounts.append(client.V1VolumeMount(name=name, mount_path=pvc.mount_path, read_only=pvc.read_only or None))

    for index, cm in enumerate(config_map_mounts or []):
        name = cm.volume_name if len(config_map_mounts or []) == 1 else f"{cm.volume_name}-{index}"
        volumes.append(
            client.V1Volume(
                name=name,
                config_map=client.V1ConfigMapVolumeSource(name=cm.config_map_name),
            )
        )
        volume_mounts.append(client.V1VolumeMount(name=name, mount_path=cm.mount_path, read_only=cm.read_only or None))

    if fuse and fuse.enabled:
        volumes.append(
            client.V1Volume(
                name=fuse.volume_name,
                host_path=client.V1HostPathVolumeSource(path="/dev/fuse", type="CharDevice"),
            )
        )
        volume_mounts.append(client.V1VolumeMount(name=fuse.volume_name, mount_path="/dev/fuse"))

    if config_assets:
        init_mount = config_assets.init_mount_path or config_assets.mount_path
        volumes.append(client.V1Volume(name=config_assets.volume_name, empty_dir=client.V1EmptyDirVolumeSource()))
        volume_mounts.append(
            client.V1VolumeMount(
                name=config_assets.volume_name,
                mount_path=config_assets.mount_path,
                read_only=True,
            )
        )
        init_containers.append(
            client.V1Container(
                name=config_assets.init_container_name,
                image=config_assets.image,
                command=["sh", "-c", config_assets.copy_script],
                volume_mounts=[
                    client.V1VolumeMount(name=config_assets.volume_name, mount_path=init_mount),
                ],
            )
        )

    return volumes, volume_mounts, init_containers
