from abc import ABC, abstractmethod
from functools import total_ordering
from inspect import get_annotations, isclass
from uuid import UUID

from notifications_utils.serialised_model import SerialisedModel, SerialisedModelCollection
from notifications_utils.template import Template

_NON_COERCIBLE_TYPES = {
    # These are types for which we assume the field already contains
    # the correct type and therefore do not need coercion
    Template,
}


class UUIDStr(str):
    def __new__(self, value):
        if isinstance(value, UUID):
            return value
            raise TypeError(f"{value} of {self} is a UUID object but should be serialised to str")
        try:
            return UUID(value)
        except (ValueError, AttributeError) as e:
            raise ValueError(f"{value} is not a valid UUID") from e
        # return str(value)


@total_ordering
class JSONModel(SerialisedModel, ABC):
    id: UUIDStr

    @property
    @abstractmethod
    def __sort_attribute__(self):
        """
        Subclasses that want sorting to work must set this property to the
        string name of the attribute on which the instances should be
        sorted. For example 'email_address' or 'created_at' to sort on
        instance.email_address or instance.created_at respectively.
        """

    def __repr__(self):
        return f"{self.__class__.__name__}(<{self.id}>)"

    def __lt__(self, other):
        self_attr = getattr(self, self.__sort_attribute__)
        other_attr = getattr(other, self.__sort_attribute__)

        if isinstance(self_attr, str) and isinstance(other_attr, str):
            return self_attr.lower() < other_attr.lower()

        return self_attr < other_attr

    def __eq__(self, other):
        if isinstance(other, type(self)) or isinstance(self, type(other)):
            return self.id == other.id
        return False

    def __hash__(self):
        return hash(self.id)

    def __init__(self, _dict):
        # in the case of a bad request _dict may be `None`
        self._dict = _dict or {}
        for property, type_ in get_annotations(type(self)).items():
            if property in self._dict:
                value = self.coerce_value_to_type(property, self._dict[property], type_)
                setattr(self, property, value)

    def __bool__(self):
        return self._dict != {}

    def coerce_value_to_type(self, property, value, type_):
        if isclass(type_) and _NON_COERCIBLE_TYPES.intersection(type_.mro()):
            return self._dict[property]
        return super().coerce_value_to_type(property, value, type_)


class ModelList(SerialisedModelCollection):
    @property
    @abstractmethod
    def _get_items(self):
        pass

    def __init__(self, *args):
        self.items = self._get_items(*args)


class PaginatedModelList(ModelList):
    response_key = "data"

    def __init__(self, *args, page=None, **kwargs):
        try:
            self.current_page = int(page)
        except TypeError:
            self.current_page = 1
        response = self._get_items(
            *args,
            **kwargs,
            page=self.current_page,
        )
        self.items = response[self.response_key]
        self.prev_page = response.get("links", {}).get("prev", None)
        self.next_page = response.get("links", {}).get("next", None)
