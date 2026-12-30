`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n; wire [5:0] second_r,minute_r,second_d,minute_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.second(second_r),.minute(minute_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.second(second_d),.minute(minute_d));
  task check; begin #1; samples=samples+1;
    if({second_r,minute_r}!=={second_d,minute_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t ref=%d/%d dut=%d/%d",$time,second_r,minute_r,second_d,minute_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    repeat(4000) @(negedge clk);
    @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(100) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
