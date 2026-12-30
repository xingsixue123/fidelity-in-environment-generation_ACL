`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst,d1,d2,sel; wire out1_r,out2_r,out3_r,out1_d,out2_d,out3_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_r),.out2(out2_r),.out3(out3_r));
  TopModule d(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_d),.out2(out2_d),.out3(out3_d));
  task check; begin #1; samples=samples+1;
    if({out1_r,out2_r,out3_r}!=={out1_d,out2_d,out3_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t ref=%b%b%b dut=%b%b%b",$time,out1_r,out2_r,out3_r,out1_d,out2_d,out3_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst=0; d1=0; d2=0; sel=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst=1;
    @(negedge clk); d1=1; d2=0; sel=0; repeat(3) @(negedge clk);
    @(negedge clk); d1=0; repeat(3) @(negedge clk);
    @(negedge clk); d1=1; d2=1; sel=1; repeat(4) @(negedge clk);
    @(negedge clk); d1=0; d2=1; repeat(6) @(negedge clk);
    for(k=0;k<4000;k=k+1) begin
      @(negedge clk); d1=$urandom; d2=$urandom; sel=$urandom;
    end
    @(negedge clk); rst=0; d1=1; d2=1; sel=0; repeat(2) @(negedge clk);
    @(negedge clk); rst=1; repeat(30) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
