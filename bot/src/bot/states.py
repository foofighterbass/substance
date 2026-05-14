from aiogram.fsm.state import State, StatesGroup


class UserFlow(StatesGroup):
    """Main FSM for the user journey."""

    # User has given consent but hasn't uploaded a face yet
    AwaitingFace = State()

    # Face uploaded — waiting for archetype selection (inline keyboard)
    AwaitingArchetype = State()

    # Archetype chosen — collecting bio inputs (multi-step Q&A)
    AwaitingBioAge = State()
    AwaitingBioProfession = State()
    AwaitingBioFacts = State()
    AwaitingBioTone = State()

    # Generation job submitted, waiting for backend pubsub notification
    Generating = State()

    # Terminal state: results delivered
    Done = State()
