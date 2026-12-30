`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  [7:0] A;
    reg  [7:0] B;
    reg  vld_in;
    wire [15:0] lcm_out_ref;
    wire [15:0] lcm_out_dut;
    wire [7:0] mcd_out_ref;
    wire [7:0] mcd_out_dut;
    wire vld_out_ref;
    wire vld_out_dut;
    wire [15:0] lcm_out_alt;
    wire [7:0] mcd_out_alt;
    wire vld_out_alt;

    integer errors = 0;      // number of mismatching samples
    integer errors_main = 0, errors_alt = 0;   // vs. the two accepted readings
    integer samples = 0;     // number of samples compared
    integer err_lcm_out = 0, errt_lcm_out = 0;
    reg en_lcm_out = 1'b1;     // per-output compare enable
    integer err_mcd_out = 0, errt_mcd_out = 0;
    reg en_mcd_out = 1'b1;     // per-output compare enable
    integer err_vld_out = 0, errt_vld_out = 0;
    reg en_vld_out = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
    RefModule #(.ALT(1)) good2 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_alt), .mcd_out(mcd_out_alt), .vld_out(vld_out_alt));   // second accepted reading of the task
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));

    task check;
        reg bad, bad_alt;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_lcm_out && (lcm_out_ref !== (lcm_out_ref ^ lcm_out_dut ^ lcm_out_ref))) begin
                    if (err_lcm_out == 0) errt_lcm_out = $time;
                    err_lcm_out = err_lcm_out + 1; bad = 1'b1;
                end
                if (en_mcd_out && (mcd_out_ref !== (mcd_out_ref ^ mcd_out_dut ^ mcd_out_ref))) begin
                    if (err_mcd_out == 0) errt_mcd_out = $time;
                    err_mcd_out = err_mcd_out + 1; bad = 1'b1;
                end
                if (en_vld_out && (vld_out_ref !== (vld_out_ref ^ vld_out_dut ^ vld_out_ref))) begin
                    if (err_vld_out == 0) errt_vld_out = $time;
                    err_vld_out = err_vld_out + 1; bad = 1'b1;
                end
                bad_alt = 1'b0;
                if (en_lcm_out && (lcm_out_alt !== (lcm_out_alt ^ lcm_out_dut ^ lcm_out_alt))) bad_alt = 1'b1;
                if (en_mcd_out && (mcd_out_alt !== (mcd_out_alt ^ mcd_out_dut ^ mcd_out_alt))) bad_alt = 1'b1;
                if (en_vld_out && (vld_out_alt !== (vld_out_alt ^ vld_out_dut ^ vld_out_alt))) bad_alt = 1'b1;
                if (bad) errors_main = errors_main + 1;
                if (bad_alt) errors_alt = errors_alt + 1;
                samples = samples + 1;
                errors = (errors_main < errors_alt) ? errors_main : errors_alt;
            end
        end
    endtask


    integer i, gap;
    reg [7:0] a, b;
    task one;
        input [7:0] ta, tb;
        begin
            #1 vld_in = 1'b1; A = ta; B = tb;
            @(posedge clk);
            #1 vld_in = 1'b0; A = $random; B = $random;       // inputs are only valid with vld_in
            while (vld_out_ref !== 1'b1) begin
                @(posedge clk); #1 A = $random; B = $random;
            end
            @(posedge clk);                                    // vld_out falls
            gap = {$random} % 4;
            repeat (gap) @(posedge clk);
            @(posedge clk);
        end
    endtask
    function [7:0] nz;
        input integer dummy;
        reg [7:0] v;
        begin
            case ({$random} % 6)
                0: v = 1 + {$random} % 15;
                1: v = 8'd255;
                2: v = 8'd1 << ({$random} % 8);
                default: v = $random;
            endcase
            if (v == 8'd0) v = 8'd1;
            nz = v;
        end
    endfunction
    initial begin
        rst_n = 1'b0; vld_in = 1'b0; A = 8'd0; B = 8'd0;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst_n = 1'b1;
        @(posedge clk);
        one(8'd12, 8'd18); one(8'd18, 8'd12); one(8'd7, 8'd7); one(8'd1, 8'd1); one(8'd255, 8'd254);
        one(8'd17, 8'd5); one(8'd128, 8'd64); one(8'd1, 8'd255); one(8'd255, 8'd1); one(8'd100, 8'd75);
        for (i = 0; i < 400; i = i + 1) begin
            a = nz(0); b = nz(0);
            if (({$random} % 6) == 0) b = a;
            if (({$random} % 6) == 0) b = a * (1 + {$random} % 4);
            if (b == 8'd0) b = 8'd3;
            one(a, b);
            if (({$random} % 40) == 0) begin
                // reset (style not specified) in the middle of a computation
                #1 vld_in = 1'b1; A = nz(0); B = nz(0);
                @(posedge clk); #1 vld_in = 1'b0;
                repeat ({$random} % 4) @(posedge clk);
                #3 rst_n = 1'b0; chk = 1'b0;
                @(posedge clk); #1 chk = 1'b1;
                @(posedge clk); #3 rst_n = 1'b1;
                @(posedge clk);
            end
        end
        #1 $finish;
    end


    final begin
        if (err_lcm_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "lcm_out", err_lcm_out, errt_lcm_out);
        else $display("Hint: Output '%s' has no mismatches.", "lcm_out");
        if (err_mcd_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mcd_out", err_mcd_out, errt_mcd_out);
        else $display("Hint: Output '%s' has no mismatches.", "mcd_out");
        if (err_vld_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "vld_out", err_vld_out, errt_vld_out);
        else $display("Hint: Output '%s' has no mismatches.", "vld_out");
        $display("Hint: per-output hints refer to reading 1; mismatches vs reading 1: %0d, vs reading 2: %0d (a design must match one reading)", errors_main, errors_alt);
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
