`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n; reg [7:0] data_in; reg valid_a,ready_b;
  wire ready_a_r,valid_b_r,ready_a_d,valid_b_d; wire [9:0] data_out_r,data_out_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_r),.valid_b(valid_b_r),.data_out(data_out_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_d),.valid_b(valid_b_d),.data_out(data_out_d));
  task check; begin #1; samples=samples+1;
    if({ready_a_r,valid_b_r,data_out_r}!=={ready_a_d,valid_b_d,data_out_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t ref=%b%b%h dut=%b%b%h",$time,ready_a_r,valid_b_r,data_out_r,ready_a_d,valid_b_d,data_out_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; data_in=0; valid_a=0; ready_b=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    for(k=0;k<5000;k=k+1) begin
      @(negedge clk); valid_a=$urandom; ready_b=($urandom%4)!=0; data_in=$urandom;
    end
    @(negedge clk); valid_a=1; ready_b=1; data_in=8'h7F;
    repeat(9) begin @(negedge clk); data_in=data_in-1; end
    @(negedge clk); valid_a=0; repeat(5) @(negedge clk);
    @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(10) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
