`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,a; logic match_ref,match_dut; integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.a,.match(match_ref)); TopModule dut(.clk,.rst_n,.a,.match(match_dut));
  always @(posedge clk) begin #1; samples++; if(match_dut!==match_ref) errors++; end
  initial begin
    rst_n=0;a=0; #3; samples++; if(match_dut!==match_ref) errors++; @(negedge clk);rst_n=1;
    for(i=0;i<1500;i++) begin @(negedge clk); a=($urandom%4==0)?(($urandom%5==0)?1'b0:1'b1):$urandom&1; end
    @(negedge clk);a=0; @(negedge clk);a=1;@(negedge clk);a=1;@(negedge clk);a=1;@(negedge clk);a=0;@(negedge clk);a=0;@(negedge clk);a=0;@(negedge clk);a=1;@(negedge clk);a=0;
    #2 $finish;
  end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
