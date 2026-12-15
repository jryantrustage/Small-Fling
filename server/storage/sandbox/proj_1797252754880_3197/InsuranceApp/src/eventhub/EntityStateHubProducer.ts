import { ConfigBasedEventHubProducer } from 'cmfg-dlx-common';

const entityStateHubProducer = new ConfigBasedEventHubProducer('EH_ENTITY_STATE_ENDPOINT','EH_ENTITY_STATE_NAME');

export { entityStateHubProducer ;
