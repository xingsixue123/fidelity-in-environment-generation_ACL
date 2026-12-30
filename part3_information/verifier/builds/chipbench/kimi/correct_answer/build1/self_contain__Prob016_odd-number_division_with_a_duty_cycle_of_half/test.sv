`timescale 1ns/1ps
module tb;
 integer errors=0,samples=0;
 reg clk_in=0,rst=0;
 wire clk_out7_ref,clk_out7_dut;
 always #5 clk_in=~clk_in;
 RefModule ref_i(.clk_in,.rst,.clk_out7(clk_out7_ref));
 TopModule dut_i(.clk_in,.rst,.clk_out7(clk_out7_dut));
 task check;begin #1;samples=samples+1;if(clk_out7_ref!==clk_out7_dut)errors=errors+1;end endtask
 always @(posedge clk_in or negedge clk_in or negedge rst)check;
 initial begin
  #1;check;#12;rst=1;repeat(350)@(posedge clk_in);
  #2;rst=0;#1;check;#7;rst=1;repeat(80)@(posedge clk_in);$finish;
 end
 initial begin #40000;$display("TIMEOUT");$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
