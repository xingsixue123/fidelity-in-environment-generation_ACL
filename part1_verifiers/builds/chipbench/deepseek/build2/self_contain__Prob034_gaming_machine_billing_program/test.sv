`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,set,boost; reg [9:0] money;
  wire [9:0] remain_r,remain_d; wire yellow_r,red_r,yellow_d,red_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_r),.yellow(yellow_r),.red(red_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_d),.yellow(yellow_d),.red(red_d));
  task check; begin #1; samples=samples+1;
    if({remain_r,yellow_r,red_r}!=={remain_d,yellow_d,red_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t ref=%d/%b%b dut=%d/%b%b",$time,remain_r,yellow_r,red_r,remain_d,yellow_d,red_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; money=0; set=0; boost=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    @(negedge clk); set=1; money=10'd20; @(negedge clk); set=0;
    repeat(10) @(negedge clk);
    @(negedge clk); boost=1; repeat(10) @(negedge clk);
    @(negedge clk); boost=0; set=1; money=10'd5; @(negedge clk); set=0;
    for(k=0;k<5000;k=k+1) begin
      @(negedge clk); set=$urandom; boost=$urandom; money=$urandom;
    end
    @(negedge clk); rst_n=0; set=1; money=10'h3FF; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(20) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
