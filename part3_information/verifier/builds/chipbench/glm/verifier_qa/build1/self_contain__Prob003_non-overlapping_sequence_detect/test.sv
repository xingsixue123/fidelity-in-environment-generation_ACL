`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,data; logic match_ref,match_dut,not_match_ref,not_match_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.data,.match(match_ref),.not_match(not_match_ref));
  TopModule dut(.clk,.rst_n,.data,.match(match_dut),.not_match(not_match_dut));
  always @(posedge clk) begin #1; samples++; if(match_dut!==match_ref || not_match_dut!==not_match_ref) errors++; end
  initial begin
    rst_n=0;data=0; #3; samples++; if(match_dut!==match_ref||not_match_dut!==not_match_ref) errors++; @(negedge clk);rst_n=1;
    for(i=0;i<1200;i++) begin @(negedge clk); data=(i%7==0)?1'b0:$urandom&1; end
    #2 $finish;
  end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
