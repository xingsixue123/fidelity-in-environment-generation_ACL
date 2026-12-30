`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,pass_request;
  wire [7:0] clock_r,clock_d; wire red_r,yellow_r,green_r,red_d,yellow_d,green_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_r),.red(red_r),.yellow(yellow_r),.green(green_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_d),.red(red_d),.yellow(yellow_d),.green(green_d));
  task check; begin #1; samples=samples+1;
    if({clock_r,red_r,yellow_r,green_r}!=={clock_d,red_d,yellow_d,green_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t ref=%d/%b%b%b dut=%d/%b%b%b",$time,clock_r,red_r,yellow_r,green_r,clock_d,red_d,yellow_d,green_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; pass_request=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    repeat(250) @(negedge clk);
    @(negedge clk); pass_request=1;
    repeat(30) @(negedge clk);
    @(negedge clk); pass_request=0;
    for(k=0;k<1000;k=k+1) begin @(negedge clk); pass_request=$urandom; end
    @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(100) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
