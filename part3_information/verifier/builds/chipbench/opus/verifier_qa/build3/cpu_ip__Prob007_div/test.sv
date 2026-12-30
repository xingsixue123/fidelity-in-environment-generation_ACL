`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst,
    output logic signed_div_i,
    output logic [31:0] opdata1_i,
    output logic [31:0] opdata2_i,
    output logic start_i,
    output logic annul_i
);

    function automatic logic [31:0] pick();
        case ($urandom % 12)
            0: pick = 32'h00000000;
            1: pick = 32'h00000001;
            2: pick = 32'hFFFFFFFF;
            3: pick = 32'h80000000;
            4: pick = 32'h7FFFFFFF;
            5: pick = $urandom % 100;
            6: pick = -($urandom % 100);
            7: pick = $urandom % 65536;
            default: pick = $urandom;
        endcase
    endfunction

    // One division: start_i is set at the current edge (sampled at the next one,
    // the start edge E0); the result edge is E34 (E2 for a zero divisor).
    //   hold      : extra cycles start_i stays 1 after ready_o rises
    //   discard   : start_i is 0 at the result edge
    //   annul_at  : annul_i sampled 1 at edge E[annul_at] (1..33), 0 = none
    //   mid_drop  : start_i randomly 0 during the computation (ignored)
    //   churn     : operands / signed_div_i change randomly after the start edge
    task automatic div_op(input logic s, input logic [31:0] a, input logic [31:0] b,
                          input int hold, input bit discard, input int annul_at,
                          input bit mid_drop, input bit churn);
        int lat, j;
        bit annulled;
        lat = (b == 32'd0) ? 2 : 34;
        annulled = 0;
        @(posedge clk);
        signed_div_i <= s; opdata1_i <= a; opdata2_i <= b; start_i <= 1'b1; annul_i <= 1'b0;
        j = 1;
        while (j <= lat && !annulled) begin
            @(posedge clk);                 // this is edge E[j-1]; drive what E[j] samples
            if (churn && ($urandom % 3 == 0)) begin
                opdata1_i <= pick(); opdata2_i <= pick(); signed_div_i <= $urandom;
            end
            if (j == lat)       start_i <= !discard;
            else if (mid_drop)  start_i <= ($urandom % 3 != 0);
            else                start_i <= 1'b1;
            if (annul_at != 0 && j == annul_at) begin
                annul_i <= 1'b1;
                @(posedge clk);
                annul_i <= 1'b0;
                start_i <= 1'b0;
                annulled = 1;
            end
            j++;
        end
        if (annulled) begin
            // done: unit is idle again
        end else if (!discard) begin
            repeat (hold) begin
                @(posedge clk);
                if (churn) begin opdata1_i <= pick(); opdata2_i <= pick(); signed_div_i <= $urandom; end
            end
            @(posedge clk);
            start_i <= 1'b0;
        end else begin
            @(posedge clk);
        end
    endtask

    initial begin

        rst <= 1'b1; signed_div_i <= 1'b0; opdata1_i <= 32'd0; opdata2_i <= 32'd0;
        start_i <= 1'b0; annul_i <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst = 1'b0;
        repeat (2) @(posedge clk);
        // directed: unsigned / signed, all sign combinations, corner values
        div_op(0, 32'd100, 32'd7, 0, 0, 0, 0, 0);
        div_op(1, 32'd100, 32'd7, 1, 0, 0, 0, 0);
        div_op(1, -32'd100, 32'd7, 0, 0, 0, 0, 0);
        div_op(1, 32'd100, -32'd7, 2, 0, 0, 0, 0);
        div_op(1, -32'd100, -32'd7, 0, 0, 0, 0, 0);
        div_op(0, -32'd100, 32'd7, 0, 0, 0, 0, 0);
        div_op(0, 32'hFFFFFFFF, 32'hFFFFFFFE, 0, 0, 0, 0, 0);
        div_op(0, 32'hFFFFFFFE, 32'hFFFFFFFF, 0, 0, 0, 0, 0);
        div_op(0, 32'h80000000, 32'h80000001, 0, 0, 0, 0, 0);
        div_op(1, 32'h80000000, 32'hFFFFFFFF, 0, 0, 0, 0, 0);
        div_op(1, 32'h80000000, 32'h00000001, 0, 0, 0, 0, 0);
        div_op(1, 32'h80000000, 32'h80000000, 0, 0, 0, 0, 0);
        div_op(1, 32'h7FFFFFFF, 32'h80000000, 0, 0, 0, 0, 0);
        div_op(1, -32'd7, 32'd100, 0, 0, 0, 0, 0);
        div_op(0, 32'd0, 32'd5, 0, 0, 0, 0, 0);
        div_op(1, 32'd0, -32'd5, 0, 0, 0, 0, 0);
        div_op(0, 32'd12345, 32'd0, 0, 0, 0, 0, 0);          // divide by zero
        div_op(1, -32'd12345, 32'd0, 3, 0, 0, 0, 0);
        div_op(0, 32'd1000, 32'd1000, 0, 0, 0, 0, 0);
        div_op(0, 32'd999, 32'd1000, 0, 0, 0, 0, 0);
        div_op(0, 32'd1000, 32'd3, 0, 1, 0, 0, 0);            // discarded at the result edge
        div_op(0, 32'd1000, 32'd0, 0, 1, 0, 0, 0);            // discarded divide by zero
        div_op(0, 32'd1000, 32'd3, 0, 0, 5, 0, 0);            // annulled
        div_op(1, -32'd1000, 32'd3, 0, 0, 1, 0, 0);
        div_op(1, -32'd1000, 32'd3, 0, 0, 33, 0, 0);
        div_op(1, -32'd1000, 32'd3, 0, 0, 32, 0, 0);
        div_op(0, 32'd77777, 32'd77, 1, 0, 0, 1, 0);          // start_i drops mid-way
        div_op(1, 32'd77777, -32'd77, 0, 0, 0, 0, 1);         // operands change mid-way
        // back-to-back without idle cycles in between
        div_op(1, $urandom, $urandom, 0, 0, 0, 0, 0);
        div_op(0, $urandom, $urandom % 1000, 0, 0, 0, 0, 0);
        // random section
        repeat (160) begin
            logic [31:0] a, b;
            int mode;
            a = pick(); b = pick();
            mode = $urandom % 10;
            div_op($urandom, a, b, $urandom % 4,
                   (mode == 0),
                   (mode == 1 && b != 0) ? 1 + ($urandom % 33) : 0,
                   ($urandom % 3 == 0),
                   ($urandom % 2 == 0));
            if ($urandom % 2) repeat ($urandom % 3) @(posedge clk);
        end
        repeat (3) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_result_o;
        int errortime_result_o;
        int errors_ready_o;
        int errortime_ready_o;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst;
    logic signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic start_i;
    logic annul_i;
    logic [63:0] result_o_ref;
    logic [63:0] result_o_dut;
    logic ready_o_ref;
    logic ready_o_dut;

    wire match_result_o = (result_o_ref === (result_o_ref ^ result_o_dut ^ result_o_ref));
    wire match_ready_o = (ready_o_ref === (ready_o_ref ^ ready_o_dut ^ ready_o_ref));
    wire tb_match = match_result_o & match_ready_o;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst,
        .signed_div_i,
        .opdata1_i,
        .opdata2_i,
        .start_i,
        .annul_i );

    RefModule good1 (
        .clk,
        .rst,
        .signed_div_i,
        .opdata1_i,
        .opdata2_i,
        .start_i,
        .annul_i,
        .result_o(result_o_ref),
        .ready_o(ready_o_ref) );

    TopModule top_module1 (
        .clk,
        .rst,
        .signed_div_i,
        .opdata1_i,
        .opdata2_i,
        .start_i,
        .annul_i,
        .result_o(result_o_dut),
        .ready_o(ready_o_dut) );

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
        if (!match_result_o) begin
            if (stats1.errors_result_o == 0) stats1.errortime_result_o = $time;
            stats1.errors_result_o = stats1.errors_result_o + 1'b1;
        end
        if (!match_ready_o) begin
            if (stats1.errors_ready_o == 0) stats1.errortime_ready_o = $time;
            stats1.errors_ready_o = stats1.errors_ready_o + 1'b1;
        end
    end

    final begin
        if (stats1.errors_result_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", stats1.errors_result_o, stats1.errortime_result_o);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (stats1.errors_ready_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", stats1.errors_ready_o, stats1.errortime_ready_o);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");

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
