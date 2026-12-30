`timescale 1ns/1ps
module tb;
    reg [7:0] A;
    wire [15:0] ref_b, dut_b;
    integer errors=0, samples=0, i;
    RefModule r(.A(A),.B(ref_b));
    TopModule d(.A(A),.B(dut_b));
    initial begin
        for (i=0; i<256; i=i+1) begin
            A=i; #1; samples=samples+1;
            if (ref_b !== (ref_b ^ dut_b ^ ref_b)) errors=errors+1;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
