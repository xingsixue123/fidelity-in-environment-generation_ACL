`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,set; reg [3:0] set_num; logic zero_ref,zero_dut; logic [3:0] num_ref,num_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.set,.set_num,.zero(zero_ref),.number(num_ref)); TopModule dut(.clk,.rst_n,.set,.set_num,.zero(zero_dut),.number(num_dut));
  always @(posedge clk) begin #1; samples++; if(num_dut!==num_ref||zero_dut!==zero_ref) errors++; end
  initial begin rst_n=0;set=0;set_num=0;#3;samples++;if(num_dut!==num_ref||zero_dut!==zero_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<500;i++) begin @(negedge clk); set=($urandom%6)==0; set_num=$urandom&15; end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
