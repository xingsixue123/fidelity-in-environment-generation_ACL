`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [7:0] a, b, c
);
    initial begin
        rst_n = 0; a = 0; b = 0; c = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        repeat (1200) @(posedge clk) begin
            a <= $urandom; b <= $urandom; c <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n;
    logic [7:0] a, b, c, ref_d, dut_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c));
    RefModule r(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(ref_d));
    TopModule d(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(dut_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_d !== dut_d) errors = errors + 1;
        if (rst_n === 1'b0 && dut_d !== 8'd0) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
