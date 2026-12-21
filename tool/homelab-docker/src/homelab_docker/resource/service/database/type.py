import dataclasses
import typing
from pathlib import PosixPath

import pulumi
import pulumi_random as random
from homelab_extract import GlobalExtract
from homelab_extract.container import ContainerExtract
from homelab_extract.container.volume import ContainerExtractVolumeSource
from homelab_extract.host import HostExtract
from homelab_extract.service import ServiceExtract
from homelab_pydantic import DatabaseType, RelativePath
from homelab_secret.model.password import SecretPasswordModel
from pulumi import ComponentResource, ResourceOptions
from pydantic import PositiveInt

from ....config.docker.database import DatabaseConfig, DatabaseTypeEnvConfig
from ....extract import ExtractorArgs
from ....model.docker.container import ContainerModel, ContainerModelBuildArgs
from ....model.docker.container.database.source import ContainerDatabaseSourceModel
from ....model.docker.container.image import ContainerImageModelConfig
from ....model.docker.container.user import ContainerUserConfig
from ....model.docker.container.volume import (
    ContainerVolumeConfig,
    ContainerVolumeFullConfig,
    ContainerVolumesConfig,
)
from ....model.docker.container.volume_path import ContainerVolumePath
from ....model.file import FilePermissionModel
from ....model.service.database import ServiceDatabaseConfigModel, ServiceDatabaseModel
from ...file import FileResource

if typing.TYPE_CHECKING:
    from ....extract import ExtractorArgs


@dataclasses.dataclass
class DatabaseContainerArgs:
    name: str
    model: ContainerModel
    option: ContainerModelBuildArgs


class ServiceDatabaseTypeResource(ComponentResource):
    def __init__(
        self,
        type_: DatabaseType,
        model: ServiceDatabaseModel,
        *,
        opts: ResourceOptions,
        database_config: DatabaseConfig,
        extractor_args: ExtractorArgs,
        name: str | None,
    ) -> None:
        self.type = type_
        self.config = database_config.root[self.type]
        self.model = model
        self.name = name

        super().__init__(type_, self.short_name, None, opts)
        self.child_opts = ResourceOptions(parent=self)

        self.service_name = extractor_args.service.name()
        self.username = self.service_name
        self.password = SecretPasswordModel(special=False).build_resource(
            self.short_name,
            opts=self.child_opts,
            resource=None,
            plain_args=extractor_args.plain_args,
        )
        self.database = self.service_name

        self.superuser_password: random.RandomPassword | None = None
        superuser_password_env = {}
        if self.config.env.superuser_password:
            self.superuser_password = SecretPasswordModel(special=False).build_resource(
                f"superuser-{self.short_name}",
                opts=self.child_opts,
                resource=None,
                plain_args=extractor_args.plain_args,
            )
            superuser_password_env[self.config.env.superuser_password] = (
                self.superuser_password.result
            )

        type_user = self.config.get_user(extractor_args.host_model.users)

        self.scripts = [
            FileResource(
                self.prefix + script.path,
                opts=self.child_opts,
                volume_path=ContainerVolumePath(
                    volume=self.full_name_initdb,
                    path=RelativePath(PosixPath(f"{i:02}-{script.path}")),
                ),
                content=script.content,
                permission=FilePermissionModel(
                    mode=FilePermissionModel.EXECUTABLE_MODE,
                    owner=type_user,
                ),
                extractor_args=extractor_args,
            )
            for i, script in enumerate(self.config.scripts + model.scripts)
        ]

        self.containers: dict[PositiveInt, DatabaseContainerArgs] = {}

        self.versions: list[PositiveInt] = self.config.get_versions(self.model)
        for version in self.versions:
            full_name = self.get_full_name_version(version)
            container_model = self.config.container
            if image_container_model := self.config.images[self.model.image][
                version
            ].container:
                container_model = container_model.model_merge(image_container_model)

            option = ContainerModelBuildArgs(
                envs={self.config.env.password: self.password.result}
                | superuser_password_env,
                files=self.scripts,
            )

            envs: dict[str, GlobalExtract | None] = {
                self.config.env.database: GlobalExtract.from_simple(self.database),
                self.config.env.data_dir: GlobalExtract(
                    HostExtract(
                        ServiceExtract(
                            ContainerExtract(
                                ContainerExtractVolumeSource(volume=full_name)
                            )
                        )
                    )
                ),
                **model.envs,
            }
            if self.config.env.username:
                envs[self.config.env.username] = GlobalExtract.from_simple(
                    self.username
                )

            container = container_model.model_merge(
                ContainerModel.model_validate(
                    {
                        "delete_before_replace": True,
                        "image": ContainerImageModelConfig(
                            self.type.get_short_name_version(self.model.image, version)
                        ),
                        "volumes": ContainerVolumesConfig(
                            {
                                full_name: ContainerVolumeConfig(
                                    GlobalExtract.from_simple(
                                        self.config.dir.data.as_posix()
                                    )
                                )
                            }
                            | (
                                {
                                    self.get_full_name_version_tmp(
                                        version
                                    ): ContainerVolumeConfig(
                                        GlobalExtract.from_simple(
                                            self.config.dir.tmp.as_posix()
                                        )
                                    )
                                }
                                if self.config.dir.tmp
                                else {}
                            )
                            | (
                                {
                                    self.full_name_initdb: ContainerVolumeConfig(
                                        ContainerVolumeFullConfig(
                                            path=GlobalExtract.from_simple(
                                                self.config.dir.initdb.as_posix()
                                            ),
                                            read_only=True,
                                        )
                                    )
                                }
                                if self.config.dir.initdb
                                else {}
                            )
                        ),
                        "user": ContainerUserConfig(type_user),
                        "envs": envs,
                    }
                )
            )
            self.containers[version] = DatabaseContainerArgs(
                name=self.get_short_name_version(version),
                model=container,
                option=option,
            )

        pulumi.export(
            f"{extractor_args.host.name}.{self.service_name}.{self.short_name}",
            self.password.result,
        )
        self.register_outputs({})

    @property
    def prefix(self) -> str:
        return f"{self.name}-" if self.name else ""

    @property
    def short_name(self) -> str:
        return self.type.get_short_name(self.name)

    @property
    def full_name_initdb(self) -> str:
        return self.type.get_full_name_initdb(self.service_name, self.name)

    def get_short_name_version(self, version: PositiveInt) -> str:
        return self.type.get_short_name_version(self.name, version)

    def get_full_name_version(self, version: PositiveInt) -> str:
        return self.type.get_full_name_version(self.service_name, self.name, version)

    def get_full_name_version_tmp(self, version: PositiveInt) -> str:
        return self.type.get_full_name_version_tmp(
            self.service_name, self.name, version
        )

    def to_source_model(self, version: PositiveInt) -> ContainerDatabaseSourceModel:
        return ContainerDatabaseSourceModel(
            username=self.username
            if self.config.env.username
            else DatabaseTypeEnvConfig.DEFAULT_USERNAME,
            password=self.password.result,
            database=self.database,
            host=self.get_full_name_version(version),
            port=self.config.port,
            superuser_password=self.superuser_password.result
            if self.superuser_password is not None
            else None,
        )

    def to_source_model_and_config(
        self, version: PositiveInt
    ) -> tuple[ContainerDatabaseSourceModel, ServiceDatabaseConfigModel | None]:
        return (self.to_source_model(version), self.model.config)
