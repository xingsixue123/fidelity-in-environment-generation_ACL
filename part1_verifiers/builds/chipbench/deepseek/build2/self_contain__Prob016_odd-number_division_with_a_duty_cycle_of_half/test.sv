`timescale 1ns/1ps
module tb;
  reg clk_in=0; always #5 clk_in=~clk_in;
  reg rst; wire out_r,out_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk_in(clk_in),.rst(rst),.clk_out7(out_r));
  TopModule d(.clk_in(clk_in),.rst(rst),.clk_out7(out_d));
  task compare; begin samples=samples+1;
    if(out_r!==out_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t ref=%b dut=%b",$time,out_r,out_d); end
  end endtask
  task check; begin #1; compare; end endtask
  always @(clk_in) check;
  initial begin
    rst=0;
    check;
    repeat(3) @(negedge clk_in);
    @(negedge clk_in); rst=1;
    repeat(300) @(negedge clk_in);
    @(negedge clk_in); rst=0; #1; compare;
    repeat(3) @(negedge clk_in);
    @(negedge clk_in); rst=1; repeat(100) @(negedge clk_in);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
