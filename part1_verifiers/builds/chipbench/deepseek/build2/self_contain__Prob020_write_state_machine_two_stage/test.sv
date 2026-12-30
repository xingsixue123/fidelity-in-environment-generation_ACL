`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst,data; wire flag_r,flag_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst(rst),.data(data),.flag(flag_r));
  TopModule d(.clk(clk),.rst(rst),.data(data),.flag(flag_d));
  task check; begin #1; samples=samples+1;
    if(flag_r!==flag_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t data=%b ref=%b dut=%b",$time,data,flag_r,flag_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst=0; data=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst=1;
    repeat(10) begin @(negedge clk); data=1; end
    repeat(5) begin @(negedge clk); data=0; end
    for(k=0;k<3000;k=k+1) begin @(negedge clk); data=$urandom; end
    @(negedge clk); rst=0; data=1; repeat(2) @(negedge clk); #1;
    @(negedge clk); rst=1; repeat(20) begin @(negedge clk); data=$urandom; end
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
