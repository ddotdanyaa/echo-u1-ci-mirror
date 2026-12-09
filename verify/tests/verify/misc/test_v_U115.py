import pytest
from echo_sync.controlled_media import ControlledMedia

def test_U115_acceptance_outside_call_recording():
    """
    Приёмка U115: «ответить да/нет и назвать границы записи микрофона вне звонков».
    Проверяем, что ControlledMedia имеет метод для ответа на этот вопрос.
    """
    cm = ControlledMedia()
    
    # Ожидаем, что метод существует (сейчас его нет, поэтому тест упадет, если я использую hasattr)
    # Но если я просто вызову несуществующий метод, будет AttributeError. 
    # Поэтому проверяем наличие атрибута.
    assert hasattr(cm, 'can_record_outside_calls'), "U115: ControlledMedia должен иметь метод can_record_outside_calls"
    
    policy = cm.can_record_outside_calls()
    assert isinstance(policy, dict), "Ответ должен быть словарем с 'allowed' (bool) и 'boundaries'"
