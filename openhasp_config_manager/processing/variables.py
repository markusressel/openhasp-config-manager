from pathlib import Path
from typing import Dict, Any, FrozenSet, Optional

import yaml
from yaml import Loader

from openhasp_config_manager.processing.template_rendering import render_variables
from openhasp_config_manager.util import merge_dict_recursive


class VariableManager:
    """
    Used to manage variable definitions found in YAML files inside the configuration
    directory.
    """

    def __init__(self, cfg_root: Path):
        self._cfg_root: Path = Path(cfg_root)
        self._path_vars: Dict[str, Dict] = {}

    @property
    def cfg_root(self) -> Path:
        """:return: the config directory"""
        return self._cfg_root

    def read(self):
        """
        Reads all variable definitions from the configuration directory.
        """
        self._path_vars = self._read(self._cfg_root)

    def add_var(self, key: str, value: Any, path: Path = None):
        """
        Registers a variable to a path
        :param key: the variable key
        :param value: the variable value
        :param path: the path this variable should apply to
        """
        self.add_vars({key: value}, path)

    def add_vars(self, vars: Dict[str, Any], path: Path = None):
        """
        Registers a set of variables to a path
        :param vars: the variables
        :param path: the path the variables should apply to
        """
        if path is None:
            path = self._cfg_root

        relative_path = self._in_cfg_root(path)
        if relative_path.is_file():
            relative_path = relative_path.parent
        relative_path_str = str(relative_path)

        if relative_path_str not in self._path_vars.keys():
            self._path_vars[relative_path_str] = {}
        current_vars = self._path_vars.get(relative_path_str, {})
        combined = merge_dict_recursive(self._path_vars[relative_path_str], current_vars)
        combined = merge_dict_recursive(combined, vars)
        self._path_vars[relative_path_str] = combined

    def get_vars(
        self, path: Path, context: Optional[Dict[str, Any]] = None, missing: FrozenSet[str] = frozenset()
    ) -> Dict[str, Any]:
        """
        Returns the variable definitions and values for a given path.

        The resulting map will be a combination of all variables available within each
        of the directories along the given path. Variable definitions found in a lower (longer) path
        will override the ones that might be present higher up the path. Values that are templates are computed from the
        other variables of the path (see `render_variables`).

        :param path: the path context to use for variable evaluation
        :param context: more variables the templates can use (e.g. `device`), which are not part of the result
        :param missing: names the templates may use that are not known for the path: the variables that use them stay as they
            are written (see `render_variables`)
        :return: a map of "variable name" -> "variable value given the path context"
        :raises TemplateRenderError: if a template can't be computed
        """
        return render_variables(self.get_raw_vars(path), context, missing)

    def get_raw_vars(self, path: Path) -> Dict[str, Any]:
        """
        :return: the variables of a path like `get_vars`, with the templates of their values as they are written (to merge them
            with other variables before they are computed)
        """
        return self._get_vars_for_path(path)

    def get_raw_vars_with_device(self, path: Path, device_path: Path) -> Dict[str, Any]:
        """
        :param path: a file or folder outside of the device folders, e.g. in the common folder
        :param device_path: the folder of the device the path is used for
        :return: the variables of the path like `get_raw_vars`, with those of the device folder over them, as a file of the common
            folder sees them on that device: the deeper folder wins, so `common` and its subfolders win over the root, and the
            device folder over both. The root is not merged again with the device folder, so it can't override `common`.
        """
        return merge_dict_recursive(self.get_raw_vars(path), self._get_vars_for_path(device_path, include_root=False))

    def _get_vars_for_path(self, path: Path, include_root: bool = True) -> Dict[str, Any]:
        """
        Returns the variable definitions and values for a given path.

        The resulting map will be a combination of all variables available within each
        of the directories along the given path. Variable definitions found in a lower (longer) path
        will override the ones that might be present higher up the path.

        :param path: the path context to use for variable evaluation
        :param include_root: whether to include the variables of the config directory itself, or only those of the folders
            below it
        :return: a map of "variable name" -> "variable value given the path context"
        """
        result = {}
        root_depth = len(self._cfg_root.parts)

        relative_path = self._in_cfg_root(path)
        if relative_path.is_file():
            relative_path = relative_path.parent

        current_path = None
        relative_paths = relative_path.parts
        for subfolder in relative_paths:
            if current_path is None:
                current_path = Path(subfolder)
            else:
                current_path = Path(current_path, subfolder)
            if not include_root and len(current_path.parts) <= root_depth:
                continue
            current_path_str = str(current_path)
            result = merge_dict_recursive(result, self._path_vars.get(current_path_str, {}))

        return result

    def _in_cfg_root(self, path: Path) -> Path:
        """
        :param path: a path in the config directory, in any spelling (e.g. resolved while the config directory is relative)
        :return: the path as the config directory spells it, which the variables are stored by
        :raises ValueError: if the path is not in the config directory
        """
        try:
            return Path(self._cfg_root, path.relative_to(self._cfg_root))
        except ValueError:
            return Path(self._cfg_root, path.resolve().relative_to(self._cfg_root.resolve()))

    def _read(self, path: Path) -> Dict[str, Dict]:
        """
        Reads all "*.yaml" variable definition files in the given path
        :return: a map of "path -> dict of variables"
        """
        result = {}
        for toplevel_path in [path]:
            for p in list(toplevel_path.glob("**/**")):
                if not p.is_dir():
                    continue

                if p.name.startswith("."):
                    continue

                path_str = str(p)
                if path_str not in result:
                    result[path_str] = {}
                result[path_str] = merge_dict_recursive(result[path_str], self._create_vars_dict_for_path(p))

        return result

    def _create_vars_dict_for_path(self, path: Path) -> Dict[str, Dict]:
        """
        Creates a dictionary containing all the variables for a given path by reading
        the yaml files in this path. This does _not_ take the path hierarchy
        into account. Only variables in the exact path will be returned in the result.
        :param path: the path to use as a context
        :return: a variable dictionary
        """
        result = {}
        # in the order of their names: when two files define the same name, the last one wins
        path_var_files = sorted(path.glob("*.yaml"))
        for file in path_var_files:
            if not file.is_file():
                continue

            data = self._load_var_file(file)

            if data is None:
                # file is empty
                continue
            else:
                result = merge_dict_recursive(result, data)

        return result

    @staticmethod
    def _load_var_file(file: Path) -> Dict:
        content = file.read_text()
        return yaml.load(content, Loader=Loader)
