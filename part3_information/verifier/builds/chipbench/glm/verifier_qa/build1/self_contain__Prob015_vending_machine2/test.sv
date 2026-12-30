`timescale 1ps/1ps
module tb;
  reg clk=0,rst,d1,d2,sel; logic o1_ref,o1_dut,o2_ref,o2_dut,o3_ref,o3_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst,.d1,.d2,.sel,.out1(o1_ref),.out2(o2_ref),.out3(o3_ref));
  TopModule dut(.clk,.rst,.d1,.d2,.sel,.out1(o1_dut),.out2(o2_dut),.out3(o3_dut));
  always @(posedge clk) begin #1; samples++; if(o1_dut!==o1_ref||o2_dut!==o2_ref||o3_dut!==o3_ref) errors++; end
  initial begin rst=0;d1=0;d2=0;sel=0;#3;samples++;if(o1_dut!==o1_ref||o2_dut!==o2_ref||o3_dut!==o3_ref)errors++;@(negedge clk);rst=1;
    for(i=0;i<1000;i++) begin @(negedge clk); d1=$urandom&1; d2=$urandom&1; sel=$urandom&1; end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
