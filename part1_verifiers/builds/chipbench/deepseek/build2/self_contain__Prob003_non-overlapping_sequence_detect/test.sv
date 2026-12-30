`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,data; wire match_r,not_match_r,match_d,not_match_d;
  integer errors=0,samples=0,k,j;
  reg [5:0] pat;
  RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.match(match_r),.not_match(not_match_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.data(data),.match(match_d),.not_match(not_match_d));
  task check; begin #1; samples=samples+1;
    if({match_r,not_match_r}!=={match_d,not_match_d}) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t data=%b ref=%b%b dut=%b%b",$time,data,match_r,not_match_r,match_d,not_match_d); end
  end endtask
  always @(posedge clk) check;
  task automatic bit_in; input x; begin @(negedge clk); data=x; end endtask
  initial begin
    rst_n=0; data=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    for(j=0;j<6;j=j+1) begin
      pat=6'b011100; for(k=0;k<6;k=k+1) bit_in(pat[5-k]);
    end
    for(j=0;j<6;j=j+1) begin
      pat=6'b011100;
      pat[j]=~pat[j];
      for(k=0;k<6;k=k+1) bit_in(pat[5-k]);
    end
    for(k=0;k<2000;k=k+1) bit_in($urandom);
    @(negedge clk); rst_n=0; data=1; repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(24) bit_in($urandom);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
