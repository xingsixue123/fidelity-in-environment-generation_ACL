`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic [7:0] in_A, in_B,
    output logic [1:0] in_operation
);
    initial begin
        in_A = 0; in_B = 0; in_operation = 0;
        @(posedge clk);
        repeat (3000) @(posedge clk) begin
            in_A <= $urandom;
            in_B <= $urandom;
            in_operation <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic [7:0] in_A, in_B;
    logic [1:0] in_operation;
    logic [7:0] ref_o, dut_o;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .in_A(in_A), .in_B(in_B), .in_operation(in_operation));
    RefModule r(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(ref_o));
    TopModule d(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(dut_o));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_o !== dut_o) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
