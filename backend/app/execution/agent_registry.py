"""
execution/agent_registry.py
Dynamic Agent Registry - eliminates all hardcoded if/else agent dispatch.

Design rationale:

1. Registry + Adapter pattern:
   The Registry stores AgentAdapter objects keyed by AgentType.
   The Adapter knows HOW to call one specific agent. The Registry knows
   WHICH adapter handles each AgentType. Neither knows what the agent does.

2. No if/else chains:
   Dispatch is a plain dict lookup - O(1), branch-free. Adding new agents
   means: define an adapter + call registry.register(). Zero changes to
   ExecutionEngine, TaskExecutor, or WorkflowRunner.

3. Open/Closed Principle:
   AgentRegistry is CLOSED for modification (its code never changes).
   It is OPEN for extension (new agents registered at runtime).

4. Hot-swap support:
   register() replaces any existing adapter for an AgentType.
   This enables: test mocks, A/B testing new agent implementations,
   and future multi-LLM routing (swap researcher_v2 for researcher_v1).

5. Fail-fast on unknown agents:
   resolve() raises AgentNotFoundError immediately if a type is not registered.
   Unregistered agents are programmer errors - they should fail at startup,
   not silently at execution time.

6. Module-level singleton:
   _default_registry is populated by workflow_runner.py at import time.
   get_registry() returns this singleton for use throughout the engine.
   Test code can create a fresh AgentRegistry() to isolate state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from app.models.enums import AgentType
from app.models.task import Task
from app.models.workflow import WorkflowState


# ?? Custom exceptions ?????????????????????????????????????????????????????????

class AgentNotFoundError(Exception):
    """
    Raised when the registry cannot resolve an AgentType to a registered adapter.

    This is always a programmer error - if a task's AgentType has no adapter,
    the workflow_runner.py registration step was incomplete. Fail fast with a
    clear message pointing to the fix.
    """
    def __init__(self, agent_type: AgentType) -> None:
        super().__init__(
            f"No agent registered for AgentType={agent_type.value!r}. "
            f"Call AgentRegistry.register(AgentType.{agent_type.name}, adapter) "
            f"in workflow_runner.py before invoking the execution engine."
        )
        self.agent_type = agent_type


class AgentAlreadyRegisteredError(Exception):
    """
    Raised when attempting to register an agent type that is already registered
    and the caller explicitly requested strict mode (no overwrites).

    Default behavior allows silent replacement (hot-swap). Strict mode is
    used in tests to catch accidental double-registration.
    """
    def __init__(self, agent_type: AgentType) -> None:
        super().__init__(
            f"AgentType={agent_type.value!r} is already registered. "
            "Pass strict=False to allow replacement."
        )


# ?? Agent Adapter ?????????????????????????????????????????????????????????????

@dataclass
class AgentAdapter:
    """
    Adapts one existing agent module to the dynamic execution engine interface.

    An AgentAdapter encapsulates exactly three pieces of agent-specific knowledge:
    1. HOW to build the agent's input context from WorkflowState (context_builder).
    2. WHAT function to call to run the agent (run_fn).
    3. WHICH output fields from the agent map to WorkflowState fields (output_keys).

    This design means the ExecutionEngine and TaskExecutor are 100% agent-agnostic.
    Adding a new agent requires only a new AgentAdapter - nothing else changes.

    Attributes:
        agent_type:          The AgentType this adapter handles.
        run_fn:              The agent's run() function. Signature: (dict) -> dict.
        context_builder:     Callable that extracts the agent's input context from
                             WorkflowState. Receives (task, state), returns dict.
        output_keys:         List of keys from the agent's output dict that should be
                             written back into WorkflowState. Only listed keys are
                             promoted - other agent output fields are silently ignored.
        is_fatal_on_failure: If True, agent failure aborts the workflow (failed_node set).
                             If False, failure is logged but the pipeline continues.
                             Default: True. Set to False for non-critical tasks (e.g., charts).
        description:         Human-readable description of this agent's role.
    """

    agent_type:          AgentType
    run_fn:              Callable[[dict[str, Any]], dict[str, Any]]
    context_builder:     Callable[[Task, WorkflowState], dict[str, Any]]
    output_keys:         list[str]
    is_fatal_on_failure: bool = True
    description:         str  = ""

    def build_context(self, task: Task, state: WorkflowState) -> dict[str, Any]:
        """
        Build the agent's input context dict from the current WorkflowState.

        This is a delegation call to the injected context_builder. Keeping it
        as a method (not calling context_builder directly) allows subclasses
        or decorators to intercept context building for logging, validation, etc.

        Args:
            task:  The Task about to execute (may carry extra context in task.input_data).
            state: Current WorkflowState (read-only).

        Returns:
            Plain dict for the agent's run() function.
        """
        return self.context_builder(task, state)

    def extract_state_updates(self, agent_output: dict[str, Any]) -> dict[str, Any]:
        """
        Extract only the WorkflowState-relevant fields from the agent's output.

        Only keys listed in self.output_keys are promoted to WorkflowState.
        All other agent output keys (task_status, internal flags, etc.) are
        silently discarded. This prevents agents from accidentally overwriting
        unrelated WorkflowState fields.

        Args:
            agent_output: Raw dict returned by the agent's run() function.

        Returns:
            Filtered dict containing only output_keys that exist in agent_output.
        """
        return {
            key: agent_output[key]
            for key in self.output_keys
            if key in agent_output
        }

    def to_info(self) -> dict[str, Any]:
        """Return a JSON-serialisable summary for registry introspection."""
        return {
            "agent_type":          self.agent_type.value,
            "output_keys":         self.output_keys,
            "is_fatal_on_failure": self.is_fatal_on_failure,
            "description":         self.description,
        }


# ?? Agent Registry ????????????????????????????????????????????????????????????

class AgentRegistry:
    """
    Dynamic registry mapping AgentType -> AgentAdapter.

    Responsibilities:
    - Store AgentAdapter instances keyed by AgentType.
    - Resolve AgentType to AgentAdapter at execution time (O(1) dict lookup).
    - Support hot-swap (replacing adapters at runtime without restart).
    - Provide introspection methods for debugging and health checks.

    This class does NOT:
    - Execute agents (that's TaskExecutor's job).
    - Know about WorkflowState structure (that's AgentAdapter's job).
    - Know about LangGraph (that's WorkflowRunner's job).

    Thread safety:
        For the current sequential pipeline, the registry is read-only after
        startup (populated in workflow_runner.py). Thread safety is not a
        concern. Future parallel execution: wrap _adapters in a RLock if
        hot-swap is needed during concurrent task execution.
    """

    def __init__(self) -> None:
        self._adapters: dict[AgentType, AgentAdapter] = {}

    def register(
        self,
        agent_type: AgentType,
        adapter: AgentAdapter,
        strict: bool = False,
    ) -> None:
        """
        Register an AgentAdapter for the given AgentType.

        Args:
            agent_type: The enum key to register under.
            adapter:    The AgentAdapter to associate with this type.
            strict:     If True, raise AgentAlreadyRegisteredError if the type
                        is already registered. Default: False (silent replacement).

        Raises:
            AgentAlreadyRegisteredError: If strict=True and type already registered.
        """
        if strict and agent_type in self._adapters:
            raise AgentAlreadyRegisteredError(agent_type)
        self._adapters[agent_type] = adapter

    def resolve(self, agent_type: AgentType) -> AgentAdapter:
        """
        Return the registered AgentAdapter for the given AgentType.

        Args:
            agent_type: The AgentType to look up.

        Returns:
            The registered AgentAdapter.

        Raises:
            AgentNotFoundError: If agent_type has not been registered.
        """
        adapter = self._adapters.get(agent_type)
        if adapter is None:
            raise AgentNotFoundError(agent_type)
        return adapter

    def is_registered(self, agent_type: AgentType) -> bool:
        """Return True if an adapter is registered for the given AgentType."""
        return agent_type in self._adapters

    def list_registered(self) -> list[AgentType]:
        """Return all currently registered AgentTypes."""
        return list(self._adapters.keys())

    def unregister(self, agent_type: AgentType) -> None:
        """
        Remove the adapter for the given AgentType.

        No-op if the type is not registered. Useful in test teardown.
        """
        self._adapters.pop(agent_type, None)

    def get_registry_info(self) -> dict[str, Any]:
        """
        Return a JSON-serialisable summary of all registered adapters.

        Useful for health check endpoints and startup logging.
        """
        return {
            agent_type.value: adapter.to_info()
            for agent_type, adapter in self._adapters.items()
        }

    def __len__(self) -> int:
        return len(self._adapters)

    def __contains__(self, agent_type: AgentType) -> bool:
        return self.is_registered(agent_type)


# ?? Module-level singleton ????????????????????????????????????????????????????
# Created empty here. Populated in workflow_runner.py at import time.
# Tests should create a fresh AgentRegistry() to avoid shared state.

_default_registry: AgentRegistry = AgentRegistry()


def get_registry() -> AgentRegistry:
    """
    Return the module-level default AgentRegistry singleton.

    This is the registry used by the ExecutionEngine in production.
    The registry is populated by workflow_runner.py before the first request.

    Returns:
        The shared AgentRegistry singleton.
    """
    return _default_registry
