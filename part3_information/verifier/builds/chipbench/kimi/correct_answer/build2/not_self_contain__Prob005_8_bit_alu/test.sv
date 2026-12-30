`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk; reg [7:0] in_A=0,in_B=0; reg [1:0] in_operation=0;
  wire [7:0] out_c,rout_c; integer errors=0,samples=0,i,j;
  RefModule refm(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(rout_c)); TopModule dut(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c));
  always @(negedge clk) begin samples=samples+1; if(out_c!==rout_c) errors=errors+1; end
  initial begin
    for(i=0;i<4;i=i+1) begin
      for(j=0;j<256;j=j+1) begin @(posedge clk); in_operation<=i; in_A<=j; in_B<=255-j; end
      @(posedge clk); in_A<=8'hff; in_B<=1;
    end
    repeat(2) @(posedge clk); $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #20000; $display("TIMEOUT"); $finish; end
endmodule
