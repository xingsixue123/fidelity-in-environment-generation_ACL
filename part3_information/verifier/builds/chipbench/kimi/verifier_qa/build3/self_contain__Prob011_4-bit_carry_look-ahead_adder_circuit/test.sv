`timescale 1ns/1ps
module tb;
    reg [3:0] A_in, B_in;
    reg C_1;
    wire [3:0] ref_s, dut_s;
    wire ref_co, dut_co;
    integer errors=0, samples=0, i;
    RefModule r(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(ref_s),.CO(ref_co));
    TopModule d(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(dut_s),.CO(dut_co));
    initial begin
        for (i=0; i<1024; i=i+1) begin
            {A_in,B_in,C_1}=i; #1; samples=samples+1;
            if ({ref_co,ref_s} !== ({ref_co,ref_s}^{dut_co,dut_s}^{ref_co,ref_s})) errors=errors+1;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
