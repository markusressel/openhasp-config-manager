from pathlib import Path
from typing import Dict, List, Optional

from openhasp_config_manager.console import error, echo, warn
from openhasp_config_manager.manager import ConfigManager
from openhasp_config_manager.processing.variables import VariableManager


async def _format_variables(variables: Dict) -> str:
    def get_dict_contents(d: Dict, parent_key: str = "", result: List[str] = []):
        for k in sorted(d.keys()):
            v = d[k]
            if isinstance(v, dict):
                get_dict_contents(v, parent_key + k + ".", result)
            elif isinstance(v, list):
                for i in range(len(v)):
                    if isinstance(v[i], dict):
                        get_dict_contents(v[i], parent_key + k + "." + str(i) + ".", result)
                    else:
                        result.append(f"{parent_key}{k}[{i}]: {v[i]}")
            else:
                result.append(f"{parent_key}{k}: {v}")
        return result

    return "\n".join(get_dict_contents(variables))


async def c_vars(config_dir: Path, path: str, device: Optional[str] = None):
    try:
        variable_manager = VariableManager(cfg_root=config_dir)
        variable_manager.read()
        # nothing is written: the output directory is only needed by the manager
        config_manager = ConfigManager(config_dir, Path("./nonexistent"), variable_manager)
        variables, parameters = config_manager.variables_of_path_with_parameters(Path(config_dir, path), device)
        formatted = await _format_variables(variables)
        echo(formatted)
        if parameters:
            # e.g. the defaults of a part, which use the parameters of its instances
            warn(
                f"Printed as written: the variables that use {', '.join(sorted(parameters))}, which are no variables here "
                f"(parameters of a part?)"
            )
    except Exception as ex:
        error(str(ex))
