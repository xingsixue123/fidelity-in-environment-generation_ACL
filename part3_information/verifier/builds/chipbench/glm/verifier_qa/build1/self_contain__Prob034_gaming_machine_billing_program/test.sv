`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,set,boost; reg [9:0] money; logic [9:0] rem_ref,rem_dut; logic y_ref,y_dut,r_ref,r_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.money,.set,.boost,.remain(rem_ref),.yellow(y_ref),.red(r_ref));
  TopModule dut(.clk,.rst_n,.money,.set,.boost,.remain(rem_dut),.yellow(y_dut),.red(r_dut));
  always @(posedge clk) begin #1; samples++; if(rem_dut!==rem_ref||y_dut!==y_ref||r_dut!==r_ref) errors++; end
  initial begin rst_n=0;money=0;set=0;boost=0;#3;samples++;if(rem_dut!==rem_ref||y_dut!==y_ref||r_dut!==r_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<1500;i++) begin @(negedge clk); money=$urandom&1023; set=(i%20==0)||(i%37==0); boost=$urandom&1; end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
