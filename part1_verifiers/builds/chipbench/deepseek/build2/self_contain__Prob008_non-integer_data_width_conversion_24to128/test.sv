`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,valid_in; reg [23:0] data_in;
  wire valid_out_r,valid_out_d; wire [127:0] data_out_r,data_out_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_r),.data_out(data_out_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_d),.data_out(data_out_d));
  task check; begin #1; samples=samples+1;
    if({valid_out_r,data_out_r}!=={valid_out_d,data_out_d}) begin errors=errors+1;
      if(errors<6) $display("Mismatch time=%0t valid=%b ref=%h dut=%h",$time,valid_out_r,data_out_r,data_out_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; valid_in=0; data_in=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    for(k=0;k<16;k=k+1) begin @(negedge clk); valid_in=1; data_in=24'h010000 + k; end
    @(negedge clk); valid_in=0;
    for(k=0;k<3000;k=k+1) begin @(negedge clk); valid_in=$urandom; data_in=$urandom; end
    for(k=0;k<16;k=k+1) begin @(negedge clk); valid_in=1; data_in=$urandom; end
    @(negedge clk); rst_n=0; valid_in=1; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(20) begin @(negedge clk); valid_in=1; data_in=$urandom; end
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
