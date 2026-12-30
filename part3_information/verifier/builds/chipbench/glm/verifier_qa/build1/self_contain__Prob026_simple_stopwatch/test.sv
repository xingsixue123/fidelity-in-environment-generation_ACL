`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n; logic [5:0] sec_ref,sec_dut,min_ref,min_dut; integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.second(sec_ref),.minute(min_ref)); TopModule dut(.clk,.rst_n,.second(sec_dut),.minute(min_dut));
  always @(posedge clk) begin #1; samples++; if(sec_dut!==sec_ref||min_dut!==min_ref) errors++; end
  initial begin rst_n=0;#3;samples++;if(sec_dut!==sec_ref||min_dut!==min_ref)errors++;@(negedge clk);rst_n=1;for(i=0;i<3700;i++)@(negedge clk);#2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
