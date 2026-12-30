`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [7:0] A,
    output logic [7:0] B,
    output logic vld_in
);

    // number of subtraction steps until the operands are equal
    function automatic int steps(input logic [7:0] a, input logic [7:0] b);
        int n; n = 0;
        while (a != b) begin
            if (a > b) a = a - b; else b = b - a;
            n++;
        end
        return n;
    endfunction

    // One request: vld_in is 1 for one cycle; the edge sampling it is the load
    // edge L; vld_out is 1 after edge L+k+2. While the subtraction edges run,
    // extra vld_in pulses (to be ignored) may be applied. The next request is
    // sent only after at least two idle cycles following the vld_out pulse.
    task automatic req(input logic [7:0] a, input logic [7:0] b, input bit noise);
        int k;
        k = steps(a, b);
        @(posedge clk);
        A <= a; B <= b; vld_in <= 1'b1;
        @(posedge clk);                      // load edge L
        vld_in <= 1'b0; A <= $urandom; B <= $urandom;
        for (int j = 1; j <= k + 4; j++) begin
            @(posedge clk);                  // edge L+j
            vld_in <= 1'b0;
            A <= $urandom; B <= $urandom;
            // vld_in pulses sampled only at subtraction edges L+2..L+k
            if (noise && j + 1 <= k && ($urandom % 4 == 0)) begin
                vld_in <= 1'b1;
                if ($urandom % 3 == 0) A <= 8'd0;
            end
        end
        repeat ($urandom % 3) @(posedge clk);
    endtask

    initial begin

        rst_n <= 1'b0; A <= 8'd0; B <= 8'd0; vld_in <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (2) @(posedge clk);
        req(8'd12, 8'd18, 0);
        req(8'd18, 8'd12, 0);
        req(8'd7, 8'd7, 0);
        req(8'd1, 8'd1, 0);
        req(8'd4, 8'd6, 1);
        req(8'd128, 8'd64, 0);
        req(8'd64, 8'd128, 0);
        req(8'd17, 8'd13, 1);
        req(8'd100, 8'd75, 1);
        req(8'd240, 8'd36, 1);
        req(8'd255, 8'd255, 0);
        req(8'd254, 8'd255, 1);
        req(8'd255, 8'd1, 1);
        req(8'd1, 8'd255, 1);
        req(8'd2, 8'd1, 0);
        req(8'd1, 8'd2, 0);
        req(8'd250, 8'd25, 1);
        repeat (60) begin
            logic [7:0] a, b;
            a = 1 + ($urandom % 255);
            b = ($urandom % 4 == 0) ? 1 + ($urandom % 16) : 1 + ($urandom % 255);
            if ($urandom % 8 == 0) b = a;
            req(a, b, $urandom % 2);
        end
        // asynchronous reset in the middle of a computation
        @(posedge clk); A <= 8'd200; B <= 8'd3; vld_in <= 1'b1;
        @(posedge clk); vld_in <= 1'b0;
        repeat (10) @(posedge clk);
        #2 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (2) @(posedge clk);
        req(8'd36, 8'd48, 0);
        req(8'd99, 8'd33, 1);
        repeat (3) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_lcm_out;
        int errortime_lcm_out;
        int errors_mcd_out;
        int errortime_mcd_out;
        int errors_vld_out;
        int errortime_vld_out;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic [7:0] A;
    logic [7:0] B;
    logic vld_in;
    logic [15:0] lcm_out_ref;
    logic [15:0] lcm_out_dut;
    logic [7:0] mcd_out_ref;
    logic [7:0] mcd_out_dut;
    logic vld_out_ref;
    logic vld_out_dut;

    wire match_lcm_out = (!(vld_out_ref === 1'b1) || (lcm_out_ref === (lcm_out_ref ^ lcm_out_dut ^ lcm_out_ref)));
    wire match_mcd_out = (!(vld_out_ref === 1'b1) || (mcd_out_ref === (mcd_out_ref ^ mcd_out_dut ^ mcd_out_ref)));
    wire match_vld_out = (vld_out_ref === (vld_out_ref ^ vld_out_dut ^ vld_out_ref));
    wire tb_match = match_lcm_out & match_mcd_out & match_vld_out;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .A,
        .B,
        .vld_in );

    RefModule good1 (
        .clk,
        .rst_n,
        .A,
        .B,
        .vld_in,
        .lcm_out(lcm_out_ref),
        .mcd_out(mcd_out_ref),
        .vld_out(vld_out_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .A,
        .B,
        .vld_in,
        .lcm_out(lcm_out_dut),
        .mcd_out(mcd_out_dut),
        .vld_out(vld_out_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_lcm_out) begin
            if (stats1.errors_lcm_out == 0) stats1.errortime_lcm_out = $time;
            stats1.errors_lcm_out = stats1.errors_lcm_out + 1'b1;
        end
        if (!match_mcd_out) begin
            if (stats1.errors_mcd_out == 0) stats1.errortime_mcd_out = $time;
            stats1.errors_mcd_out = stats1.errors_mcd_out + 1'b1;
        end
        if (!match_vld_out) begin
            if (stats1.errors_vld_out == 0) stats1.errortime_vld_out = $time;
            stats1.errors_vld_out = stats1.errors_vld_out + 1'b1;
        end
    end

    final begin
        if (stats1.errors_lcm_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "lcm_out", stats1.errors_lcm_out, stats1.errortime_lcm_out);
        else $display("Hint: Output '%s' has no mismatches.", "lcm_out");
        if (stats1.errors_mcd_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mcd_out", stats1.errors_mcd_out, stats1.errortime_mcd_out);
        else $display("Hint: Output '%s' has no mismatches.", "mcd_out");
        if (stats1.errors_vld_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "vld_out", stats1.errors_vld_out, stats1.errortime_vld_out);
        else $display("Hint: Output '%s' has no mismatches.", "vld_out");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
