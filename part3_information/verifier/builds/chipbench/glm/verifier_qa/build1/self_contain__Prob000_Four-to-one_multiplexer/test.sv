`timescale 1ps/1ps
module tb;
  reg clk=0; reg [1:0] d0,d1,d2,d3,sel; logic [1:0] mux_out_ref,mux_out_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_ref)); TopModule dut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_dut));
  always @(posedge clk) begin #1; samples++; if(mux_out_dut!==mux_out_ref) errors++; end
  initial begin
    for(i=0;i<1000;i++) begin @(negedge clk); d0=$urandom&3; d1=$urandom&3; d2=$urandom&3; d3=$urandom&3; sel=$urandom&3; end
    #2 $finish;
  end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
