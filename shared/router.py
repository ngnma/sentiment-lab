def use_llm(confidence, threshold):
    """Escalate uncertain LR predictions, including ties at the threshold."""
    return confidence <= threshold
