`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg       rst_n;
    reg [7:0] data_in;
    reg       valid_a;
    reg       ready_b;

    wire       ready_a_ref,  ready_a_dut;
    wire       valid_b_ref,  valid_b_dut;
    wire [9:0] data_out_ref, data_out_dut;

    RefModule u_ref (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_in  (data_in),
        .valid_a  (valid_a),
        .ready_b  (ready_b),
        .ready_a  (ready_a_ref),
        .valid_b  (valid_b_ref),
        .data_out (data_out_ref)
    );

    TopModule u_dut (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_in  (data_in),
        .valid_a  (valid_a),
        .ready_b  (ready_b),
        .ready_a  (ready_a_dut),
        .valid_b  (valid_b_dut),
        .data_out (data_out_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [10:0] core_ref = {valid_b_ref, data_out_ref};
    wire [10:0] core_dut = {valid_b_dut, data_out_dut};
    wire core_match = (core_ref === (core_ref ^ core_dut ^ core_ref));
    wire rdy_match  = (ready_a_ref === (ready_a_ref ^ ready_a_dut ^ ready_a_ref));

    always @(posedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!core_match || ((rst_n === 1'b1) && !rdy_match)) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b va=%b rb=%b din=%0d | ref=(ra=%b,vb=%b,dout=%0d) dut=(ra=%b,vb=%b,dout=%0d)",
                             $time, rst_n, valid_a, ready_b, data_in,
                             ready_a_ref, valid_b_ref, data_out_ref,
                             ready_a_dut, valid_b_dut, data_out_dut);
                errors++;
            end
        end
    end

    task automatic step(input reg va, input [7:0] din, input reg rb);
        begin
            valid_a <= va;
            data_in <= din;
            ready_b <= rb;
            @(posedge clk);
        end
    endtask

    task automatic sync_safe_reset();
        begin
            check_en <= 1'b0;
            rst_n    <= 1'b0;
            valid_a  <= 1'b0;
            data_in  <= 8'd0;
            ready_b  <= 1'b0;
            @(posedge clk); // both sync and async reset take effect by this edge
            check_en <= 1'b1;
            @(posedge clk); // verify reset outputs
            rst_n    <= 1'b1;
        end
    endtask

    integer i, seed;
    reg [31:0] rval;

    initial begin
        rst_n   <= 1'b0;
        valid_a <= 1'b0;
        data_in <= 8'd0;
        ready_b <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Full-speed no-bubble streaming (valid_a=1, ready_b=1) across 4 groups (16 items)
        // Includes max sum 255*4 = 1020 and zero sum 0*4 = 0
        step(1'b1, 8'd10,  1'b1);
        step(1'b1, 8'd20,  1'b1);
        step(1'b1, 8'd30,  1'b1);
        step(1'b1, 8'd40,  1'b1); // sum=100, valid_b=1 next cycle
        step(1'b1, 8'd255, 1'b1); // simultaneously pops 100 and pushes 255!
        step(1'b1, 8'd255, 1'b1);
        step(1'b1, 8'd255, 1'b1);
        step(1'b1, 8'd255, 1'b1); // sum=1020
        step(1'b1, 8'd0,   1'b1);
        step(1'b1, 8'd0,   1'b1);
        step(1'b1, 8'd0,   1'b1);
        step(1'b1, 8'd0,   1'b1); // sum=0
        step(1'b1, 8'd1,   1'b1);
        step(1'b1, 8'd2,   1'b1);
        step(1'b1, 8'd3,   1'b1);
        step(1'b1, 8'd4,   1'b1); // sum=10
        step(1'b0, 8'd99,  1'b1); // drains sum=10 with no new input
        step(1'b0, 8'd88,  1'b1);

        // 2. Backpressure when valid_b == 0 (ready_b == 0 must NOT block ready_a!)
        step(1'b1, 8'd11, 1'b0);
        step(1'b1, 8'd22, 1'b0);
        step(1'b1, 8'd33, 1'b0);
        step(1'b1, 8'd44, 1'b0); // valid_b becomes 1; NOW ready_a drops to 0!

        // 3. Backpressure when valid_b == 1 (ready_b == 0): must stall and hold data_out=110
        step(1'b1, 8'd200, 1'b0); // blocked (ready_a == 0)
        step(1'b1, 8'd201, 1'b0); // blocked
        step(1'b1, 8'd202, 1'b0); // blocked
        // Release ready_b=1 with valid_a=1: pops 110 AND accepts 202 on same edge!
        step(1'b1, 8'd202, 1'b1);
        step(1'b1, 8'd1,   1'b0);
        step(1'b1, 8'd2,   1'b0);
        step(1'b1, 8'd3,   1'b0); // sum=208, valid_b=1
        step(1'b0, 8'd77,  1'b0); // stall with valid_a=0
        step(1'b0, 8'd77,  1'b1); // drain 208 with valid_a=0
        step(1'b0, 8'd77,  1'b0);

        // 4. Sparse valid_a with alternating ready_b
        step(1'b1, 8'd50,  1'b0);
        step(1'b0, 8'd255, 1'b0);
        step(1'b1, 8'd60,  1'b1);
        step(1'b0, 8'd255, 1'b1);
        step(1'b1, 8'd70,  1'b0);
        step(1'b0, 8'd255, 1'b0);
        step(1'b1, 8'd80,  1'b1); // sum=260, valid_b=1
        step(1'b0, 8'd0,   1'b1); // drained

        // 5. Mid-stream sync-safe reset (while partially accumulated AND while valid_b==1)
        step(1'b1, 8'd100, 1'b1);
        step(1'b1, 8'd100, 1'b1);
        sync_safe_reset();
        // Verify counter and sum restarted cleanly
        step(1'b1, 8'd5, 1'b1);
        step(1'b1, 8'd6, 1'b1);
        step(1'b1, 8'd7, 1'b1);
        step(1'b1, 8'd8, 1'b0); // valid_b=1, stalled
        sync_safe_reset();

        // 6. Randomized stress (~500 cycles)
        seed = 32'h7777_BEEF;
        for (i = 0; i < 500; i = i + 1) begin
            rval = $random(seed);
            step(rval[0], rval[15:8], rval[1]);
        end

        step(1'b0, 8'd0, 1'b1);
        #2 $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
