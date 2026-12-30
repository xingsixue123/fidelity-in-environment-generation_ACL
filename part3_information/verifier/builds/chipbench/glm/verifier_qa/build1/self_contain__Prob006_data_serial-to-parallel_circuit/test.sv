`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,valid_a,data_a; logic ready_ref,ready_dut,valid_ref,valid_dut; logic [5:0] db_ref,db_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.valid_a,.data_a,.ready_a(ready_ref),.valid_b(valid_ref),.data_b(db_ref));
  TopModule dut(.clk,.rst_n,.valid_a,.data_a,.ready_a(ready_dut),.valid_b(valid_dut),.data_b(db_dut));
  always @(posedge clk) begin #1; samples++; if(ready_dut!==ready_ref||valid_dut!==valid_ref||db_dut!==db_ref) errors++; end
  initial begin
    rst_n=0;valid_a=0;data_a=0;#3;samples++;if(ready_dut!==ready_ref||valid_dut!==valid_ref||db_dut!==db_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<600;i++) begin @(negedge clk); valid_a=($urandom%4)!=0; data_a=$urandom&1; end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
