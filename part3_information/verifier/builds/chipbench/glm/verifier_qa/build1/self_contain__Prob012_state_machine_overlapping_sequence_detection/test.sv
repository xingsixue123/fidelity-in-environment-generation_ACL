`timescale 1ps/1ps
module tb;
  reg clk=0,rst,data; logic flag_ref,flag_dut; integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst,.data,.flag(flag_ref)); TopModule dut(.clk,.rst,.data,.flag(flag_dut));
  always @(posedge clk) begin #1; samples++; if(flag_dut!==flag_ref) errors++; end
  initial begin
    rst=0;data=0;#3;samples++;if(flag_dut!==flag_ref)errors++; @(negedge clk);rst=1;
    for(i=0;i<1200;i++) begin @(negedge clk); data=($urandom%3==0)?1'b1:$urandom&1; end
    @(negedge clk);data=1;@(negedge clk);data=0;@(negedge clk);data=1;@(negedge clk);data=1;@(negedge clk);data=0;@(negedge clk);data=1;@(negedge clk);data=1;@(negedge clk);data=1;
    #2 $finish;
  end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
