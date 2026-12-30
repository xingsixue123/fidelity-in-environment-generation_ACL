`timescale 1ps/1ps
module tb;
  reg clk_in=0,rst; logic out_ref,out_dut; integer errors=0,samples=0,i;
  always #5 clk_in=~clk_in;
  RefModule u_ref(.clk_in,.rst,.clk_out7(out_ref)); TopModule dut(.clk_in,.rst,.clk_out7(out_dut));
  always @(posedge clk_in) begin #1; samples++; if(out_dut!==out_ref) errors++; end
  always @(negedge clk_in) begin #1; samples++; if(out_dut!==out_ref) errors++; end
  initial begin rst=0;#3;samples++;if(out_dut!==out_ref)errors++;@(negedge clk_in);rst=1;for(i=0;i<160;i++)@(negedge clk_in);#2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
