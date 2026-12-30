`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n;
    logic [7:0] data_in;
    logic       valid_a, ready_b;

    logic       ready_a_ref, valid_b_ref;
    logic [9:0] data_out_ref;
    logic       ready_a_dut, valid_b_dut;
    logic [9:0] data_out_dut;

    always #5 clk = ~clk;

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

    wire [11:0] ref_vec = {ready_a_ref, valid_b_ref, data_out_ref};
    wire [11:0] dut_vec = {ready_a_dut, valid_b_dut, data_out_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: va=%b rb=%b din=%0d ref=(ra=%b vb=%b dout=%0d) dut=(ra=%b vb=%b dout=%0d)",
                             $time, valid_a, ready_b, data_in,
                             ready_a_ref, valid_b_ref, data_out_ref,
                             ready_a_dut, valid_b_dut, data_out_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n   = 1'b1;
        data_in = 8'd0;
        valid_a = 1'b0;
        ready_b = 1'b1;
        #1;
        rst_n = 1'b0;

        repeat (2) @(posedge clk);
        rst_n    <= 1'b1;
        check_en <= 1'b1;

        // 1. Full-speed zero-bubble transmission across 3 groups (including max 255*4 = 1020!)
        valid_a <= 1'b1; ready_b <= 1'b1;
        data_in <= 8'd255; @(posedge clk);
        data_in <= 8'd255; @(posedge clk);
        data_in <= 8'd255; @(posedge clk);
        data_in <= 8'd255; @(posedge clk); // group 1 sum = 1020
        // Next group starts immediately on the same edge valid_b=1 is accepted (no bubble!)
        data_in <= 8'd10;  @(posedge clk);
        data_in <= 8'd20;  @(posedge clk);
        data_in <= 8'd30;  @(posedge clk);
        data_in <= 8'd40;  @(posedge clk); // group 2 sum = 100
        data_in <= 8'd1;   @(posedge clk);
        data_in <= 8'd2;   @(posedge clk);
        data_in <= 8'd3;   @(posedge clk);
        data_in <= 8'd4;   @(posedge clk); // group 3 sum = 10

        // 2. Downstream backpressure: hold ready_b=0 while valid_b=1 (must stall ready_a=0 and hold sum!)
        ready_b <= 1'b0;
        data_in <= 8'd77;
        repeat (4) @(posedge clk); // 77 must NOT be consumed until ready_b goes 1!
        ready_b <= 1'b1;
        @(posedge clk); // accepts group 3 AND consumes 77 as 1st item of group 4!

        // 3. ready_b=0 while valid_b=0 (must keep ready_a=1 and accept items 2, 3, 4!)
        ready_b <= 1'b0;
        data_in <= 8'd10; @(posedge clk);
        data_in <= 8'd20; @(posedge clk);
        data_in <= 8'd30; @(posedge clk); // 4th item received -> valid_b rises next cycle, ready_a drops!
        valid_a <= 1'b0;
        repeat (3) @(posedge clk); // backpressured with valid_a=0
        ready_b <= 1'b1;
        @(posedge clk); // valid_b drops, data_out holds
        @(posedge clk);

        // 4. Mid-group reset (masked during rst_n=0 so sync/async and ready_a-in-reset choices all pass)
        valid_a <= 1'b1; data_in <= 8'd50; @(posedge clk);
        data_in <= 8'd60; @(posedge clk);
        valid_a <= 1'b0;
        check_en <= 1'b0;
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;
        check_en <= 1'b1;

        // 5. Randomized stress with bubbles and backpressure
        repeat (250) begin
            @(posedge clk);
            valid_a <= ($urandom_range(0, 2) != 0);
            ready_b <= ($urandom_range(0, 2) != 0);
            if (!valid_a || ready_a_ref)
                data_in <= $urandom_range(0, 255);
        end
        valid_a <= 1'b0;
        ready_b <= 1'b1;
        repeat (2) @(posedge clk);
        #4;
        $finish;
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
