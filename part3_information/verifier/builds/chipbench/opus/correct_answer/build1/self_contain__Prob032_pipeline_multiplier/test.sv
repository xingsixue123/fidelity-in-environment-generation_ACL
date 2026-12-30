`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  [3:0] mul_a;
    reg  [3:0] mul_b;
    wire [7:0] mul_out_ref;
    wire [7:0] mul_out_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_mul_out = 0, errt_mul_out = 0;
    reg en_mul_out = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_mul_out && (mul_out_ref !== (mul_out_ref ^ mul_out_dut ^ mul_out_ref))) begin
                    if (err_mul_out == 0) errt_mul_out = $time;
                    err_mul_out = err_mul_out + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        rst_n = 1'b0; mul_a = 4'd0; mul_b = 4'd0;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst_n = 1'b1;
        for (i = 0; i < 256; i = i + 1) @(posedge clk) begin mul_a <= i[7:4]; mul_b <= i[3:0]; end
        for (i = 0; i < 3000; i = i + 1) begin
            @(posedge clk) begin mul_a <= $random; mul_b <= $random; end
            if (({$random} % 200) == 0) begin
                // asynchronous reset; operands are 0 at every edge while reset is low
                #3 rst_n = 1'b0; mul_a = 4'd0; mul_b = 4'd0;
                repeat (1 + {$random} % 2) @(posedge clk);
                #3 rst_n = 1'b1;
            end
        end
        @(posedge clk); @(posedge clk); @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_mul_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", err_mul_out, errt_mul_out);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");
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
