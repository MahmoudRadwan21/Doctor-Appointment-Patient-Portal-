class EventPublisher:
    _subscribers={}
    @classmethod
    def subscribe(cls,event,handler): cls._subscribers.setdefault(event,[]).append(handler)
    @classmethod
    def publish(cls,event,payload):
        errors=[]
        for handler in tuple(cls._subscribers.get(event,())):
            try: handler(payload)
            except Exception as exc: errors.append(exc)
        return errors
