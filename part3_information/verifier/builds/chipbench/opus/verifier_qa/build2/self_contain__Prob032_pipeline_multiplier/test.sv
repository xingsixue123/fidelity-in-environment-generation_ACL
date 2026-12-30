`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic [3:0] mul_a;
    logic [3:0] mul_b;
    wire [7:0] mul_out_ref;
    wire [7:0] mul_out_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_mul_out = 0;
    int errortime_mul_out = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (mul_out_ref !== (mul_out_ref ^ mul_out_dut ^ mul_out_ref)) begin
            if (errors_mul_out == 0) errortime_mul_out = $time;
            errors_mul_out++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; mul_a = 0; mul_b = 0;
        #1 rst_n = 0;
        repeat (3) @(posedge clk);
        @(posedge clk) begin mul_a <= $urandom; mul_b <= $urandom; end   // sampled after the release
        #2 rst_n = 1;
        for (int k = 0; k < 256; k++) @(posedge clk) begin mul_a <= k[7:4]; mul_b <= k[3:0]; end
        repeat (300) @(posedge clk) begin mul_a <= $urandom; mul_b <= $urandom; end
        // asynchronous reset in mid-run; inputs are 0 throughout the reset
        @(posedge clk) begin mul_a <= 0; mul_b <= 0; end
        #2 rst_n = 0;
        repeat (2) @(posedge clk);
        @(posedge clk) begin mul_a <= 4'hF; mul_b <= 4'hF; end
        #2 rst_n = 1;
        repeat (200) @(posedge clk) begin mul_a <= $urandom; mul_b <= $urandom; end
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_mul_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", errors_mul_out, errortime_mul_out);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
