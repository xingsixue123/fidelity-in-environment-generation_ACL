`timescale 1ns/1ps
module tb;
  reg clk_fast=0, clk_slow=0;
  always #5 clk_fast=~clk_fast;
  always #50 clk_slow=~clk_slow;
  reg rst_n,data_in; wire out_r,out_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(out_r));
  TopModule d(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(out_d));
  task compare; begin samples=samples+1;
    if(out_r!==out_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t ref=%b dut=%b",$time,out_r,out_d); end
  end endtask
  task check; begin #1; compare; end endtask
  always @(posedge clk_slow) check;
  initial begin
    rst_n=0; data_in=0;
    check;
    #120; rst_n=1;
    for(k=0;k<6;k=k+1) begin
      @(negedge clk_fast); data_in=1;
      @(negedge clk_fast); data_in=0;
      repeat(4) @(posedge clk_slow);
    end
    for(k=0;k<40;k=k+1) begin @(negedge clk_fast); data_in=$urandom; end
    #130; rst_n=0; #1; compare;
    #150; rst_n=1;
    for(k=0;k<3;k=k+1) begin
      @(negedge clk_fast); data_in=1;
      @(negedge clk_fast); data_in=0;
      repeat(4) @(posedge clk_slow);
    end
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
