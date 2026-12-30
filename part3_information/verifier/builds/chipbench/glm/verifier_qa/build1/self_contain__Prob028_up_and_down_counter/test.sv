`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,mode; logic zero_ref,zero_dut; logic [3:0] num_ref,num_dut; integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.mode,.number(num_ref),.zero(zero_ref)); TopModule dut(.clk,.rst_n,.mode,.number(num_dut),.zero(zero_dut));
  always @(posedge clk) begin #1; samples++; if(num_dut!==num_ref||zero_dut!==zero_ref) errors++; end
  initial begin rst_n=0;mode=0;#3;samples++;if(num_dut!==num_ref||zero_dut!==zero_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<100;i++) begin @(negedge clk); mode=(i<15)?0:(i<25)?1:($urandom&1); end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
