`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst;
    reg  signed_div_i;
    reg  [31:0] opdata1_i;
    reg  [31:0] opdata2_i;
    reg  start_i;
    reg  annul_i;
    wire [63:0] result_o_ref;
    wire [63:0] result_o_dut;
    wire ready_o_ref;
    wire ready_o_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_result_o = 0, errt_result_o = 0;
    reg en_result_o = 1'b1;     // per-output compare enable
    integer err_ready_o = 0, errt_ready_o = 0;
    reg en_ready_o = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_result_o && (result_o_ref !== (result_o_ref ^ result_o_dut ^ result_o_ref))) begin
                    if (err_result_o == 0) errt_result_o = $time;
                    err_result_o = err_result_o + 1; bad = 1'b1;
                end
                if (en_ready_o && (ready_o_ref !== (ready_o_ref ^ ready_o_dut ^ ready_o_ref))) begin
                    if (err_ready_o == 0) errt_ready_o = $time;
                    err_ready_o = err_ready_o + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, e, k, mode, hold, gap, nops;
    reg [31:0] a, b;
    reg sg, fa, fb;

    function [31:0] rnd_op;
        input integer dummy;
        reg [3:0] s;
        begin
            s = $random;
            case (s)
                0: rnd_op = 32'h8000_0000;
                1: rnd_op = 32'hFFFF_FFFF;
                2: rnd_op = 32'h0000_0001;
                3: rnd_op = {$random} % 16;
                4: rnd_op = -({$random} % 16);
                5: rnd_op = {$random} % 1000;
                6: rnd_op = -({$random} % 1000);
                7: rnd_op = 32'h7FFF_FFFF;
                8: rnd_op = $random >>> ({$random} % 31);
                default: rnd_op = $random;
            endcase
        end
    endfunction

    // one division transaction; returns with the unit idle again
    //  mode 0: normal, operands constant until ready, then held/randomised while start_i=1
    //  mode 1: signed, operands replaced by +/- themselves (same magnitudes) from edge 33 on
    //  mode 2: start_i dropped exactly at the result edge (34, or 2 for divisor 0): discarded
    //  mode 3: annul_i pulse at a random iteration edge (1..33)
    //  mode 4: start_i dropped early and kept low long enough for any design to be idle
    task do_div;
        input [31:0] ta, tb;
        input        tsg;
        input integer tmode;
        integer last;
        begin
            last = (tb == 32'd0) ? 2 : 34;
            if (tb == 32'd0 && (tmode == 1 || tmode == 3 || tmode == 4)) tmode = 0;
            start_i <= 1'b1; opdata1_i <= ta; opdata2_i <= tb; signed_div_i <= tsg; annul_i <= 1'b0;
            @(posedge clk);                         // edge 0: start sampled
            k = 1 + {$random} % 33;                 // edge used by modes 3/4
            hold = {$random} % 5;                   // extra edges with start_i=1 after ready
            for (e = 1; e <= last + hold + 1; e = e + 1) begin
                // inputs for edge e
                if (e > last) begin
                    // result is ready: random operand changes must not affect it
                    opdata1_i <= $random; opdata2_i <= $random;
                    if (e == last + hold + 1) start_i <= 1'b0;
                end
                if (tmode == 1 && e == 33) begin
                    fa = $random; fb = $random;
                    opdata1_i <= fa ? -ta : ta; opdata2_i <= fb ? -tb : tb;
                end
                if (tmode == 1 && e == 34 && ($random & 1)) begin
                    // different signs at edge 34: only the values at edge 33 may matter
                    opdata1_i <= fa ? ta : -ta; opdata2_i <= fb ? -tb : tb;
                end
                if (tmode == 2 && e == last) begin start_i <= 1'b0; end
                if (tmode == 3 && e == k) begin annul_i <= 1'b1; start_i <= ($random & 1); end
                if (tmode == 3 && e == k + 1) begin annul_i <= 1'b0; start_i <= 1'b0; end
                if (tmode == 4 && e == k) start_i <= 1'b0;
                @(posedge clk);
                if ((tmode == 2 && e == last) || (tmode == 3 && e == k + 1)) e = 1000;
            end
            start_i <= 1'b0; annul_i <= 1'b0;
            if (tmode == 4) repeat (40) @(posedge clk);
            gap = {$random} % 4;
            repeat (gap) begin
                @(posedge clk);
                opdata1_i <= $random; opdata2_i <= $random; signed_div_i <= $random;
                annul_i <= (({$random} % 4) == 0);   // annul while idle without start: no effect
            end
            annul_i <= 1'b0;
        end
    endtask

    initial begin
        rst <= 1'b1; start_i <= 1'b0; annul_i <= 1'b0; signed_div_i <= 1'b0;
        opdata1_i <= 32'd0; opdata2_i <= 32'd0;
        @(posedge clk); started = 1'b1;
        @(posedge clk); @(posedge clk);
        rst <= 1'b0;
        @(posedge clk);
        // directed
        do_div(32'd100, 32'd7, 1'b0, 0);
        do_div(32'd100, 32'd7, 1'b1, 0);
        do_div(-32'd100, 32'd7, 1'b1, 0);
        do_div(32'd100, -32'd7, 1'b1, 0);
        do_div(-32'd100, -32'd7, 1'b1, 0);
        do_div(-32'd100, 32'd7, 1'b0, 0);
        do_div(32'hFFFF_FFFF, 32'd1, 1'b0, 0);
        do_div(32'h8000_0000, 32'hFFFF_FFFF, 1'b1, 0);
        do_div(32'd5, 32'd0, 1'b0, 0);
        do_div(-32'd5, 32'd0, 1'b1, 0);
        do_div(32'd5, 32'd0, 1'b0, 2);
        do_div(32'd12345, 32'd17, 1'b1, 1);
        do_div(-32'd12345, 32'd17, 1'b1, 1);
        do_div(32'd99999, 32'd3, 1'b0, 2);
        do_div(32'd99999, 32'd3, 1'b0, 3);
        do_div(32'd99999, 32'd3, 1'b0, 4);
        // back-to-back without idle gap
        start_i <= 1'b1; opdata1_i <= 32'd1000; opdata2_i <= 32'd10; signed_div_i <= 1'b0;
        repeat (35) @(posedge clk);
        start_i <= 1'b0;
        @(posedge clk);
        start_i <= 1'b1; opdata1_i <= 32'd77; opdata2_i <= 32'd0;
        repeat (3) @(posedge clk);
        start_i <= 1'b0;
        @(posedge clk);
        // reset in the middle of a division and while ready
        start_i <= 1'b1; opdata1_i <= 32'd1000; opdata2_i <= 32'd3;
        repeat (10) @(posedge clk);
        rst <= 1'b1;
        @(posedge clk);
        rst <= 1'b0; start_i <= 1'b0;
        @(posedge clk);
        start_i <= 1'b1; opdata1_i <= 32'd1001; opdata2_i <= 32'd3;
        repeat (36) @(posedge clk);
        rst <= 1'b1;                       // start_i still 1
        @(posedge clk);
        @(posedge clk);
        rst <= 1'b0; start_i <= 1'b0;
        @(posedge clk);
        // random transactions
        for (i = 0; i < 320; i = i + 1) begin
            a = rnd_op(0); b = rnd_op(0);
            if (({$random} % 12) == 0) b = 32'd0;
            if (({$random} % 10) == 0) b = a;
            if (({$random} % 10) == 0) a = b * ({$random} % 9);
            sg = $random;
            mode = {$random} % 10;
            if (mode >= 5) mode = 0;
            if (mode == 1) sg = 1'b1;
            do_div(a, b, sg, mode);
        end
        repeat (3) @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_result_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", err_result_o, errt_result_o);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (err_ready_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", err_ready_o, errt_ready_o);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
