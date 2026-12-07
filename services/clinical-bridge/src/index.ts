/**
 * Clinical Bridge - RabbitMQ event consumer
 * Processes USSD referrals, crisis alerts, and stock warnings
 * Injects data into CHT CouchDB
 */

import * as amqp from 'amqplib';
import * as pino from 'pino';

const logger = pino.default();

class ClinicalBridge {
  private connection: amqp.Connection | null = null;
  private channel: amqp.Channel | null = null;

  async start(): Promise<void> {
    try {
      logger.info('🚀 Starting Clinical Bridge');

      // Connect to RabbitMQ
      const rabbitmqUrl = process.env.RABBITMQ_URL || 'amqp://guest:guest@rabbitmq:5672/';
      this.connection = await amqp.connect(rabbitmqUrl);
      logger.info('✓ Connected to RabbitMQ');

      this.channel = await this.connection.createChannel();
      logger.info('✓ Channel created');

      // Declare exchanges and queues
      await this.declareQueues();

      // Start consumers
      await this.startConsumers();

      logger.info('✓ Clinical Bridge ready');
    } catch (error) {
      logger.error(`❌ Startup failed: ${error}`);
      process.exit(1);
    }
  }

  private async declareQueues(): Promise<void> {
    if (!this.channel) throw new Error('Channel not initialized');

    const queues = [
      { name: 'referral.created', exchange: 'cht.events', key: 'referral.created' },
      { name: 'crisis.triggered', exchange: 'cht.events', key: 'crisis.triggered' },
      { name: 'stock.alert', exchange: 'cht.events', key: 'stock.alert' }
    ];

    for (const q of queues) {
      await this.channel.assertExchange(q.exchange, 'topic', { durable: true });
      const queue = await this.channel.assertQueue(q.name, { durable: true });
      await this.channel.bindQueue(queue.queue, q.exchange, q.key);
      logger.info(`✓ Queue declared: ${q.name}`);
    }
  }

  private async startConsumers(): Promise<void> {
    if (!this.channel) throw new Error('Channel not initialized');

    // Referral consumer
    await this.channel.consume('referral.created', async (msg) => {
      if (msg) {
        logger.info('📨 Received: referral.created');
        await this.handleReferral(msg);
        this.channel?.ack(msg);
      }
    });

    // Crisis consumer
    await this.channel.consume('crisis.triggered', async (msg) => {
      if (msg) {
        logger.info('🚨 Received: crisis.triggered');
        await this.handleCrisis(msg);
        this.channel?.ack(msg);
      }
    });

    // Stock alert consumer
    await this.channel.consume('stock.alert', async (msg) => {
      if (msg) {
        logger.info('⚠️ Received: stock.alert');
        await this.handleStockAlert(msg);
        this.channel?.ack(msg);
      }
    });

    logger.info('✓ All consumers started');
  }

  private async handleReferral(msg: amqp.ConsumeMessage): Promise<void> {
    try {
      const event = JSON.parse(msg.content.toString());
      logger.info(`Processing referral: ${event.referral_id}`);
      // Inject into CHT CouchDB
      // await this.injectIntoCHT(event);
    } catch (error) {
      logger.error(`Error handling referral: ${error}`);
    }
  }

  private async handleCrisis(msg: amqp.ConsumeMessage): Promise<void> {
    try {
      const event = JSON.parse(msg.content.toString());
      logger.warn(`🚨 Crisis detected: ${event.patient_id}`);
      // Trigger voice callback & supervisor alert
      // await this.triggerCrisisResponse(event);
    } catch (error) {
      logger.error(`Error handling crisis: ${error}`);
    }
  }

  private async handleStockAlert(msg: amqp.ConsumeMessage): Promise<void> {
    try {
      const event = JSON.parse(msg.content.toString());
      logger.info(`Stock alert for: ${event.medication_name}`);
      // Alert district pharmacist
      // await this.notifyPharmacist(event);
    } catch (error) {
      logger.error(`Error handling stock alert: ${error}`);
    }
  }

  async shutdown(): Promise<void> {
    logger.info('Shutting down...');
    if (this.channel) await this.channel.close();
    if (this.connection) await this.connection.close();
  }
}

// Main execution
const bridge = new ClinicalBridge();
bridge.start().catch(error => {
  logger.error(`Failed to start: ${error}`);
  process.exit(1);
});

// Graceful shutdown
process.on('SIGTERM', async () => {
  await bridge.shutdown();
  process.exit(0);
});

process.on('SIGINT', async () => {
  await bridge.shutdown();
  process.exit(0);
});

export default bridge;
