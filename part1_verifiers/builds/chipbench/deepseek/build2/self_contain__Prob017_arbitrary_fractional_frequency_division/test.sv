`timescale 1ns/1ps
module tb;
  reg clk_in=0; always #5 clk_in=~clk_in;
  reg rst; wire out_r,out_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk_in(clk_in),.rst(rst),.clk_out(out_r));
  TopModule d(.clk_in(clk_in),.rst(rst),.clk_out(out_d));
  task check; begin #1; samples=samples+1;
    if(out_r!==out_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t ref=%b dut=%b",$time,out_r,out_d); end
  end endtask
  always @(posedge clk_in) check;
  initial begin
    rst=0;
    check;
    repeat(3) @(negedge clk_in);
    @(negedge clk_in); rst=1;
    repeat(400) @(negedge clk_in);
    @(negedge clk_in); rst=0; #1;
    repeat(3) @(negedge clk_in);
    @(negedge clk_in); rst=1; repeat(200) @(negedge clk_in);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
