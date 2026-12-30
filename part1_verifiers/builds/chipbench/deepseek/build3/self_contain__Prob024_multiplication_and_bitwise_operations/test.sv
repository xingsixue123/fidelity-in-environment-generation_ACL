`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [7:0] A; wire [15:0] B1,B2; integer errors=0,samples=0,i;
    RefModule r(.A(A),.B(B1)); TopModule d(.A(A),.B(B2));
    always @(posedge clk) begin #1; samples=samples+1; if(B1!==B2) begin errors=errors+1; if(errors<5) $display("bad A=%h ref=%h dut=%h",A,B1,B2); end end
    initial begin A=0; for(i=0;i<256;i=i+1) begin @(negedge clk); A=i[7:0]; end repeat(3) @(negedge clk); $finish; end
    initial begin #10000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
