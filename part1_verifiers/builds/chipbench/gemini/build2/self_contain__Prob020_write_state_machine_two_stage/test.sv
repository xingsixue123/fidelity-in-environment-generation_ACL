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
        seed = 32'h2020_BEEF;
        rst = 1'b0; data = 1'b0;

        repeat (2) @(posedge clk);
        rst <= 1'b1;

        // 1. Test 0 holds in every state S0..S3 and transitions S0->S1->S2->S3->S4
        send_bit(0); send_bit(0);             // stay S0
        send_bit(1); send_bit(0); send_bit(0); // S1, hold
        send_bit(1); send_bit(0);             // S2, hold
        send_bit(1); send_bit(0);             // S3, hold
        send_bit(1);                          // -> S4 (flag=1!)
        send_bit(0);                          // S4 --0--> S0 (flag=0)
        send_bit(0);

        // 2. Test S4 --1--> S1 (only 3 more 1s to reach S4 again!)
        send_bit(1); send_bit(1); send_bit(1); send_bit(1); // S4 (flag=1!)
        send_bit(1); // S4 -> S1
        send_bit(1); // S1 -> S2
        send_bit(1); // S2 -> S3
        send_bit(1); // S3 -> S4 (flag=1!)
        send_bit(0); // S4 -> S0

        // 3. Asynchronous active-low reset while in S4 (flag==1 must drop immediately at negedge!)
        send_bit(1); send_bit(1); send_bit(1); send_bit(1);
        @(posedge clk); data <= 1'b0; // edge transitions into S4 -> flag is now 1!
        @(negedge clk);
        rst <= 1'b0; // flag MUST drop to 0 asynchronously!
        @(posedge clk);
        rst <= 1'b1;
        // Verify state is S0 after reset (requires 4 ones to reach S4)
        send_bit(1); send_bit(1); send_bit(1); send_bit(1);
        send_bit(0);

        // 3b. Async reset pulse strictly between posedges while in S3 (proves state register resets asynchronously!)
        send_bit(1); send_bit(1); send_bit(1);
        @(posedge clk); data <= 1'b1; // state is now S3; next posedge with data=1 would enter S4 (flag=1) unless reset!
        #2; rst = 1'b0;
        @(negedge clk); #2; rst = 1'b1; // released before next posedge!
        @(posedge clk); data <= 1'b0; // async reset: S0->S1 (flag=0); sync reset missed pulse: S3->S4 (flag=1)!
        send_bit(0);

        // 4. Randomized stress
        repeat (300) begin
            send_bit($random(seed));
        end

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
