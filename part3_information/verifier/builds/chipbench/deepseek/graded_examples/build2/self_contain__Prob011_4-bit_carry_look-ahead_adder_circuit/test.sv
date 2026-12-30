`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic [3:0] A_in, B_in,
    output logic C_1
);
    integer i;
    initial begin
        A_in = 0; B_in = 0; C_1 = 0;
        @(posedge clk);
        for (i = 0; i < 80; i = i + 1) begin
            @(posedge clk);
            A_in <= $urandom; B_in <= $urandom; C_1 <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic [3:0] A_in, B_in;
    logic C_1;
    logic [3:0] S_r, S_d;
    logic CO_r, CO_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .A_in(A_in), .B_in(B_in), .C_1(C_1));
    RefModule r(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_r), .CO(CO_r));
    TopModule d(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_d), .CO(CO_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({S_r, CO_r} !== {S_d, CO_d}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
