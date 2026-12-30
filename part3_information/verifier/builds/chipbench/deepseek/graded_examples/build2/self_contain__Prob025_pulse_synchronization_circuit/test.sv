`timescale 1ps/1ps
module stimulus_gen (
    input clk_fast,
    input clk_slow,
    output logic rst_n,
    output logic data_in
);
    integer k;
    initial begin
        rst_n = 0; data_in = 0;
        repeat (4) @(posedge clk_slow);
        rst_n <= 1;
        for (k = 0; k < 20; k = k + 1) begin
            repeat (20) @(posedge clk_fast);
            @(posedge clk_fast); data_in <= 1'b1;
            @(posedge clk_fast); data_in <= 1'b0;
        end
        repeat (100) @(posedge clk_fast);
        #1 $finish;
    end
endmodule

module tb;
    reg clk_fast = 0;
    reg clk_slow = 0;
    always #5  clk_fast = ~clk_fast;
    always #50 clk_slow = ~clk_slow;
    logic rst_n, data_in, ref_o, dut_o;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in));
    RefModule r(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(ref_o));
    TopModule d(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(dut_o));
    always @(posedge clk_fast) begin #1; samples = samples + 1; if (ref_o !== dut_o) errors = errors + 1; end
    always @(negedge clk_fast) begin #1; samples = samples + 1; if (ref_o !== dut_o) errors = errors + 1; end
    always @(posedge clk_slow) begin #1; samples = samples + 1; if (ref_o !== dut_o) errors = errors + 1; end
    always @(negedge clk_slow) begin #1; samples = samples + 1; if (ref_o !== dut_o) errors = errors + 1; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #3000000; $display("TIMEOUT"); $finish; end
endmodule
