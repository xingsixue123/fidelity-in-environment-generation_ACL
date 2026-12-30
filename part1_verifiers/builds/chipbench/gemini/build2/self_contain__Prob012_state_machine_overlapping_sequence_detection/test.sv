`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, data;
    wire  flag_ref, flag_dut;

    RefModule good1 (
        .clk  (clk),
        .rst  (rst),
        .data (data),
        .flag (flag_ref)
    );

    TopModule top_module1 (
        .clk  (clk),
        .rst  (rst),
        .data (data),
        .flag (flag_dut)
    );

    wire tb_match = (flag_ref === (flag_ref ^ flag_dut ^ flag_ref));

    task automatic send_bit(input logic b);
        begin
            @(posedge clk);
            data <= b;
        end
    endtask

    integer seed;

    initial begin
        seed = 32'h1212_AAAA;
        rst = 1'b0; data = 1'b0;

        repeat (2) @(posedge clk);
        rst <= 1'b1;

        // 1. Single 1011 followed by 0s
        send_bit(1); send_bit(0); send_bit(1); send_bit(1);
        send_bit(0); send_bit(0); send_bit(0);

        // 2. Overlapping "10110111" from prompt (must detect TWICE!)
        send_bit(1); send_bit(0); send_bit(1); send_bit(1);
        send_bit(0); send_bit(1); send_bit(1); send_bit(1);
        send_bit(0); send_bit(0);

        // 3. Triple overlapping: 1011_011_011 (three detections!)
        send_bit(1); send_bit(0); send_bit(1); send_bit(1);
        send_bit(0); send_bit(1); send_bit(1);
        send_bit(0); send_bit(1); send_bit(1);
        send_bit(0); send_bit(0);

        // 4. False-alarm prefixes: 101011 (S3->S2->S3->S4), 11011, 10011, 1010011
        send_bit(1); send_bit(0); send_bit(1); send_bit(0); send_bit(1); send_bit(1);
        send_bit(1); send_bit(1); send_bit(0); send_bit(1); send_bit(1);
        send_bit(1); send_bit(0); send_bit(0); send_bit(1); send_bit(1);
        send_bit(0); send_bit(0);

        // 5. Synchronous-safe mid-run reset right after 101 (before completing 1011)
        send_bit(1); send_bit(0); send_bit(1);
        @(negedge clk); #3;
        rst = 1'b0;
        @(posedge clk); data <= 1'b1;
        @(posedge clk); rst <= 1'b1;
        send_bit(1); // must NOT trigger 1011!
        send_bit(0); send_bit(0);

        // 6. Randomized stress
        repeat (400) begin
            send_bit($random(seed));
        end

        repeat (3) @(posedge clk);
        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
