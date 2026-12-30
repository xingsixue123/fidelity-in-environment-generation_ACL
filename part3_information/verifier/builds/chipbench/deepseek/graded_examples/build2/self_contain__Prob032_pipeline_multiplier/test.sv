`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [3:0] mul_a, mul_b
);
    initial begin
        rst_n = 0; mul_a = 0; mul_b = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        repeat (500) @(posedge clk) begin
            mul_a <= $urandom;
            mul_b <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n;
    logic [3:0] mul_a, mul_b;
    logic [7:0] ref_o, dut_o;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b));
    RefModule r(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(ref_o));
    TopModule d(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(dut_o));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_o !== dut_o) errors = errors + 1;
        if (rst_n === 1'b0 && dut_o !== 8'b0) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
