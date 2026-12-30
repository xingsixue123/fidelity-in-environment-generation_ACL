`timescale 1ns/1ps
module tb;
reg rst_n,data_in;
wire data_out_ref,data_out_dut;
reg clk_fast=0,clk_slow=0; always #1 clk_fast=~clk_fast; always #10 clk_slow=~clk_slow;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.data_in(data_in),.clk_fast(clk_fast),.clk_slow(clk_slow),.data_out(data_out_ref));
TopModule dut(.rst_n(rst_n),.data_in(data_in),.clk_fast(clk_fast),.clk_slow(clk_slow),.data_out(data_out_dut));
task sample;begin #1;samples=samples+1;if({data_out_ref} !== {data_out_dut}) errors=errors+1;end endtask
initial begin
  rst_n=0;data_in=0;
  fork
    begin repeat(1000) begin @(posedge clk_slow or negedge clk_slow);if(rst_n)sample;end end
    begin
      #3;rst_n=1;
      repeat(8) begin @(negedge clk_fast);data_in=1;@(negedge clk_fast);data_in=0;repeat(5) @(posedge clk_slow);end
      rst_n=0;#1 sample;$finish;
    end
  join
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
