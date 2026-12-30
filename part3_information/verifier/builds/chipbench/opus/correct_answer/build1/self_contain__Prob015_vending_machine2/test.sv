`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst;
    reg  d1;
    reg  d2;
    reg  sel;
    wire out1_ref;
    wire out1_dut;
    wire out2_ref;
    wire out2_dut;
    wire out3_ref;
    wire out3_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_out1 = 0, errt_out1 = 0;
    reg en_out1 = 1'b1;     // per-output compare enable
    integer err_out2 = 0, errt_out2 = 0;
    reg en_out2 = 1'b1;     // per-output compare enable
    integer err_out3 = 0, errt_out3 = 0;
    reg en_out3 = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_out1 && (out1_ref !== (out1_ref ^ out1_dut ^ out1_ref))) begin
                    if (err_out1 == 0) errt_out1 = $time;
                    err_out1 = err_out1 + 1; bad = 1'b1;
                end
                if (en_out2 && (out2_ref !== (out2_ref ^ out2_dut ^ out2_ref))) begin
                    if (err_out2 == 0) errt_out2 = $time;
                    err_out2 = err_out2 + 1; bad = 1'b1;
                end
                if (en_out3 && (out3_ref !== (out3_ref ^ out3_dut ^ out3_ref))) begin
                    if (err_out3 == 0) errt_out3 = $time;
                    err_out3 = err_out3 + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, k;
    initial begin
        rst = 1'b0; d1 = 1'b0; d2 = 1'b0; sel = 1'b0;
        @(posedge clk); started = 1'b1;
        @(posedge clk) begin d1 <= 1'b1; end
        @(posedge clk); #3 rst = 1'b1;
        for (i = 0; i < 6000; i = i + 1) begin
            @(posedge clk);
            k = {$random} % 10;
            d1 <= (k < 3) || (k == 9);
            d2 <= (k >= 3 && k < 6) || (k == 9);
            if (({$random} % 6) == 0) sel <= ~sel;
            if (({$random} % 300) == 0 || ((out1_ref || out2_ref) && ({$random} % 30) == 0)) begin
                #3 rst = 1'b0;
                if ($random & 1) begin @(posedge clk); @(posedge clk); #3 rst = 1'b1; end
                else begin #2 rst = 1'b1; end
            end
            if (({$random} % 50) == 0) begin #4 sel <= ~sel; end      // sel change between edges
        end
        @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_out1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", err_out1, errt_out1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (err_out2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", err_out2, errt_out2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (err_out3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", err_out3, errt_out3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");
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
