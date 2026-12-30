`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic [7:0] A
);
    integer i;
    initial begin
        A = 0;
        @(posedge clk);
        for (i = 0; i < 300; i = i + 1) begin
            @(posedge clk);
            A <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic [7:0] A;
    logic [15:0] ref_b, dut_b;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .A(A));
    RefModule r(.A(A), .B(ref_b));
    TopModule d(.A(A), .B(dut_b));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_b !== dut_b) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
