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

    logic       rst_n;
    logic [7:0] data_in;
    logic       valid_a;
    logic       ready_b;

    wire       ready_a_ref, valid_b_ref;
    wire [9:0] data_out_ref;
    wire       ready_a_dut, valid_b_dut;
    wire [9:0] data_out_dut;

    RefModule good1 (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_in  (data_in),
        .valid_a  (valid_a),
        .ready_b  (ready_b),
        .ready_a  (ready_a_ref),
        .valid_b  (valid_b_ref),
        .data_out (data_out_ref)
    );

    TopModule top_module1 (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_in  (data_in),
        .valid_a  (valid_a),
        .ready_b  (ready_b),
        .ready_a  (ready_a_dut),
        .valid_b  (valid_b_dut),
        .data_out (data_out_dut)
    );

    // Mask ready_a only while rst_n == 0 so both (~valid_b | ready_b) and (rst_n & (~valid_b | ready_b)) pass
    wire ready_a_match  = (!rst_n) ? 1'b1 : (ready_a_ref === (ready_a_ref ^ ready_a_dut ^ ready_a_ref));
    wire out_match      = ({valid_b_ref, data_out_ref} === ({valid_b_ref, data_out_ref} ^ {valid_b_dut, data_out_dut} ^ {valid_b_ref, data_out_ref}));
    wire tb_match       = ready_a_match && out_match;

    integer seed;

    initial begin
        seed = 32'h0707_2468;
        rst_n = 1'b0; data_in = 8'd0; valid_a = 1'b0; ready_b = 1'b0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Full-speed zero-bubble streaming across 3 consecutive groups (including max 255*4 = 1020)
        @(posedge clk); valid_a <= 1'b1; ready_b <= 1'b1; data_in <= 8'd1;
        @(posedge clk); data_in <= 8'd2;
        @(posedge clk); data_in <= 8'd3;
        @(posedge clk); data_in <= 8'd4;
        @(posedge clk); data_in <= 8'd255; // simultaneous consume of 1+2+3+4=10 and accept of 255!
        @(posedge clk); data_in <= 8'd255;
        @(posedge clk); data_in <= 8'd255;
        @(posedge clk); data_in <= 8'd255;
        @(posedge clk); data_in <= 8'd100; // simultaneous consume of 1020 and accept of 100!
        @(posedge clk); data_in <= 8'd50;
        @(posedge clk); data_in <= 8'd25;
        @(posedge clk); data_in <= 8'd12;
        @(posedge clk); valid_a <= 1'b0; data_in <= 8'd99;
        repeat (3) @(posedge clk);

        // 2. Downstream backpressure: ready_b=0 while accumulating (ready_a MUST stay 1 until valid_b==1!)
        @(posedge clk); valid_a <= 1'b1; ready_b <= 1'b0; data_in <= 8'd10;
        @(posedge clk); data_in <= 8'd20;
        @(posedge clk); data_in <= 8'd30;
        @(posedge clk); data_in <= 8'd40;
        // Now valid_b==1 and ready_b==0 -> ready_a MUST drop to 0, data_out holds 100, upstream data 8'd77 stalled!
        @(posedge clk); data_in <= 8'd77;
        @(posedge clk); data_in <= 8'd77;
        @(posedge clk); data_in <= 8'd77;
        // Release ready_b -> consumes 100 AND simultaneously accepts 77!
        @(posedge clk); ready_b <= 1'b1; data_in <= 8'd77;
        @(posedge clk); data_in <= 8'd1;
        @(posedge clk); data_in <= 8'd2;
        @(posedge clk); data_in <= 8'd3;
        @(posedge clk); valid_a <= 1'b0; ready_b <= 1'b0;
        repeat (3) @(posedge clk);
        // Consume stalled result when valid_a == 0
        @(posedge clk); ready_b <= 1'b1;
        @(posedge clk); ready_b <= 1'b0;
        repeat (2) @(posedge clk);

        // 3. Mid-group reset (synchronous-safe for both sync and async reset)
        @(posedge clk); valid_a <= 1'b1; ready_b <= 1'b1; data_in <= 8'd55;
        @(posedge clk); data_in <= 8'd66;
        @(negedge clk); #3;
        rst_n = 1'b0;
        @(posedge clk); valid_a <= 1'b0;
        @(posedge clk); rst_n <= 1'b1;
        repeat (2) @(posedge clk);

        // 4. Randomized stress with backpressure and upstream bubbles
        repeat (400) begin
            @(posedge clk);
            if (!valid_a || ready_a_ref) begin
                valid_a <= (($unsigned($random(seed)) % 3) != 0);
                data_in <= $random(seed);
            end
            ready_b <= (($unsigned($random(seed)) % 3) != 0);
        end

        @(posedge clk); valid_a <= 1'b0; ready_b <= 1'b1;
        repeat (4) @(posedge clk);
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
