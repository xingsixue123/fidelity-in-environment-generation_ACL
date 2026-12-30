`timescale 1ns/1ps
module tb;
reg [1:0] d0,d1,d2,d3,sel;
wire [1:0] mux_out_ref,mux_out_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_ref));
TopModule dut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_dut));
task sample;begin #1;samples=samples+1;if({mux_out_ref} !== {mux_out_dut}) errors=errors+1;end endtask
initial begin
  for(i=0;i<1000;i=i+1) begin d0=$urandom;d1=$urandom;d2=$urandom;d3=$urandom;sel=i[1:0]; sample; end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
